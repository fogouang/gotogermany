"""
app/modules/schreiben_simulator/repository.py
"""
from __future__ import annotations
import re
import uuid
import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.schreiben_simulator.models import SchreibenSubject, SimulatorResult
from app.modules.schreiben_simulator.schemas import SchreibenSubjectCreate, SchreibenSubjectUpdate, SimulatorCorrectResponse, SimulatorResultResponse

logger = logging.getLogger(__name__)

SIMULATOR_PROVIDERS = ["telc", "goethe", "ösd", "osd", "ecl", "testdaf"]

DEFAULT_WORD_COUNT_TARGET = 150


def _parse_word_count(value) -> tuple[int | None, int | None]:
    """
    Normalise word_count_target issu du JSON des questions.
    Accepte : 200, 200.0, "200", "ca. 100–150", "100-150", None.
    Retourne (plus petit nombre trouvé, plus grand nombre trouvé),
    ou (None, None) si rien d'exploitable.
    """
    if value is None or isinstance(value, bool):
        return None, None
    if isinstance(value, (int, float)):
        return int(value), int(value)
    nums = [int(n) for n in re.findall(r"\d+", str(value))]
    if not nums:
        return None, None
    return min(nums), max(nums)


class SchreibenSubjectRepository:

    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Lecture ──────────────────────────────────────────

    async def get_all(
        self,
        provider: str | None = None,
        level: str | None = None,
        active_only: bool = True,
    ) -> list[SchreibenSubject]:
        """Lister les sujets avec filtres optionnels."""
        q = select(SchreibenSubject).order_by(
            SchreibenSubject.display_order,
            SchreibenSubject.created_at.desc(),
        )
        if provider:
            q = q.where(SchreibenSubject.provider == provider.lower())
        if level:
            q = q.where(SchreibenSubject.level == level.lower())
        if active_only:
            q = q.where(SchreibenSubject.is_active == True)

        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def get_by_id(self, subject_id: uuid.UUID) -> SchreibenSubject | None:
        result = await self.db.execute(
            select(SchreibenSubject).where(SchreibenSubject.id == subject_id)
        )
        return result.scalar_one_or_none()

    # ── Écriture ─────────────────────────────────────────

    async def create(self, data: SchreibenSubjectCreate) -> SchreibenSubject:
        subject = SchreibenSubject(
            provider=data.provider,
            level=data.level,
            title=data.title,
            description=data.description,
            tasks=[t.model_dump(by_alias=True) for t in data.tasks],
            display_order=data.display_order,
            is_active=data.is_active,
        )
        self.db.add(subject)
        await self.db.commit()
        await self.db.refresh(subject)
        logger.info(f"SchreibenSubject créé: {subject.provider.upper()} {subject.level.upper()} — {subject.title}")
        return subject

    async def update(
        self,
        subject_id: uuid.UUID,
        data: SchreibenSubjectUpdate,
    ) -> SchreibenSubject | None:
        subject = await self.get_by_id(subject_id)
        if not subject:
            return None

        if data.title is not None:
            subject.title = data.title
        if data.description is not None:
            subject.description = data.description
        if data.tasks is not None:
            subject.tasks = [t.model_dump(by_alias=True) for t in data.tasks]
        if data.display_order is not None:
            subject.display_order = data.display_order
        if data.is_active is not None:
            subject.is_active = data.is_active

        await self.db.commit()
        await self.db.refresh(subject)
        return subject

    async def delete(self, subject_id: uuid.UUID) -> bool:
        subject = await self.get_by_id(subject_id)
        if not subject:
            return False
        await self.db.delete(subject)
        await self.db.commit()
        return True
    
    

    async def save_result(
        self,
        user_id: uuid.UUID,
        response: SimulatorCorrectResponse,
    ) -> SimulatorResult:
        import json

        # Sérialiser en JSON-safe (UUID → str)
        result_data = json.loads(response.model_dump_json())

        result = SimulatorResult(
            user_id=user_id,
            subject_id=response.subject_id,
            provider=response.provider,
            level=response.level,
            overall_score=response.overall_score,
            max_score=response.max_score,
            passed=response.passed,
            score_percentage=response.score_percentage,
            result_data=result_data,
        )
        self.db.add(result)
        await self.db.commit()
        await self.db.refresh(result)
        return result

    async def get_results_by_user(self, user_id: uuid.UUID) -> list[SimulatorResultResponse]:
        """
        Historique des corrections de l'utilisateur.

        SimulatorResult.subject_id pointe soit vers schreiben_subjects (anciens
        sujets), soit vers subjects (hiérarchie unifiée) : jointures optionnelles
        sur les deux tables, pour que les résultats des sujets unifiés ne soient
        plus exclus. Titre : celui de l'ancien sujet, sinon le nom du sujet unifié,
        sinon "Sujet N".
        """
        from app.modules.exams.models import Subject

        q = (
            select(
                SimulatorResult,
                SchreibenSubject.title,
                Subject.name,
                Subject.subject_number,
            )
            .outerjoin(SchreibenSubject, SimulatorResult.subject_id == SchreibenSubject.id)
            .outerjoin(Subject, SimulatorResult.subject_id == Subject.id)
            .where(SimulatorResult.user_id == user_id)
            .order_by(SimulatorResult.created_at.desc())
        )
        rows = await self.db.execute(q)
        results = []
        for result, legacy_title, unified_name, subject_number in rows:
            r = SimulatorResultResponse.model_validate(result)
            if legacy_title:
                r.subject_title = legacy_title
            elif unified_name:
                r.subject_title = unified_name
            elif subject_number is not None:
                r.subject_title = f"Sujet {subject_number}"
            else:
                r.subject_title = None  # sujet supprimé : le front affiche "deleted_subject"
            results.append(r)
        return results
    
    
    # ── Lecture depuis la hiérarchie unifiée (Subject/Module/Teil/Question) ──
    # Ajouté en complément de schreiben_subjects — ne remplace rien.
    # Un sujet "unifié" est identifié par le même id que la ligne Subject
    # (donc distinct des UUID de schreiben_subjects, mais du même TYPE),
    # ce qui permet à SchreibenSubjectResponse.id de rester un simple UUID
    # sans distinguer la source à ce niveau.

    async def get_all_unified(
        self, provider: str | None = None, level: str | None = None
    ) -> list[dict]:
        from sqlalchemy.orm import selectinload
        from app.modules.exams.models import Exam, Level, Subject, Module, Teil

        q = (
            select(Subject)
            .join(Level, Level.id == Subject.level_id)
            .join(Exam, Exam.id == Level.exam_id)
            .options(
                selectinload(Subject.modules).selectinload(Module.teile).selectinload(Teil.questions),
                selectinload(Subject.level).selectinload(Level.exam),
            )
            .where(Subject.is_active == True, Subject.is_private == False)
        )
        from sqlalchemy import func
        if provider:
            q = q.where(func.lower(Exam.provider) == provider.lower())
        if level:
            q = q.where(func.lower(Level.cefr_code) == level.lower())

        result = await self.db.execute(q)
        subjects = list(result.scalars().unique().all())

        out: list[dict] = []
        for subject in subjects:
            schreiben_module = next(
                (m for m in subject.modules if m.slug == "schreiben"), None
            )
            if schreiben_module is None:
                continue
            built = self._build_unified_subject_dict(subject, schreiben_module)
            if built is not None:
                out.append(built)
        return out


    async def get_by_id_unified(self, subject_id: uuid.UUID) -> dict | None:
        from sqlalchemy.orm import selectinload
        from app.modules.exams.models import Subject, Module, Teil, Level

        result = await self.db.execute(
            select(Subject)
            .options(
                selectinload(Subject.modules).selectinload(Module.teile).selectinload(Teil.questions),
                selectinload(Subject.level).selectinload(Level.exam),
            )
            .where(Subject.id == subject_id,Subject.is_private == False)
        )
        subject = result.scalar_one_or_none()
        if subject is None:
            return None

        schreiben_module = next(
            (m for m in subject.modules if m.slug == "schreiben"), None
        )
        if schreiben_module is None:
            return None

        return self._build_unified_subject_dict(subject, schreiben_module)

    @staticmethod
    def _build_unified_subject_dict(subject, schreiben_module) -> dict | None:
        tasks: list[dict] = []
        for teil in sorted(schreiben_module.teile, key=lambda t: t.teil_number):
            question = next(iter(teil.questions), None)
            content = (question.content if question else {}) or {}
            config = teil.config or {}

            # word_count_target peut être un int, une chaîne ("200")
            # ou une plage ("ca. 100–150") selon le sujet importé.
            raw_wct = content.get("word_count_target")
            wc_lo, wc_hi = _parse_word_count(raw_wct)

            if wc_lo is None:
                if raw_wct is not None:
                    logger.warning(
                        f"word_count_target illisible ({raw_wct!r}) "
                        f"sujet={subject.id} teil={teil.teil_number}, défaut {DEFAULT_WORD_COUNT_TARGET}"
                    )
                wct = DEFAULT_WORD_COUNT_TARGET
                wc_min, wc_max = wct - 20, wct + 20
            elif wc_hi != wc_lo:
                # Plage explicite : on garde les vraies bornes
                wct = (wc_lo + wc_hi) // 2
                wc_min, wc_max = wc_lo, wc_hi
            else:
                wct = wc_lo
                wc_min, wc_max = max(wct - 20, 0), wct + 20

            tasks.append({
                "teil": teil.teil_number,
                "scenario": content.get("scenario") or teil.instructions or "",
                "prompts": content.get("prompts", []),
                "topic": content.get("topic", ""),
                "context_ad": content.get("context_ad", ""),
                "opinion_quote": "",  # remplacé par "stimulus" ci-dessous
                "word_count_min": wc_min,
                "word_count_max": wc_max,
                "word_count_target": wct,
                # Passage direct, sans aplatissement — le frontend sait
                # déjà interpréter cette forme (voir parseStimulus()).
                "stimulus": content.get("stimulus"),
                "stimulus_author": content.get("stimulus_author", ""),
                "themes": content.get("themes"),
                "opinion_variants": content.get("opinion_variants"),
                "stimulus_email": content.get("stimulus_email"),
                "info_comparison": content.get("info_comparison"),
                "leitpunkte": content.get("leitpunkte", []),
                "register": content.get("register", ""),
                "recipient": content.get("recipient", ""),
                "source_text": content.get("source_text", ""),
                "graph_description": content.get("graph_description", ""),
                # TestDaF : supports de l'Aufgabe (contenu de la question, sinon config du Teil)
                "stimulus_text": content.get("stimulus_text") or config.get("stimulus_text") or "",
                "grafik": content.get("grafik") or config.get("grafik"),
                "statements": content.get("statements") or config.get("statements") or [],
                "title": content.get("title") or config.get("title") or "",
                "fragestellung": content.get("fragestellung", ""),
                "thema": content.get("thema", ""),
            })

        if not tasks:
            return None

        return {
            "id": subject.id,
            "provider": subject.level.exam.provider if subject.level and subject.level.exam else "",
            "level": subject.level.cefr_code.lower() if subject.level else "",
            "title": subject.name or f"Sujet {subject.subject_number}",
            "description": None,
            "tasks": tasks,
            "display_order": 0,
            "is_active": subject.is_active,
            "created_at": subject.created_at,
        }