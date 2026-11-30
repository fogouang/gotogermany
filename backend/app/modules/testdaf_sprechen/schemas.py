"""
testdaf_sprechen.schemas
===========================
Contrat REST du Sprechen TestDaF en mode enregistré.

Ce que l'élève reçoit d'une tâche : tout ce qui s'affiche à l'examen
(situation, consigne, texte, graphique, plan, photo) et le déroulé en
phases avec leurs audios. JAMAIS les Lösungshinweise, ni le texte de
l'audio (à l'examen on l'entend, on ne le lit pas).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel


class StartTestDafSessionRequest(BaseModel):
    subject_id: UUID


class TestDafPhaseOut(BaseModel):
    """Une étape de l'Aufgabe, dans l'ordre de l'examen.

    type : instructions_audio | prep | stimulus_audio | prompt_audio | speak
    - prep / speak : `seconds` imposées ;
    - audios : `audio_path` (mp3 importé, servi sous /audio) ou, à défaut,
      `audio_urls` (voix edge-tts générées par le serveur, jouées à la suite).
    `show` : support affiché à partir de cette étape (stimulus_text, grafik, gliederung).
    """

    type: str
    seconds: int | None = None
    show: str | None = None
    audio_path: str | None = None
    audio_urls: list[str] = []
    duration_seconds: float | None = None


class TestDafTaskOut(BaseModel):
    teil_number: int
    name: str
    title: str | None = None
    situation: str | None = None
    instructions: str | None = None
    prep_seconds: int
    speak_seconds: int
    max_score: float
    # Supports affichés
    stimulus_text: str | None = None
    stimulus_hidden_after_seconds: int | None = None
    grafik: dict[str, Any] | None = None
    gliederung: list[str] | None = None
    gliederung_title: str | None = None
    # Photo de la bande de consigne (chemin sous /images), si importée
    context_image: str | None = None
    # Déroulé de l'Aufgabe
    phases: list[TestDafPhaseOut] = []
    interlocutor: str | None = None


class StartTestDafSessionResponse(BaseModel):
    session_id: UUID
    provider: str
    level: str
    total_minutes: int
    tasks: list[TestDafTaskOut]


class RecordingReceivedResponse(BaseModel):
    teil_number: int
    received: bool = True