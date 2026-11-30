"""
testdaf_sprechen.service
===========================
Session Sprechen TestDaF en mode enregistré (sans IA en direct).

Déroulé :
  1. start()      : charge le sujet, débite les crédits (fait par le
                    router), prépare le déroulé de chaque tâche en phases
                    (consigne lue, préparation, Beitrag, question, parole)
                    et renvoie les 7 tâches à jouer côté navigateur.
                    Les mp3 importés avec le sujet sont utilisés en priorité ;
                    sinon les voix sont générées avec edge-tts (cache disque).
  2. add_recording() : reçoit l'enregistrement d'une tâche et lance sa
                    transcription Gemini en arrière-plan. Une session qui
                    plante à la tâche 5 ne perd pas les 4 premières.
  3. finish()     : attend les transcriptions, retente une fois celles qui
                    ont échoué, corrige avec Claude, enregistre le résultat
                    dans la même table que les autres oraux (il apparaît
                    dans "Mes résultats") et renvoie le même format de
                    résultat que sprechen_agent, avec les Lösungshinweise
                    de chaque tâche (affichés après l'épreuve seulement).

Stockage en mémoire du process, comme sprechen_agent (V1).
"""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sprechen_agent import repository
from app.modules.sprechen_agent import schemas as sprechen_schemas
from app.modules.sprechen_agent.service import SprechenAgentService
from app.modules.sprechen_agent.session_state import CriterionScore, TeilGrading

from . import grading, transcription, tts
from .schemas import TestDafPhaseOut, TestDafTaskOut

TESTDAF_FORMAT_TYPE = "oral_testdaf"
SESSION_TTL = timedelta(hours=3)
FINISH_TRANSCRIPTION_TIMEOUT_SECONDS = 90.0
LIVE_PROVIDER_LABEL = "recorded"

# Phases du déroulé (même vocabulaire que le JSON des sujets)
TIMED_PHASES = {"prep", "speak"}
AUDIO_PHASES = {"instructions_audio", "stimulus_audio", "prompt_audio"}
SHOWABLE = {"stimulus_text", "grafik", "gliederung"}


class TestDafSessionError(Exception):
    pass


@dataclass
class _Recording:
    audio: bytes
    mime_type: str | None
    transcript: str | None = None
    task: asyncio.Task | None = None


@dataclass
class TestDafSession:
    session_id: UUID
    student_id: UUID
    subject_id: UUID
    provider: str
    level: str
    tasks: list[dict[str, Any]]  # contenu complet (Lösungshinweise compris), jamais renvoyé tel quel
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    recordings: dict[int, _Recording] = field(default_factory=dict)
    finished: bool = False
    # Crédits débités au démarrage (faux pour un admin) : rendus si la
    # session n'arrive pas jusqu'à la correction
    credits_charged: bool = False


_STORE: dict[UUID, TestDafSession] = {}
_LOCK = asyncio.Lock()


async def _purge_old_sessions() -> None:
    limit = datetime.now(timezone.utc) - SESSION_TTL
    async with _LOCK:
        for sid in [sid for sid, s in _STORE.items() if s.started_at < limit]:
            _STORE.pop(sid, None)


async def get_session(session_id: UUID, student_id: UUID) -> TestDafSession:
    async with _LOCK:
        session = _STORE.get(session_id)
    if session is None or session.student_id != student_id:
        raise TestDafSessionError("Session introuvable.")
    return session


async def forget_session(session_id: UUID) -> None:
    async with _LOCK:
        _STORE.pop(session_id, None)


def extract_tasks(subject_raw: dict[str, Any]) -> list[dict[str, Any]]:
    tasks = [t for t in subject_raw.get("teile", []) if t.get("format_type") == TESTDAF_FORMAT_TYPE]
    return sorted(tasks, key=lambda t: t.get("teil_number", 0))


async def create_session(
    *, student_id: UUID, subject_id: UUID, subject_raw: dict[str, Any], provider: str, level: str
) -> TestDafSession:
    await _purge_old_sessions()
    tasks = extract_tasks(subject_raw)
    if not tasks:
        raise TestDafSessionError("Ce sujet n'a pas de tâches Sprechen TestDaF.")

    session = TestDafSession(
        session_id=uuid4(),
        student_id=student_id,
        subject_id=subject_id,
        provider=provider,
        level=level,
        tasks=tasks,
    )
    async with _LOCK:
        _STORE[session.session_id] = session
    return session


# ---------------------------------------------------------------------------
# Déroulé en phases
# ---------------------------------------------------------------------------

def _imported(phase: dict[str, Any]) -> bool:
    """mp3 importé avec le sujet : l'import remplace le chemin et mesure la durée."""
    return bool(phase.get("file")) and phase.get("duration_seconds") is not None


def _shown_support(task: dict[str, Any]) -> str | None:
    if task.get("stimulus_text"):
        return "stimulus_text"
    if task.get("gliederung"):
        return "gliederung"
    if task.get("grafik"):
        return "grafik"
    return None


def _legacy_phases(task: dict[str, Any]) -> list[dict[str, Any]]:
    """Sujets importés avant les phases : même déroulé, reconstruit depuis les durées."""
    show = _shown_support(task)
    lines = tts.parse_audio_prompt(task.get("audio_prompt"))
    phases: list[dict[str, Any]] = []
    if task.get("grafik") and task.get("grafik_seconds"):
        phases.append({"type": "prep", "seconds": task["grafik_seconds"], "show": "grafik"})
    if len(lines) > 1:
        phases.append({"type": "stimulus_audio"})
    phases.append({"type": "prep", "seconds": task.get("prep_seconds") or 0, "show": show})
    if lines:
        phases.append({"type": "prompt_audio"})
    hidden = task.get("stimulus_hidden_after_seconds") is not None
    phases.append({"type": "speak", "seconds": task.get("speak_seconds") or 0, "show": None if hidden else show})
    return phases


def _raw_phases(task: dict[str, Any]) -> list[dict[str, Any]]:
    phases = [
        p for p in (task.get("phases") or [])
        if isinstance(p, dict) and p.get("type") in TIMED_PHASES | AUDIO_PHASES
    ]
    return phases or _legacy_phases(task)


async def _public_phases(task: dict[str, Any], audio_url_for) -> list[TestDafPhaseOut]:
    raw = _raw_phases(task)

    # Voix edge-tts seulement s'il manque un mp3 importé pour le Beitrag ou la question
    needs_tts = any(p["type"] in ("stimulus_audio", "prompt_audio") and not _imported(p) for p in raw)
    statement_urls: list[str] = []
    question_url: str | None = None
    if needs_tts:
        statement_files, question_file = await tts.build_task_audio(task.get("audio_prompt"))
        statement_urls = [audio_url_for(f) for f in statement_files]
        question_url = audio_url_for(question_file) if question_file else None

    out: list[TestDafPhaseOut] = []
    for p in raw:
        kind = p["type"]
        show = p.get("show") if p.get("show") in SHOWABLE else None

        if kind in TIMED_PHASES:
            seconds = p.get("seconds") or (task.get("speak_seconds") if kind == "speak" else 0) or 0
            out.append(TestDafPhaseOut(type=kind, seconds=int(seconds), show=show))
            continue

        if _imported(p):
            out.append(
                TestDafPhaseOut(
                    type=kind,
                    show=show,
                    audio_path=str(p["file"]),
                    duration_seconds=float(p["duration_seconds"]),
                )
            )
            continue

        if kind == "stimulus_audio":
            urls = statement_urls
        elif kind == "prompt_audio" and question_url:
            urls = [question_url]
        else:
            urls = []
        if urls:
            out.append(TestDafPhaseOut(type=kind, show=show, audio_urls=urls))
        # Consigne sans mp3 importé : le navigateur la remplace par un temps de lecture
    return out


def _context_image(task: dict[str, Any]) -> str | None:
    """Seulement une photo réellement importée (chemin sous /images)."""
    path = task.get("context_image")
    return path if isinstance(path, str) and path.startswith("exams/") else None


async def build_public_tasks(session: TestDafSession, audio_url_for) -> list[TestDafTaskOut]:
    """audio_url_for(filename) -> URL absolue de la route audio edge-tts."""
    out: list[TestDafTaskOut] = []
    for task in session.tasks:
        lines = tts.parse_audio_prompt(task.get("audio_prompt"))
        out.append(
            TestDafTaskOut(
                teil_number=task["teil_number"],
                name=task.get("name", ""),
                title=task.get("title"),
                situation=task.get("situation"),
                instructions=task.get("instructions"),
                prep_seconds=int(task.get("prep_seconds") or 0),
                speak_seconds=int(task.get("speak_seconds") or 0),
                max_score=float(task.get("max_score") or 0),
                stimulus_text=task.get("stimulus_text"),
                stimulus_hidden_after_seconds=task.get("stimulus_hidden_after_seconds"),
                grafik=task.get("grafik"),
                gliederung=task.get("gliederung"),
                gliederung_title=task.get("gliederung_title"),
                context_image=_context_image(task),
                phases=await _public_phases(task, audio_url_for),
                interlocutor=lines[-1].speaker if lines else None,
            )
        )
    return out


# ---------------------------------------------------------------------------
# Enregistrements et correction
# ---------------------------------------------------------------------------

async def _transcribe_into(recording: _Recording, gemini_api_key: str) -> None:
    try:
        recording.transcript = await transcription.transcribe(
            recording.audio, recording.mime_type, api_key=gemini_api_key
        )
    except Exception:  # noqa: BLE001 : retenté une fois dans finish()
        recording.transcript = None


async def add_recording(
    session: TestDafSession,
    teil_number: int,
    audio: bytes,
    mime_type: str | None,
    *,
    gemini_api_key: str,
) -> None:
    if session.finished:
        raise TestDafSessionError("Session déjà terminée.")
    if teil_number not in {t["teil_number"] for t in session.tasks}:
        raise TestDafSessionError("Tâche inconnue.")

    previous = session.recordings.get(teil_number)
    if previous and previous.task and not previous.task.done():
        previous.task.cancel()

    recording = _Recording(audio=audio, mime_type=mime_type)
    recording.task = asyncio.create_task(_transcribe_into(recording, gemini_api_key))
    session.recordings[teil_number] = recording


async def _collect_transcripts(session: TestDafSession, gemini_api_key: str) -> dict[int, str]:
    pending = [r.task for r in session.recordings.values() if r.task and not r.task.done()]
    if pending:
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(asyncio.gather(*pending, return_exceptions=True),
                                   timeout=FINISH_TRANSCRIPTION_TIMEOUT_SECONDS)

    # Une seconde chance pour les transcriptions échouées
    retry = [r for r in session.recordings.values() if r.transcript is None and r.audio]
    if retry:
        await asyncio.gather(*(_transcribe_into(r, gemini_api_key) for r in retry))

    return {n: (r.transcript or "[Transkription fehlgeschlagen]") for n, r in session.recordings.items()}


def _modellantwort(task: dict[str, Any]) -> dict[str, Any] | None:
    value = task.get("modellantwort")
    return value if isinstance(value, dict) and value else None


async def finish(
    db: AsyncSession,
    session: TestDafSession,
    *,
    gemini_api_key: str,
    anthropic_api_key: str,
) -> sprechen_schemas.GradingResponse:
    if session.finished:
        raise TestDafSessionError("Session déjà terminée.")
    session.finished = True

    transcripts = await _collect_transcripts(session, gemini_api_key)
    result = await grading.call_claude_grading(
        session.tasks, transcripts, anthropic_api_key=anthropic_api_key
    )
    passed = result.level_estimate != "unter TDN 3"

    teile = [
        TeilGrading(
            teil_number=g.teil_number,
            criteria=[
                CriterionScore(
                    criterion_name=grading.CRITERION_NAME,
                    score=g.score,
                    max_score=g.max_score,
                    issue=g.issue,
                    model_phrase=g.model_phrase,
                    tip=g.tip,
                )
            ],
            teil_score=g.score,
            teil_max_score=g.max_score,
        )
        for g in result.tasks
    ]
    transcript_rows = [
        {
            "teil_number": n,
            "step_order": 1,
            "speaker": "student",
            "text": text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        for n, text in sorted(transcripts.items())
    ]

    agent_service = SprechenAgentService(db)
    previous_percent = await agent_service._get_previous_attempt_score(
        student_id=session.student_id, subject_id=session.subject_id
    )

    await repository.create_session_result(
        db,
        student_id=session.student_id,
        subject_id=session.subject_id,
        provider=session.provider,
        level=session.level,
        teile_breakdown=[t.model_dump(mode="json") for t in teile],
        total_score=result.total_score,
        total_max_score=result.total_max_score,
        passed=passed,
        level_estimate=result.level_estimate,
        strengths=result.strengths,
        improvement_areas=result.improvement_areas,
        transcript=transcript_rows,
        live_provider_used=LIVE_PROVIDER_LABEL,
        started_at=session.started_at,
    )
    await db.commit()
    await forget_session(session.session_id)

    names = {g.teil_number: g.name for g in result.tasks}
    raw_by_number = {t["teil_number"]: t for t in session.tasks}
    percent = (result.total_score / result.total_max_score * 100) if result.total_max_score else 0.0
    return sprechen_schemas.GradingResponse(
        session_id=session.session_id,
        provider=session.provider,
        level=session.level,
        teile=[
            sprechen_schemas.TeilGradingOut(
                teil_number=t.teil_number,
                teil_name=names.get(t.teil_number, f"Aufgabe {t.teil_number}"),
                criteria=[
                    sprechen_schemas.CriterionScoreOut(**c.model_dump()) for c in t.criteria
                ],
                teil_score=t.teil_score,
                teil_max_score=t.teil_max_score,
                # Après l'épreuve seulement : pistes officielles et modèle s'il existe
                loesungshinweise=raw_by_number.get(t.teil_number, {}).get("loesungshinweise"),
                modellantwort=_modellantwort(raw_by_number.get(t.teil_number, {})),
            )
            for t in teile
        ],
        total_score=result.total_score,
        total_max_score=result.total_max_score,
        passed=passed,
        level_estimate=result.level_estimate,
        strengths=result.strengths,
        improvement_areas=result.improvement_areas,
        graded_at=datetime.now(timezone.utc),
        previous_score_percent=previous_percent,
        score_delta_percent=(percent - previous_percent) if previous_percent is not None else None,
    )


def cancel_pending(session: TestDafSession) -> None:
    for r in session.recordings.values():
        if r.task and not r.task.done():
            r.task.cancel()