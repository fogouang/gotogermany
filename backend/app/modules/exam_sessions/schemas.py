"""
app/modules/exam_sessions/schemas.py
"""
import uuid
from datetime import datetime
from typing import Any
from app.shared.schemas.base import BaseSchema


class SessionStartRequest(BaseSchema):
    exam_id: uuid.UUID
    subject_id: uuid.UUID | None = None
    module_slugs: list[str] | None = None   # mode "module seul" ; None = examen complet


class AnswerSubmitRequest(BaseSchema):
    question_id: uuid.UUID
    user_answer: dict[str, Any]


class BulkAnswerSubmitRequest(BaseSchema):
    answers: list[AnswerSubmitRequest]


class AnswerSubmitResponse(BaseSchema):
    question_id: uuid.UUID
    user_answer: dict[str, Any]
    is_correct: bool | None
    score_obtained: float | None
    correct_answer: dict[str, Any] | None


class AnswerDetailResponse(BaseSchema):
    question_id: uuid.UUID
    question_number: int
    question_type: str
    user_answer: dict[str, Any]
    correct_answer: dict[str, Any] | None
    is_correct: bool | None
    score_obtained: float | None
    points_possible: float
    feedback: dict[str, Any] | None
    corrected_at: datetime | None
    # Production écrite uniquement : consigne et points à traiter, comme dans le PDF Schreiben
    instruction: str | None = None
    prompts: list[str] = []
    # Contenu de la question (options, item...) : réponses affichées en clair au résultat
    content: dict[str, Any] | None = None


class SessionStartResponse(BaseSchema):
    session_id: uuid.UUID
    exam_id: uuid.UUID
    exam_name: str
    subject_id: uuid.UUID
    subject_number: int
    subject_name: str | None
    status: str
    started_at: datetime
    modules: list[dict[str, Any]] = []
    existing_answers: dict[str, Any] = {}


class BlockAdvanceRequest(BaseSchema):
    block_index: int
    # Ignoré pour TestDaF : la durée de l'Aufgabe est calculée par le serveur
    minutes: int | None = None


class BlockStateResponse(BaseSchema):
    current_block: int
    block_deadline: datetime | None
    server_now: datetime  # pour corriger l'écart d'horloge du navigateur
    # TestDaF : durée totale de l'Aufgabe en cours (temps écoulé = block_seconds - restant)
    block_seconds: int | None = None


class SessionListResponse(BaseSchema):
    id: uuid.UUID
    exam_id: uuid.UUID
    exam_name: str
    exam_slug: str
    subject_id: uuid.UUID
    subject_number: int
    status: str
    score: float | None
    passed: bool | None
    started_at: datetime
    submitted_at: datetime | None
    duration_seconds: int | None
    module_slugs: list[str] | None = None
    # Score par module en % ({slug: score, ou None si en attente de correction})
    score_breakdown: dict[str, Any] | None = None


class TeilResultResponse(BaseSchema):
    teil_number: int
    format_type: str
    max_score: int
    score_obtained: float
    answers: list[AnswerDetailResponse] = []
    # Hören : transcription, retirée du sujet pendant l'examen, visible seulement au résultat
    transcription: str | None = None
    # Config de l'Aufgabe (nom, textes, phases audio, vocabulaire), envoyée après l'épreuve seulement
    config: dict[str, Any] | None = None


class ModuleResultResponse(BaseSchema):
    slug: str
    name: str
    max_score: int
    score_obtained: float | None
    is_corrected: bool
    questions_correct: int
    questions_incorrect: int
    questions_total: int
    teile: list[TeilResultResponse] = []
    tdn_level: str | None = None   # TestDaF uniquement : "TDN 5" ... "unter TDN 3"
    points_obtained: float | None = None


class SessionResultResponse(BaseSchema):
    session_id: uuid.UUID
    exam_id: uuid.UUID
    exam_name: str
    subject_id: uuid.UUID
    subject_number: int
    status: str
    score: float | None
    score_breakdown: dict[str, Any] | None
    passed: bool | None
    total_pass_score: int
    started_at: datetime
    submitted_at: datetime | None
    duration_seconds: int | None
    modules: list[ModuleResultResponse] = []
    result_message: str | None
    result_message_key: str | None = None
    result_message_params: dict | None = None
    module_passed: bool | None = None
    module_slugs: list[str] | None = None


class ActiveSessionResponse(BaseSchema):
    session_id: uuid.UUID
    exam_id: uuid.UUID
    exam_name: str
    subject_id: uuid.UUID
    subject_number: int
    status: str
    started_at: datetime
    answered_questions: int
    total_questions: int