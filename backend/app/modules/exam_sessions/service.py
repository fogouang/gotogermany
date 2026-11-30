"""
app/modules/exam_sessions/service.py

Notation : une seule règle pour tous les fournisseurs, le barème vit dans les
données (teil.max_score, module.max_score), pas dans le code.
  - points d'un Teil   : ramenés à teil.max_score
  - points d'un module : ramenés à module.max_score
  - score global       : total des points de l'écrit / total possible
  - réussite           : lue dans level.exam_config (scoring_model / pass_rule)
Les modules oraux sans réponse sont ignorés : ils sont évalués en session orale.

telc (pass_rule "telc_written") : seule la partie écrite entière a un verdict
(Lesen + Sprachbausteine + Hören + Schreiben >= 60 %, soit 135/225, avec
compensation entre épreuves). Un module seul ou une sélection partielle n'a pas
de verdict : on indique à la place ce qu'il reste à obtenir ailleurs. L'oral
(>= 45/75) est validé à part, dans la session Sprechen.
"""
import logging
import math
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.exam_access.service import ExamAccessService
from app.modules.exam_sessions.models import ExamSession, ExamSessionAnswer
from app.modules.exam_sessions.repository import (
    ExamSessionRepository,
    ExamSessionAnswerRepository,
)
from app.modules.exam_sessions.schemas import (
    AnswerSubmitRequest,
    AnswerSubmitResponse,
    BulkAnswerSubmitRequest,
    SessionListResponse,
    SessionResultResponse,
    SessionStartResponse,
    ModuleResultResponse,
    TeilResultResponse,
    AnswerDetailResponse,
    BlockAdvanceRequest,
    BlockStateResponse
)
from app.modules.exams.models import Exam, Level, Subject, Module, Teil
from app.modules.exams.repository import ExamRepository
from app.modules.questions.models import Question
from app.shared.exceptions.http import BadRequestException, ForbiddenException, NotFoundException
from app.modules.exam_access.visibility import can_see_private, is_assignment_session

logger = logging.getLogger(__name__)

# Modules oraux : évalués en session orale avec l'examinateur, pas dans le lecteur
ORAL_SLUGS = {"sprechen", "muendlicher_ausdruck", "mündlicher_ausdruck"}

# Formats TestDaF / ECL corrigés automatiquement, même si Question.is_auto_correctable
# ne les connaît pas encore (kurzantwort : correction auto, l'enseignant peut ensuite ajuster)
EXTRA_AUTO_TYPES = {
    "textabschnitte_ordnen", "zuordnung", "fehler_in_zusammenfassung",
    "woerter_im_transkript", "kurzantwort",
}

# Jamais envoyé pendant l'examen :
#  - transcription : donne les réponses du Hören (tous examens)
#  - audio_prompt : texte que l'élève doit comprendre à l'oreille (TestDaF Sprechen 4 et 6)
# La transcription reste disponible sur la page de résultat (TeilResultResponse.transcription).
EXAM_HIDDEN_KEYS = {"transcription", "audio_prompt", "wortschatz", "modellantwort"}

def _hide_during_exam(value):
    """Copie sans les clés réservées au résultat, à toute profondeur (config, audios, content)."""
    if isinstance(value, dict):
        return {k: _hide_during_exam(v) for k, v in value.items() if k not in EXAM_HIDDEN_KEYS}
    if isinstance(value, list):
        return [_hide_during_exam(v) for v in value]
    return value

# submit_answer : blocs TestDaF pas encore chargés (chargés une seule fois en envoi groupé)
_NOT_LOADED = object()

# telc B1/B2 : partie écrite validée à 60 % du total (135/225), oral à 45/75
TELC_WRITTEN_PASS_PCT = 60
TELC_ORAL_PASS = 45
TELC_ORAL_MAX = 75


def _norm(value) -> str:
    """Comparaison tolérante : casse, espaces, ponctuation finale, ä/ae, ß/ss."""
    s = unicodedata.normalize("NFC", str(value or "")).strip().lower()
    for src, dst in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(src, dst)
    s = re.sub(r"\s+", " ", s)
    return s.strip(" .,;:!?\"'«»„“")


def _is_auto(question: Question) -> bool:
    return bool(question.is_auto_correctable) or question.question_type in EXTRA_AUTO_TYPES


class ExamSessionService:

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = ExamSessionRepository(db)
        self.answer_repo = ExamSessionAnswerRepository(db)
        self.exam_repo = ExamRepository(db)
        self.access_service = ExamAccessService(db)

    # ── Démarrage ────────────────────────────────────────

    async def start_session(
        self, user_id: UUID, exam_id: UUID, subject_id: UUID | None = None, module_slugs: list[str] | None = None,
    ) -> SessionStartResponse:

        requested_slugs = self._normalize_slugs(module_slugs)

        # 1. Déterminer le subject cible (explicite ou auto-pick)
        if subject_id:
            subject_obj = await self._get_subject(subject_id)
            if not subject_obj:
                raise NotFoundException(resource="Subject", identifier=str(subject_id))
            await self.access_service.require_subject_access(user_id, subject_obj)
        else:
            subject_obj = await self._pick_subject(user_id, exam_id, None)
            await self.access_service.require_subject_access(user_id, subject_obj)

        # 2. Réutiliser la session active SEULEMENT si elle porte sur ce subject précis
        active = await self.repo.get_active_session(user_id, exam_id, subject_obj.id)
        # Une session en cours sur une autre sélection de modules n'est pas reprise
        if active and self._normalize_slugs(active.module_slugs) != requested_slugs:
            await self.repo.update(active.id, status="ABANDONED")
            active = None
        if active:
            subject = await self._load_subject_full(active.subject_id)
            exam = await self._load_exam_by_subject(active.subject_id)
            modules_data = self._build_modules_content(subject)
            answers = await self.answer_repo.get_by_session(active.id)
            existing = {
                str(a.question_id): a.user_answer
                for a in answers
            }
            return SessionStartResponse(
                session_id=active.id,
                exam_id=exam.id,
                exam_name=exam.name,
                subject_id=subject.id,
                subject_number=subject.subject_number,
                subject_name=subject.name,
                status=active.status,
                started_at=active.started_at,
                modules=modules_data,
                existing_answers=existing,
            )

        # 3. Nouvelle session sur le subject demandé
        #    (pas de session active, ou session active sur un AUTRE subject)
        subject = await self._load_subject_full(subject_obj.id)
        exam = await self.exam_repo.get_by_id(exam_id)
        if not exam:
            raise NotFoundException(resource="Exam", identifier=str(exam_id))

        session = await self.repo.create(
            user_id=user_id,
            exam_id=exam_id,
            subject_id=subject.id,
            status="IN_PROGRESS",
            started_at=datetime.now(timezone.utc),
            module_slugs=requested_slugs,
        )
        modules_data = self._build_modules_content(subject)

        return SessionStartResponse(
            session_id=session.id,
            exam_id=exam.id,
            exam_name=exam.name,
            subject_id=subject.id,
            subject_number=subject.subject_number,
            subject_name=subject.name,
            status=session.status,
            started_at=session.started_at,
            modules=modules_data,
        )

    # ── Blocs chronométrés ───────────────────────────────

    MAX_BLOCK_MINUTES = 180
    # TestDaF : marge réseau pour la dernière sauvegarde d'une Aufgabe
    BLOCK_GRACE_SECONDS = 5

    @staticmethod
    def _block_state(session, block_seconds: int | None = None) -> BlockStateResponse:
        return BlockStateResponse(
            current_block=session.current_block or 0,
            block_deadline=session.block_deadline,
            server_now=datetime.now(timezone.utc),
            block_seconds=block_seconds,
        )

    @staticmethod
    def _teil_seconds(teil: Teil) -> int:
        """Durée d'une Aufgabe TestDaF, calculée par le serveur : somme des phases
        (durées fixes + durée réelle des audios mesurée à l'import), sinon time_minutes."""
        phases = [p for p in ((teil.config or {}).get("phases") or []) if isinstance(p, dict)]
        if phases:
            total = 0.0
            complete = True
            for p in phases:
                value = p.get("seconds") if p.get("seconds") is not None else p.get("duration_seconds")
                if value is None:
                    complete = False  # audio pas encore importé : durée inconnue
                    break
                total += float(value)
            if complete and total > 0:
                return math.ceil(total)
        return int(teil.time_minutes or 0) * 60

    async def _testdaf_blocks(self, session: ExamSession) -> list[Teil] | None:
        """TestDaF : une Aufgabe = un bloc, dans l'ordre des modules passés.
        Sprechen a son propre module (enregistrement), il n'en fait pas partie.
        None pour les autres examens : leurs blocs à la minute restent inchangés."""
        exam = await self.exam_repo.get_by_id(session.exam_id)
        if not exam or exam.provider != "TestDaF":
            return None
        subject = await self._load_subject_full(session.subject_id)
        modules = sorted(
            (
                m for m in self._scoped_modules(subject, session.module_slugs)
                if m.slug not in ORAL_SLUGS
            ),
            key=lambda m: m.display_order,
        )
        return [t for m in modules for t in sorted(m.teile, key=lambda t: t.teil_number)]

    def _current_block_seconds(self, session: ExamSession, blocks: list[Teil] | None) -> int | None:
        current = session.current_block or 0
        if blocks is None or session.block_deadline is None or current >= len(blocks):
            return None
        return self._teil_seconds(blocks[current])

    async def get_block_state(self, session_id: UUID, user_id: UUID) -> BlockStateResponse:
        session = await self._get_session_or_403(session_id, user_id)
        blocks = await self._testdaf_blocks(session)
        return self._block_state(session, self._current_block_seconds(session, blocks))

    async def advance_block(
        self, session_id: UUID, user_id: UUID, data: BlockAdvanceRequest
    ) -> BlockStateResponse:
        """Démarre un bloc. Jamais de retour en arrière, jamais de saut, et un bloc
        déjà démarré garde son heure de fin (un rechargement ne relance pas le chrono).
        TestDaF : la durée vient du sujet, jamais du navigateur."""
        session = await self._get_session_or_403(session_id, user_id)
        if session.status != "IN_PROGRESS":
            raise BadRequestException(detail="Cette session est déjà soumise.")

        blocks = await self._testdaf_blocks(session)
        current = session.current_block or 0
        idx = data.block_index

        if idx < current:
            raise BadRequestException(detail="Ce bloc est déjà terminé.")
        if idx == current and session.block_deadline is not None:
            return self._block_state(session, self._current_block_seconds(session, blocks))
        if idx > current + 1 or (idx == current + 1 and session.block_deadline is None):
            raise BadRequestException(detail="Bloc invalide.")

        if blocks is not None:
            if idx >= len(blocks):
                raise BadRequestException(detail="Bloc invalide.")
            seconds = self._teil_seconds(blocks[idx])
            if seconds <= 0:
                raise BadRequestException(detail="Durée de l'Aufgabe introuvable dans le sujet.")
        else:
            if not data.minutes:
                raise BadRequestException(detail="Durée du bloc manquante.")
            seconds = max(1, min(int(data.minutes), self.MAX_BLOCK_MINUTES)) * 60

        updated = await self.repo.update(
            session.id,
            current_block=idx,
            block_deadline=datetime.now(timezone.utc) + timedelta(seconds=seconds),
        )
        return self._block_state(updated, seconds if blocks is not None else None)

    def _check_testdaf_block(
        self, session: ExamSession, question: Question, blocks: list[Teil]
    ) -> None:
        """TestDaF : on ne répond qu'à l'Aufgabe en cours, et pas après son temps
        (marge réseau comprise). Jamais de retour sur une Aufgabe terminée."""
        idx = next((i for i, t in enumerate(blocks) if t.id == question.teil_id), None)
        if idx is None:
            return  # hors des Aufgaben chronométrées (ex. Sprechen) : règle habituelle
        if idx != (session.current_block or 0) or session.block_deadline is None:
            raise BadRequestException(detail="Cette Aufgabe n'est pas en cours.")
        limit = session.block_deadline + timedelta(seconds=self.BLOCK_GRACE_SECONDS)
        if datetime.now(timezone.utc) > limit:
            raise BadRequestException(detail="Le temps de cette Aufgabe est écoulé.")
        
        
        # ── Réponses ─────────────────────────────────────────

    async def submit_answer(
        self,
        session_id: UUID,
        user_id: UUID,
        data: AnswerSubmitRequest,
        blocks=_NOT_LOADED,
    ) -> AnswerSubmitResponse:
        session = await self._get_session_or_403(session_id, user_id)

        if session.status != "IN_PROGRESS":
            raise BadRequestException(detail="Cette session est déjà soumise.")

        question = await self._get_question(data.question_id)

        if blocks is _NOT_LOADED:
            blocks = await self._testdaf_blocks(session)
        if blocks is not None:
            self._check_testdaf_block(session, question, blocks)

        answer = await self.answer_repo.upsert(
            session_id=session_id,
            question_id=data.question_id,
            user_answer=data.user_answer,
        )

        is_correct = None
        score_obtained = None

        if _is_auto(question):
            is_correct = self._auto_correct(question, data.user_answer)
            score_obtained = float(question.points) if is_correct else 0.0
            await self.answer_repo.update(
                answer.id,
                is_correct=is_correct,
                score_obtained=score_obtained,
            )

        return AnswerSubmitResponse(
            question_id=data.question_id,
            user_answer=data.user_answer,
            is_correct=is_correct,
            score_obtained=score_obtained,
            correct_answer=None,
        )

    async def submit_bulk_answers(
        self,
        session_id: UUID,
        user_id: UUID,
        data: BulkAnswerSubmitRequest,
    ) -> list[AnswerSubmitResponse]:
        # Blocs TestDaF chargés une seule fois pour tout l'envoi
        session = await self._get_session_or_403(session_id, user_id)
        blocks = await self._testdaf_blocks(session)
        return [
            await self.submit_answer(session_id, user_id, answer, blocks=blocks)
            for answer in data.answers
        ]

    # ── Règles de réussite ───────────────────────────────

    @staticmethod
    def _pass_rules(level: Level | None, provider: str) -> dict:
        """Règle de réussite lue dans level.exam_config.

        scoring_model = per_module_100      (Goethe) : chaque module >= seuil
        provider telc                                : partie écrite entière >= 135/225
        scoring_model = per_module_weighted          : total de l'écrit >= seuil
        Un 'pass_rule' explicite dans exam_config reste prioritaire
        (each_module, tdn_levels, global_and_modules, global, telc_written).
        """
        rules = dict((level.exam_config or {}) if level else {})
        if "pass_rule" not in rules:
            if (provider or "").strip().lower() == "telc":
                rules["pass_rule"] = "telc_written"
            elif rules.get("scoring_model") == "per_module_100":
                rules["pass_rule"] = "each_module"
            else:
                rules["pass_rule"] = "global"
        if rules.get("pass_threshold") and "module_min" not in rules:
            rules["module_min"] = rules["pass_threshold"]
        return rules

    @staticmethod
    def _tdn_level(score: float | None, rules: dict) -> str | None:
        if score is None:
            return None
        # TestDaF digital : module ramené sur 0-20 puis converti avec les bandes du JSON
        # (0-4 unter TDN 3, 5-9 TDN 3, 10-15 TDN 4, 16-20 TDN 5)
        details = rules.get("scoring_details") or {}
        bands = details.get("tdn_bands")
        if bands:
            scale = details.get("module_scale_max") or 20
            points = round(score / 100 * scale)
            for band in bands:
                if band.get("min", 0) <= points <= band.get("max", scale):
                    return band.get("tdn")
            return None
        thresholds = rules.get("tdn_thresholds") or {"5": 78, "4": 63, "3": 45}
        for tdn in ("5", "4", "3"):
            if score >= thresholds.get(tdn, 101):
                return f"TDN {tdn}"
        return "unter TDN 3"

    def _telc_written_summary(
        self,
        subject: Subject,
        answers: list[ExamSessionAnswer],
        modules: list[Module],
        total_pass_score: int | None,
    ) -> dict:
        """Partie écrite telc : points obtenus sur les modules passés, total de
        l'écrit (225), seuil (135) et verdict.

        Verdict seulement si TOUTE la partie écrite a été passée et corrigée :
        la compensation entre Lesen, Sprachbausteine, Hören et Schreiben n'a de
        sens que sur l'ensemble. Sinon passed = None et `needed` indique ce qu'il
        faut obtenir dans les modules non passés.
        """
        answer_map = {a.question_id: a for a in answers}
        written_all = [m for m in subject.modules if m.slug not in ORAL_SLUGS]
        scoped_ids = {m.id for m in modules}

        written_max = sum(float(m.max_score or 0) for m in written_all)
        # level.total_pass_score peut être stocké en points (135) ou en % (60)
        if total_pass_score and total_pass_score > 100:
            pass_points = float(total_pass_score)
        else:
            pass_points = written_max * (total_pass_score or TELC_WRITTEN_PASS_PCT) / 100

        got = scoped_max = 0.0
        pending = False
        for module in written_all:
            if module.id not in scoped_ids:
                continue
            g, t, p = self._module_points(module, answer_map)
            scoped_max += t
            if p:
                pending = True
            else:
                got += g

        full = bool(written_all) and all(m.id in scoped_ids for m in written_all)
        other_max = max(0.0, written_max - scoped_max)
        needed = max(0.0, pass_points - got)
        return {
            "full": full,
            "pending": pending,
            "got": round(got, 2),
            "scoped_max": round(scoped_max, 2),
            "written_max": round(written_max, 2),
            "pass_points": round(pass_points, 2),
            "other_max": round(other_max, 2),
            "needed": round(needed, 2),
            "needed_pct": round(needed / other_max * 100) if other_max else None,
            "passed": (got >= pass_points) if full and not pending else None,
        }

    # ── Soumission finale ────────────────────────────────

    async def _evaluate(
        self,
        subject: Subject,
        exam: Exam | None,
        answers: list[ExamSessionAnswer],
        module_slugs: list[str] | None = None,
    ) -> dict:
        """Score par module, score global, statut et réussite (logique commune
        à la soumission et à la correction par l'enseignant)."""
        provider = exam.provider if exam else "TELC"
        modules = self._scoped_modules(subject, module_slugs)
        score_breakdown, has_pending = self._compute_scores(
            subject, answers, provider=provider, modules=modules
        )

        # Total des points de l'écrit / total possible (TELC B2 : x / 225, ÖSD B2 : x / 70)
        global_score = self._weighted_global(subject, answers, modules=modules)

        level = await self._get_level(subject.level_id)
        total_pass_score = level.total_pass_score if level else None

        rules = self._pass_rules(level, provider)
        module_scores = [v for v in score_breakdown.values() if v is not None]
        module_min = rules.get("module_min", 60)

        passed = None
        if not has_pending and global_score is not None and level:
            rule = rules["pass_rule"]
            if rule == "each_module":          # Goethe : chaque module >= seuil
                passed = all(v >= module_min for v in module_scores)
            elif rule == "ecl":                # ECL : chaque module >= 40 % ET moyenne >= 60 %
                average_min = rules.get("average_min", 60)
                passed = bool(module_scores) and all(
                    v >= module_min for v in module_scores
                ) and (sum(module_scores) / len(module_scores)) >= average_min
            elif rule == "tdn_levels":         # TestDaF : pas de réussite globale
                passed = None
            elif rule == "telc_written":       # telc : écrit entier >= 135/225, sinon pas de verdict
                written = self._telc_written_summary(subject, answers, modules, total_pass_score)
                passed = written["passed"]
            elif rule == "global_and_modules": # total + minimum par module
                passed = global_score >= total_pass_score and all(
                    v >= module_min for v in module_scores
                )
            else:                              # TELC / ÖSD : total de l'écrit
                passed = global_score >= total_pass_score

        return {
            "status": "PENDING_REVIEW" if has_pending else "COMPLETED",
            "score": global_score,
            "score_breakdown": score_breakdown,
            "passed": passed,
            "total_pass_score": total_pass_score,
        }

    async def rescore_session(self, session_id: UUID) -> ExamSession:
        """Recalcule une session après correction manuelle (enseignant)."""
        session = await self.repo.get_by_id(session_id)
        if not session:
            raise NotFoundException(resource="Session", identifier=str(session_id))
        answers = await self.answer_repo.get_by_session(session_id)
        subject = await self._load_subject_full(session.subject_id)
        exam = await self.exam_repo.get_by_id(session.exam_id)
        ev = await self._evaluate(subject, exam, answers, session.module_slugs)
        return await self.repo.update(
            session_id,
            status=ev["status"],
            score=ev["score"],
            score_breakdown=ev["score_breakdown"],
            passed=ev["passed"],
        )

    def _private_result(
        self, session: ExamSession, exam: Exam | None, subject: Subject, total_pass_score: int | None
    ) -> SessionResultResponse:
        """Réponse élève pour un devoir : aucun détail, seulement le statut."""
        graded = session.status == "COMPLETED"
        return SessionResultResponse(
            session_id=session.id,
            exam_id=session.exam_id,
            exam_name=exam.name if exam else "",
            subject_id=session.subject_id,
            subject_number=subject.subject_number,
            status=session.status,
            score=session.score if graded else None,
            score_breakdown=None,
            passed=None,
            total_pass_score=total_pass_score or 0,
            started_at=session.started_at,
            submitted_at=session.submitted_at,
            duration_seconds=session.duration_seconds,
            modules=[],
            result_message=(
                "Devoir rendu et noté. Retrouvez votre note finale dans vos devoirs."
                if graded
                else "Devoir rendu. Votre enseignant va le corriger : votre note apparaîtra dans vos devoirs."
            ),
            result_message_key="assignment_graded" if graded else "assignment_submitted",
        )

    async def submit_session(
        self, session_id: UUID, user_id: UUID
    ) -> SessionResultResponse:
        session = await self._get_session_or_403(session_id, user_id)

        if session.status != "IN_PROGRESS":
            raise BadRequestException(detail="Cette session est déjà soumise.")

        answers = await self.answer_repo.get_by_session(session_id)
        subject = await self._load_subject_full(session.subject_id)
        exam = await self.exam_repo.get_by_id(session.exam_id)

        ev = await self._evaluate(subject, exam, answers, session.module_slugs)

        now = datetime.now(timezone.utc)
        session = await self.repo.update(
            session_id,
            status=ev["status"],
            score=ev["score"],
            score_breakdown=ev["score_breakdown"],
            passed=ev["passed"],
            submitted_at=now,
            duration_seconds=int((now - session.started_at).total_seconds()),
        )

        # Devoir : on met à jour la copie et on ne révèle rien
        # (un sujet privé passé en entraînement libre par un indépendant a un résultat normal)
        if subject.is_private and await is_assignment_session(self.db, session.id):
            from app.modules.assignments.service import AssignmentService
            await AssignmentService(self.db).on_session_submitted(session)
            return self._private_result(session, exam, subject, ev["total_pass_score"])

        return await self._build_result_response(
            session, exam, subject, answers, ev["total_pass_score"]
        )

    # ── Résultat ─────────────────────────────────────────

    async def get_result(
        self, session_id: UUID, user_id: UUID
    ) -> SessionResultResponse:
        session = await self._get_session_or_403(session_id, user_id)

        if session.status == "IN_PROGRESS":
            raise BadRequestException(detail="La session n'est pas encore soumise.")

        answers = await self.answer_repo.get_by_session(session_id)
        subject = await self._load_subject_full(session.subject_id)

        if subject.is_private and await is_assignment_session(self.db, session.id):
            raise ForbiddenException(
                detail="Le résultat de ce devoir se consulte dans votre espace Devoirs."
            )

        exam = await self.exam_repo.get_by_id(session.exam_id)
        level = await self._get_level(subject.level_id)
        total_pass_score = level.total_pass_score if level else None

        return await self._build_result_response(
            session, exam, subject, answers, total_pass_score
        )

    async def get_result_for_staff(
        self, session_id: UUID, student_id: UUID
    ) -> SessionResultResponse:
        """Variante de get_result sans contrainte 'requester == owner' : le
        contrôle d'accès (directeur/secrétaire/enseignant scopé) est fait
        en amont, dans le service appelant."""
        session = await self.repo.get_by_id(session_id)
        if not session:
            raise NotFoundException(resource="Session", identifier=str(session_id))
        if session.user_id != student_id:
            raise ForbiddenException(detail="Cette session n'appartient pas à cet étudiant.")
        if session.status == "IN_PROGRESS":
            raise BadRequestException(detail="La session n'est pas encore soumise.")

        answers = await self.answer_repo.get_by_session(session_id)
        subject = await self._load_subject_full(session.subject_id)
        exam = await self.exam_repo.get_by_id(session.exam_id)
        level = await self._get_level(subject.level_id)
        total_pass_score = level.total_pass_score if level else None

        return await self._build_result_response(
            session, exam, subject, answers, total_pass_score,
            include_empty_free_text=True,
        )

    async def get_my_sessions(
        self, user_id: UUID, skip: int = 0, limit: int = 20
    ) -> list[SessionListResponse]:
        sessions = await self.repo.get_by_user(user_id, skip=skip, limit=limit)
        result = []
        for s in sessions:
            exam = await self.exam_repo.get_by_id(s.exam_id)
            subject = await self._get_subject(s.subject_id)
            # Les devoirs ont leur propre espace : pas dans l'historique d'entraînement
            if subject and subject.is_private and await is_assignment_session(self.db, s.id):
                continue
            result.append(SessionListResponse(
                id=s.id,
                exam_id=s.exam_id,
                exam_name=exam.name if exam else "",
                exam_slug=exam.slug if exam else "",
                subject_id=s.subject_id,
                subject_number=subject.subject_number if subject else 0,
                status=s.status,
                score=s.score,
                passed=s.passed,
                started_at=s.started_at,
                submitted_at=s.submitted_at,
                duration_seconds=s.duration_seconds,
                module_slugs=s.module_slugs,
                 score_breakdown=s.score_breakdown,
            ))
        return result

    # ── Helpers privés : accès DB ────────────────────────

    async def _get_session_or_403(self, session_id: UUID, user_id: UUID) -> ExamSession:
        session = await self.repo.get_by_id(session_id)
        if not session:
            raise NotFoundException(resource="Session", identifier=str(session_id))
        if session.user_id != user_id:
            raise ForbiddenException(detail="Accès refusé à cette session.")
        return session

    async def _get_question(self, question_id: UUID) -> Question:
        result = await self.db.execute(select(Question).where(Question.id == question_id))
        q = result.scalar_one_or_none()
        if not q:
            raise NotFoundException(resource="Question", identifier=str(question_id))
        return q

    async def _get_subject(self, subject_id: UUID) -> Subject:
        result = await self.db.execute(select(Subject).where(Subject.id == subject_id))
        return result.scalar_one_or_none()

    async def _get_level(self, level_id: UUID) -> Level | None:
        result = await self.db.execute(select(Level).where(Level.id == level_id))
        return result.scalar_one_or_none()

    async def _load_subject_full(self, subject_id: UUID) -> Subject | None:
        # Expirer le cache pour forcer un vrai chargement
        await self.db.execute(select(Subject).where(Subject.id == subject_id))

        result = await self.db.execute(
            select(Subject)
            .options(
                selectinload(Subject.modules)
                .selectinload(Module.teile)
                .selectinload(Teil.questions)
            )
            .where(Subject.id == subject_id)
            .execution_options(populate_existing=True)
        )
        subject = result.scalar_one_or_none()

        logger.info(
            f"_load_subject_full: subject_id={subject_id}, "
            f"modules={len(subject.modules) if subject else 'None'}"
        )
        return subject

    async def _load_exam_by_subject(self, subject_id: UUID) -> Exam | None:
        result = await self.db.execute(
            select(Exam)
            .join(Level, Level.exam_id == Exam.id)
            .join(Subject, Subject.level_id == Level.id)
            .where(Subject.id == subject_id)
        )
        return result.scalar_one_or_none()

    async def _pick_subject(self, user_id: UUID, exam_id: UUID, subject_id: UUID | None) -> Subject:
        if subject_id:
            subject = await self._get_subject(subject_id)
            if not subject:
                raise NotFoundException(resource="Subject", identifier=str(subject_id))
            return subject

        from app.modules.users.models import User

        conditions = [Level.exam_id == exam_id, Subject.is_active == True]
        if not can_see_private(await self.db.get(User, user_id)):
            conditions.append(Subject.is_private == False)
        result = await self.db.execute(
            select(Subject)
            .join(Level, Level.id == Subject.level_id)
            .where(*conditions)
            .order_by(Subject.subject_number)
        )
        all_subjects = list(result.scalars().all())

        if not all_subjects:
            raise NotFoundException(
                resource="Subject",
                identifier=f"Aucun sujet disponible pour l'exam {exam_id}"
            )

        done_ids = await self.repo.get_done_subject_ids(user_id, exam_id)
        for subject in all_subjects:
            if subject.id not in done_ids:
                return subject
        return all_subjects[0]

    # ── Helpers privés : contenu ─────────────────────────

    def _build_modules_content(self, subject: Subject) -> list[dict]:
        modules = []
        for module in subject.modules:
            teile_data = []
            for teil in module.teile:
                questions_data = [
                    {
                        "id": str(q.id),
                        "question_number": q.question_number,
                        "question_type": q.question_type,
                        "content": _hide_during_exam(q.content),
                        "points": q.points,
                        "audio_file": q.audio_file,
                    }
                    for q in sorted(teil.questions, key=lambda x: x.question_number)
                ]
                teile_data.append({
                    "id": str(teil.id),
                    "teil_number": teil.teil_number,
                    "format_type": teil.format_type,
                    "instructions": teil.instructions,
                    "max_score": teil.max_score,
                    "time_minutes": teil.time_minutes,
                    "config": _hide_during_exam(teil.config) if teil.config else None,
                    "questions": questions_data,
                })
            modules.append({
                "id": str(module.id),
                "slug": module.slug,
                "name": module.name,
                "time_limit_minutes": module.time_limit_minutes,
                "max_score": module.max_score,
                "display_order": module.display_order,
                "teile": sorted(teile_data, key=lambda x: x["teil_number"]),
            })
        return sorted(modules, key=lambda x: x["display_order"])

    def _auto_correct(self, question: Question, user_answer: dict) -> bool:
        try:
            correct = question.correct_answer or {}
            if question.question_type == "kurzantwort":
                return self._check_short_answer(correct, user_answer.get("answer", ""))
            given = _norm(user_answer.get("answer", ""))
            # Réponses dans n'importe quel ordre (TestDaF Lesen 6/7, Hören 3/7) :
            # toute réponse du groupe est juste ; un doublon n'est compté qu'une fois
            # au moment de la notation (_teil_points).
            if correct.get("slot_group") and correct.get("accepted_answers"):
                return given in {_norm(a) for a in correct["accepted_answers"]}
            return _norm(correct.get("answer", "")) == given
        except Exception:
            return False

    @staticmethod
    def _check_short_answer(correct: dict, raw_answer) -> bool:
        """Réponse courte (kurzantwort) : texte libre de l'élève.

        - réponse refusée par le corrigé officiel (rejected_answers) -> faux
        - réponse identique à une réponse acceptée -> juste
        - sinon mots-clés : chaque motif doit être trouvé ; pour une question « (2) »
          (required_parts), il faut au moins N éléments différents du motif.
        """
        given = _norm(raw_answer)
        if not given:
            return False
        for rejected in correct.get("rejected_answers") or []:
            if _norm(rejected) and _norm(rejected) in given:
                return False
        required = int(correct.get("required_parts") or 1)
        accepted = [_norm(a) for a in correct.get("accepted_answers") or [] if a]
        # Une seule réponse acceptée suffit, sauf si la question en demande plusieurs « (2) »
        if required == 1 and given in accepted:
            return True
        keywords = [k for k in correct.get("keywords") or [] if k]
        if not keywords:
            return required > 1 and sum(1 for a in accepted if a in given) >= required
        def hit(term: str) -> bool:
            # mot très court (ex. « g » pour « Bereich G ») : mot entier seulement
            if len(term) <= 3:
                return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", given) is not None
            return term in given

        for pattern in keywords:
            alternatives = [_norm(a.replace("\\", "")) for a in pattern.split("|")]
            alternatives = [a for a in alternatives if a]
            found = {a for a in alternatives if hit(a)}
            if len(found) < (required if len(alternatives) > 1 else 1):
                return False
        return True

    # ── Helpers privés : sélection de modules ────────────

    @staticmethod
    def _normalize_slugs(slugs: list[str] | None) -> list[str] | None:
        cleaned = sorted({s.strip().lower() for s in (slugs or []) if s and s.strip()})
        return cleaned or None

    @staticmethod
    def _scoped_modules(subject: Subject, module_slugs: list[str] | None) -> list[Module]:
        """Modules réellement passés : tous (examen complet) ou la sélection
        (module seul). Même règle que le front : le slug du module contient
        le slug demandé."""
        if not module_slugs:
            return list(subject.modules)
        targets = [s.lower() for s in module_slugs]
        return [m for m in subject.modules if any(t in m.slug.lower() for t in targets)]

    # ── Helpers privés : notation ────────────────────────

    @staticmethod
    def _transition_hits(teil: Teil, answer_map: dict) -> int:
        """Lesen 2 : enchaînements justes entre deux textes voisins (B puis E...),
        où qu'ils soient placés. 4 enchaînements pour 5 textes = 4 items."""
        slots = sorted(
            teil.questions,
            key=lambda q: (q.content or {}).get("position") or q.question_number,
        )
        correct = [_norm((q.correct_answer or {}).get("answer", "")) for q in slots]
        given = []
        for q in slots:
            a = answer_map.get(q.id)
            given.append(_norm((a.user_answer or {}).get("answer", "")) if a else "")
        good_pairs = {(correct[i], correct[i + 1]) for i in range(len(correct) - 1)}
        return sum(
            1
            for i in range(len(given) - 1)
            if given[i] and given[i + 1] and (given[i], given[i + 1]) in good_pairs
        )
        
        
    @staticmethod
    def _teil_points(teil: Teil, answer_map: dict) -> tuple[float, float, bool]:
        """Points obtenus, points max et état 'en attente' d'un Teil.

        Les points bruts sont ramenés au barème officiel du Teil (teil.max_score),
        quel que soit le nombre de questions ou les points stockés par question.
        Ex. TELC Lesen T3 : 10 questions -> 25 pts, soit 2,5 pts par question.
        """
        
        # TestDaF Lesen 2 : 5 positions pour 4 points (comme l'officiel)
        rule = (teil.config or {}).get("scoring_rule")
        if rule in ("positions_capped", "transitions") and teil.max_score:
            if rule == "transitions":
                hits = ExamSessionService._transition_hits(teil, answer_map)
            else:
                hits = sum(
                    1 for q in teil.questions
                    if (a := answer_map.get(q.id)) is not None and a.is_correct
                )
            return float(min(hits, teil.max_score)), float(teil.max_score), False
        
        raw = 0.0
        raw_max = 0.0
        pending = False
        # Réponses dans n'importe quel ordre : la même réponse donnée deux fois
        # dans un groupe ne rapporte des points qu'une fois
        seen_in_group: set = set()
        for q in sorted(teil.questions, key=lambda x: x.question_number):
            raw_max += float(q.points or 0)
            a = answer_map.get(q.id)
            if not a:
                continue
            group = (q.correct_answer or {}).get("slot_group")
            if group and a.is_correct:
                key = (group, _norm((a.user_answer or {}).get("answer", "")))
                if key in seen_in_group:
                    continue
                seen_in_group.add(key)
            if a.score_obtained is not None:
                raw += float(a.score_obtained)
            elif not _is_auto(q):
                pending = True
        if teil.max_score and raw_max > 0:
            return raw / raw_max * teil.max_score, float(teil.max_score), pending
        return raw, raw_max, pending

    @staticmethod
    def _is_choice_module(module: Module) -> bool:
        """Module a choix (ex. TELC B2 Schriftlicher Ausdruck : Aufgabe A ou B) :
        plusieurs Teile valant chacune, a elle seule, le max du module.
        Meme regle que la validation de l'import."""
        if not module.max_score or len(module.teile) < 2:
            return False
        mmax = float(module.max_score)
        return all(
            t.max_score and abs(float(t.max_score) - mmax) <= 0.01
            for t in module.teile
        )

    def _module_points(
        self, module: Module, answer_map: dict
    ) -> tuple[float, float, bool]:
        """Points du module ramenés à module.max_score.

        TELC / ÖSD : la somme des Teile vaut déjà le max du module.
        Goethe     : 30 items -> 100 pts (équivalent du x 3,33).
        Module a choix : seule la tache traitee compte (la meilleure si plusieurs).
        """
        if self._is_choice_module(module):
            mmax = float(module.max_score)
            best: tuple[float, bool] | None = None
            for teil in module.teile:
                answered = any(q.id in answer_map for q in teil.questions)
                if not answered:
                    continue
                g, _t, p = self._teil_points(teil, answer_map)
                if best is None or g > best[0]:
                    best = (g, p)
            if best is None:
                return 0.0, mmax, False
            return best[0], mmax, best[1]

        got = total = 0.0
        pending = False
        for teil in module.teile:
            g, t, p = self._teil_points(teil, answer_map)
            got += g
            total += t
            pending = pending or p
        if total > 0 and module.max_score:
            return got / total * module.max_score, float(module.max_score), pending
        return got, total, pending

    @staticmethod
    def _skip_module(module: Module, answer_map: dict) -> bool:
        """Module oral sans aucune réponse : évalué en session orale, ignoré ici."""
        if module.slug not in ORAL_SLUGS:
            return False
        return not any(q.id in answer_map for t in module.teile for q in t.questions)

    def _weighted_global(
        self,
        subject: Subject,
        answers: list[ExamSessionAnswer],
        modules: list[Module] | None = None,
    ) -> float | None:
        """Somme des points de l'écrit / total possible, en %."""
        answer_map = {a.question_id: a for a in answers}
        got = total = 0.0
        for module in (modules if modules is not None else subject.modules):
            if self._skip_module(module, answer_map):
                continue
            g, t, pending = self._module_points(module, answer_map)
            if pending:
                continue
            got += g
            total += t
        return round(got / total * 100, 2) if total > 0 else None

    def _compute_scores(
        self,
        subject: Subject,
        answers: list[ExamSessionAnswer],
        provider: str = "TELC",
        modules: list[Module] | None = None,
    ) -> tuple[dict, bool]:
        """Score par module, en %, selon le barème officiel des Teile.

        Même règle pour tous les fournisseurs : le barème vit dans les données
        (teil.max_score, module.max_score), pas dans le code.
        """
        answer_map = {a.question_id: a for a in answers}
        score_breakdown: dict = {}
        has_pending = False

        for module in (modules if modules is not None else subject.modules):
            if self._skip_module(module, answer_map):
                continue
            got, total, pending = self._module_points(module, answer_map)
            if pending:
                score_breakdown[module.slug] = None
                has_pending = True
            elif total <= 0:
                score_breakdown[module.slug] = 0.0
            else:
                score_breakdown[module.slug] = round(got / total * 100, 2)

        return score_breakdown, has_pending

    # ── Construction du résultat ─────────────────────────

    @staticmethod
    def _free_text_instruction(question, teil) -> tuple[str | None, list[str]]:
        """Même logique que AssignmentService._schreiben_parts : consigne et Leitpunkte."""
        if question.question_type != "free_text":
            return None, []
        content = question.content or {}
        instruction = (
            content.get("scenario")
            or content.get("instruction")
            or content.get("topic")
            or teil.instructions
            or ""
        )
        prompts = content.get("prompts") or content.get("leitpunkte") or []
        if not isinstance(prompts, list):
            prompts = []
        return (
            instruction if isinstance(instruction, str) and instruction else None,
            [p for p in prompts if isinstance(p, str)],
        )

    @staticmethod
    def _teil_transcription(teil: Teil) -> str | None:
        """Transcription du Hören pour la page de résultat (retirée pendant l'examen) :
        celle du Teil, sinon celles de ses audios, sinon celles de ses questions."""
        config = teil.config or {}
        if config.get("transcription"):
            return config["transcription"]
        parts: list[str] = []
        seen: set[str] = set()
        sources = [b for b in (config.get("audios") or []) if isinstance(b, dict)]
        if not sources:
            sources = [q.content or {} for q in sorted(teil.questions, key=lambda x: x.question_number)]
        for block in sources:
            text = block.get("transcription")
            if text and text not in seen:
                seen.add(text)
                parts.append(text)
        return "\n\n".join(parts) or None
    
    
    async def _build_result_response(
        self,
        session: ExamSession,
        exam: Exam,
        subject: Subject,
        answers: list[ExamSessionAnswer],
        total_pass_score: int | None,
        include_empty_free_text: bool = False,
    ) -> SessionResultResponse:
        """include_empty_free_text : vue staff, une production écrite laissée vide
        est renvoyée avec une réponse vide pour que l'enseignant puisse la noter."""
        answer_map = {a.question_id: a for a in answers}
        modules_result = []
        provider = exam.provider if exam else "TELC"
        level = await self._get_level(subject.level_id)
        rules = self._pass_rules(level, provider)
        is_tdn = rules["pass_rule"] == "tdn_levels"

        for module in self._scoped_modules(subject, session.module_slugs):
            if self._skip_module(module, answer_map):
                continue  # Sprechen : évalué en session orale

            teil_results = []
            module_points = 0.0
            module_total = 0.0
            module_is_corrected = True
            questions_correct = 0
            questions_incorrect = 0
            questions_total = 0

            for teil in module.teile:
                answer_details = []

                for question in sorted(teil.questions, key=lambda x: x.question_number):
                    questions_total += 1
                    answer = answer_map.get(question.id)
                    if answer:
                        if answer.is_correct is True:
                            questions_correct += 1
                        elif answer.is_correct is False:
                            questions_incorrect += 1

                        instruction, prompts = self._free_text_instruction(question, teil)
                        answer_details.append(AnswerDetailResponse(
                            instruction=instruction,
                            prompts=prompts,
                            question_id=question.id,
                            question_number=question.question_number,
                            question_type=question.question_type,
                            content=question.content,
                            user_answer=answer.user_answer,
                            correct_answer=question.correct_answer,
                            is_correct=answer.is_correct,
                            score_obtained=answer.score_obtained,
                            points_possible=question.points,
                            feedback=answer.feedback,
                            corrected_at=answer.corrected_at,
                        ))
                    # TestDaF : toutes les questions, même sans réponse (« Ihre Antwort : - »)
                    # Vue staff : production écrite vide, pour que l'enseignant puisse la noter
                    elif is_tdn or (include_empty_free_text and question.question_type == "free_text"):
                        auto = _is_auto(question)
                        instruction, prompts = self._free_text_instruction(question, teil)
                        answer_details.append(AnswerDetailResponse(
                            instruction=instruction,
                            prompts=prompts,
                            question_id=question.id,
                            question_number=question.question_number,
                            question_type=question.question_type,
                            content=question.content,
                            user_answer={},
                            correct_answer=question.correct_answer,
                            is_correct=False if auto else None,
                            score_obtained=0.0 if auto else None,
                            points_possible=question.points,
                            feedback=None,
                            corrected_at=None,
                        ))

                t_points, t_total, t_pending = self._teil_points(teil, answer_map)
                if t_pending:
                    module_is_corrected = False

                teil_results.append(TeilResultResponse(
                    teil_number=teil.teil_number,
                    format_type=teil.format_type,
                    max_score=teil.max_score,
                    score_obtained=round(t_points, 2),
                    answers=answer_details,
                    transcription=self._teil_transcription(teil),
                ))
                module_points += t_points
                module_total += t_total

            # Module a choix (Aufgabe A ou B) : seule la tache traitee compte
            if self._is_choice_module(module):
                module_points, module_total, choice_pending = self._module_points(
                    module, answer_map
                )
                module_is_corrected = not choice_pending

            if module_is_corrected and module_total > 0:
                score_on_100 = round(module_points / module_total * 100, 2)
                points_obtained = (
                    round(score_on_100 * module.max_score / 100, 2)
                    if module.max_score else round(module_points, 2)
                )
            elif module_is_corrected:
                score_on_100 = 0.0
                points_obtained = 0.0
            else:
                score_on_100 = None
                points_obtained = None

            modules_result.append(ModuleResultResponse(
                slug=module.slug,
                name=module.name,
                max_score=module.max_score,
                score_obtained=score_on_100,
                points_obtained=points_obtained,
                is_corrected=module_is_corrected,
                questions_correct=questions_correct,
                questions_incorrect=questions_incorrect,
                questions_total=questions_total,
                teile=teil_results,
                tdn_level=self._tdn_level(score_on_100, rules) if is_tdn else None,
            ))

        module_min = rules.get("module_min", 60)
        is_telc = rules["pass_rule"] == "telc_written"

        # Mode module seul : réussite du module (sauf telc : pas de verdict par module)
        module_passed = None
        if len(modules_result) == 1 and not is_tdn and not is_telc:
            m = modules_result[0]
            if m.score_obtained is not None:
                module_passed = m.score_obtained >= module_min

        # Messages : texte français (compatibilité) + clé et paramètres traduits par le front
        result_message = None
        message_key: str | None = None
        message_params: dict = {}
        if len(modules_result) == 1:
            m = modules_result[0]
            if m.score_obtained is not None:
                score_txt = (
                    f"{m.points_obtained:g}/{m.max_score} pts"
                    if m.points_obtained is not None
                    else f"{m.score_obtained:.0f} %"
                )
                message_params = {"module": m.name, "score": score_txt, "min": f"{module_min:g}"}
                if module_passed:
                    message_key = "module_passed"
                    result_message = f"Excellent ! Vous avez réussi le module {m.name} avec {score_txt}."
                else:
                    message_key = "module_failed"
                    result_message = (
                        f"Vous n'avez pas atteint {module_min:g} % au module {m.name} "
                        f"({score_txt}). Continuez à pratiquer !"
                    )
            elif session.status == "PENDING_REVIEW":
                message_key, message_params = "module_pending", {"module": m.name}
                result_message = f"Module {m.name} en attente de correction IA."
        else:
            if session.passed is True:
                message_key = "exam_passed"
                result_message = "Félicitations ! Vous avez réussi cet examen."
            elif session.passed is False:
                weak_modules = [
                    m.name for m in modules_result
                    if m.score_obtained is not None and m.score_obtained < module_min
                ]
                if weak_modules:
                    message_key = "exam_failed_weak"
                    message_params = {"list": ", ".join(weak_modules)}
                    result_message = f"Score insuffisant. Module(s) à renforcer : {', '.join(weak_modules)}."
                else:
                    message_key = "exam_failed"
                    result_message = "Vous n'avez pas atteint le score requis. Continuez à vous entraîner !"
            elif session.status == "PENDING_REVIEW":
                message_key = "partial_pending"
                result_message = "Résultat partiel, certaines parties sont en attente de correction."

        # telc : verdict sur l'écrit entier seulement, sinon repère « ce qu'il reste à obtenir »
        if is_telc and session.status == "COMPLETED":
            written = self._telc_written_summary(
                subject, answers, self._scoped_modules(subject, session.module_slugs),
                level.total_pass_score if level else None,
            )
            message_params = {
                "score": f"{written['got']:g}",
                "max": f"{written['written_max']:g}",
                "pass": f"{written['pass_points']:g}",
                "oral_pass": TELC_ORAL_PASS,
                "oral_max": TELC_ORAL_MAX,
            }
            if written["full"]:
                if session.passed:
                    message_key = "telc_written_passed"
                    result_message = (
                        f"Partie écrite validée : {written['got']:g}/{written['written_max']:g} "
                        f"(minimum {written['pass_points']:g}). Il reste l'oral : "
                        f"{TELC_ORAL_PASS}/{TELC_ORAL_MAX} minimum."
                    )
                else:
                    message_key = "telc_written_failed"
                    result_message = (
                        f"Partie écrite non validée : {written['got']:g}/{written['written_max']:g}, "
                        f"il faut au moins {written['pass_points']:g} points sur l'ensemble de l'écrit."
                    )
            else:
                message_key = "telc_written_guidance"
                message_params.update({
                    "module_score": f"{written['got']:g}",
                    "module_max": f"{written['scoped_max']:g}",
                    "needed": f"{written['needed']:g}",
                    "other": f"{written['other_max']:g}",
                    "pct": written["needed_pct"] if written["needed_pct"] is not None else 0,
                })
                result_message = (
                    f"{written['got']:g}/{written['scoped_max']:g} sur ce que vous avez passé. "
                    f"Pour valider l'écrit ({written['pass_points']:g}/{written['written_max']:g}), "
                    f"il vous faut encore {written['needed']:g}/{written['other_max']:g} points "
                    f"dans les autres épreuves écrites."
                )

        if is_tdn and session.status == "COMPLETED":
            levels = ", ".join(f"{m.name} : {m.tdn_level}" for m in modules_result if m.tdn_level)
            message_key, message_params = "tdn_levels", {"levels": levels}
            result_message = f"Niveaux estimés : {levels}. Les seuils officiels varient légèrement selon la session."

        return SessionResultResponse(
            session_id=session.id,
            exam_id=session.exam_id,
            exam_name=exam.name if exam else "",
            subject_id=session.subject_id,
            subject_number=subject.subject_number,
            status=session.status,
            score=session.score,
            score_breakdown=session.score_breakdown,
            passed=session.passed,
            module_passed=module_passed,
            total_pass_score=total_pass_score or 0,
            started_at=session.started_at,
            submitted_at=session.submitted_at,
            duration_seconds=session.duration_seconds,
            modules=modules_result,
            result_message=result_message,
            result_message_key=message_key,
            result_message_params=message_params or None,
            module_slugs=session.module_slugs,
        )