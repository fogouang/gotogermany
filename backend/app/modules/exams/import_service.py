"""
app/modules/exams/import_service.py

Import d'un sujet complet depuis un JSON.

- Le JSON est validé ENTIÈREMENT avant toute écriture : un barème incohérent
  (max_score manquant, somme des Teile différente du module, format inconnu,
  Teil sans question) bloque l'import.
- L'examen et le niveau sont créés s'ils n'existent pas (base vide comprise).
- Le numéro du sujet vient du JSON (subject_number) ou du nom du fichier
  (sujet3.json -> 3). Un sujet existant n'est remplacé que sur demande, et
  jamais s'il est déjà utilisé par des sessions d'élèves ou des devoirs.
- dry_run : tout l'import est joué puis annulé, pour voir le rapport sans rien écrire.
"""
import json
import re
import io
from copy import deepcopy
from pathlib import Path
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy import select, delete, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.exams.import_parsers import PARSERS, attach_explanations
from app.modules.exams.models import Exam, Level, Subject, Module, Teil
from app.modules.questions.models import Question
from app.shared.exceptions.http import BadRequestException, NotFoundException
from app.modules.exams.import_normalize import normalize_exam_json

def _extract_provider(data: dict) -> str:
    mapping = {
        "telc": "TELC", "goethe": "Goethe", "ösd": "ÖSD", "osd": "ÖSD",
        "testdaf": "TestDaF", "ecl": "ECL",
    }
    provider = data.get("provider", "").lower().strip()
    if provider in mapping:
        return mapping[provider]

    name = data.get("name", "").lower()
    if "testdaf" in name:
        return "TestDaF"
    if re.search(r"\becl\b", name):
        return "ECL"
    if "telc" in name:
        return "TELC"
    if "ösd" in name or "osd" in name:
        return "ÖSD"
    if "goethe" in name:
        return "Goethe"
    return "Unknown"


def _normalize_slug(value: str) -> str:
    """'Hörverstehen' -> 'hoerverstehen', 'mündlicher ausdruck' -> 'muendlicher_ausdruck'."""
    s = (value or "").strip().lower()
    for src, dst in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(src, dst)
    s = re.sub(r"[\s\-]+", "_", s)
    return re.sub(r"[^a-z0-9_]", "", s)

# Variantes de format_type rencontrées dans les JSON
FORMAT_ALIASES = {
    "zuordnung_paragrafen": "zuordnung_paragraphen",
}


def _normalize_format(value: str) -> str:
    """'lückentext_sätze' -> 'lueckentext_saetze', 'zuordnung_paragrafen' -> 'zuordnung_paragraphen'."""
    fmt = _normalize_slug(value)
    return FORMAT_ALIASES.get(fmt, fmt)


def _subject_number_from(data: dict, filename: str | None) -> int | None:
    """Numéro du sujet : champ du JSON ('subject_number', 'sujet', 'number'),
    sinon nom du fichier (sujet3.json, subject_3.json, topic3.json, thema-3.json -> 3)."""
    for key in ("subject_number", "sujet", "number"):
        value = data.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value > 0:
            return value
        if isinstance(value, str) and value.strip().isdigit() and int(value) > 0:
            return int(value)
    if filename:
        match = re.search(r"(?:sujet|subject|topic|thema)[_\-\s]?(\d+)", filename, re.IGNORECASE)
        if match and int(match.group(1)) > 0:
            return int(match.group(1))
    return None

# Champs de contexte d'un Teil gardés tels quels dans Teil.config (affichage).
# Jamais de solution ici : config est envoyé à l'apprenant.
TEIL_DISPLAY_KEYS = (
    "name", "topic", "thema", "situation", "article_title", "document_type",
    "person", "speaker", "radio_name", "institution", "fragestellung",
    "stimulus_anzeige", "speakers", "beispiel", "hinweis", "wortschatz_thema",
    "reading_time_seconds", "reading_time_announcement", "preparation_minutes",
)

# scoring_model par défaut quand le JSON n'en fournit pas
DEFAULT_SCORING_MODEL = {
    "TELC": "per_module_weighted",
}

# Règles de réussite par défaut, écrites dans Level.exam_config à l'import
DEFAULT_PASS_RULES = {
    # Seuils indicatifs en % (les seuils officiels varient selon la session)
    "TestDaF": {"pass_rule": "tdn_levels", "tdn_thresholds": {"5": 78, "4": 63, "3": 45}},
        # ECL : au moins 40 % dans chaque module ET au moins 60 % de moyenne.
    # Certificat partiel écrit (Lesen + Schreiben) ou oral (Hören + Sprechen), mêmes règles.
    "ECL": {
        "pass_rule": "ecl",
        "module_min": 40,
        "average_min": 60,
        "teilpruefungen": {"schriftlich": ["lesen", "schreiben"], "muendlich": ["horen", "sprechen"]},
    },
}

# Teile notés en nombre d'items, module ramené à 100 (ex. Goethe : 30 items -> 100)
SCALED_PROVIDERS = {"Goethe"}

# Somme des max_score des Teile = max_score du module, obligatoirement
STRICT_SUM_PROVIDERS = {"TELC", "ÖSD", "TestDaF"}

# TestDaF digital : contexte d'affichage gardé dans Teil.config.
# Exclus volontairement (ils donnent la réponse) : transcript_marked, et la
# transcription de woerter_im_transkript (l'écart avec transcript_shown = la solution).
TESTDAF_CONFIG_KEYS = (
    "name",
    "medium", "max_plays", "video_file", "slide",
    "segments", "options", "options_reusable", "begriffspaar", "tabelle", "tabelle_title",
    "grafik", "summary_title", "summary_sentences", "summary_hidden_while_listening",
    "transcript_shown",
    "prep_seconds", "speak_seconds", "listen_seconds", "audio_prompt", "audio_prompt_speaker",
    "stimulus_hidden_after_seconds", "grafik_seconds", "gliederung", "gliederung_title",
    "notizen_hinweis", "word_count_min",
    "renderer", "title", "context_image", "phases", "scoring_rule",
    "wortschatz", "modellantwort",
)

# ECL : exemple 0 (affiché avec sa réponse, comme dans l'examen), oral, images du Teil 3
ECL_CONFIG_KEYS = (
    "beispiel", "leitfragen", "moegliche_fragen", "bilder", "bewertet", "duration_minutes","dauer"
)

# Formats dont la transcription ne doit pas partir chez l'apprenant
HIDDEN_TRANSCRIPTION_FORMATS = {"woerter_im_transkript"}

# Clés de solution à ne jamais laisser dans Teil.config (envoyé à l'apprenant)
SOLUTION_KEYS = {"answer", "answers", "explanation", "accepted_answers", "correct_answer", "rejected_answers"}


def _strip_solutions(value):
    """Copie de value sans les clés de solution, à toute profondeur."""
    if isinstance(value, dict):
        return {k: _strip_solutions(v) for k, v in value.items() if k not in SOLUTION_KEYS}
    if isinstance(value, list):
        return [_strip_solutions(v) for v in value]
    return value

def _is_auto_format(format_type: str) -> bool:
    """Formats corrigés automatiquement (une réponse attendue par question)."""
    return not (
        format_type == "free_text"
        or format_type.startswith("oral_")
        or format_type == "bildbeschreibung"
    )


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)

# TestDaF digital : écran du lecteur et déroulé des Aufgaben (Hören, Sprechen)
TESTDAF_RENDERERS = {
    "lueckentext_auswahl", "abschnitte_ordnen", "mc_akkordeon",
    "sprachhandlungen_zuordnen", "kategorien_matrix", "begriffspaar_tabelle",
    "saetze_markieren", "tabelle_kurzantwort", "begriffspaar_notizen",
    "woerter_markieren", "freitext", "sprechen_aufnahme",
}
TIMED_PHASES = {"preview", "review", "prep", "speak"}
AUDIO_PHASES = {"instructions_audio", "media", "stimulus_audio", "prompt_audio"}
SCORING_RULES = {"positions_capped", "transitions"}

def _validate_testdaf_teil(
    t: dict, module_slug: str, label: str, n_questions: int,
    errors: list[str], warnings: list[str],
) -> None:
    """renderer, scoring_rule et phases d'un Teil TestDaF.
    renderer et phases absents = avertissement (sujets pas encore migrés)."""
    renderer = t.get("renderer")
    if not renderer:
        warnings.append(f"{label} : 'renderer' absent (écran du lecteur non défini).")
    elif renderer not in TESTDAF_RENDERERS:
        errors.append(f"{label} : renderer '{renderer}' inconnu.")

    rule = t.get("scoring_rule")
    if rule is not None:
        if rule not in SCORING_RULES:
            errors.append(f"{label} : scoring_rule '{rule}' inconnue.")
        elif n_questions <= (t.get("max_score") or 0):
            errors.append(
                f"{label} : {rule} demande plus de positions ({n_questions}) "
                f"que de points ({t.get('max_score')})."
            )

    is_horen = "hor" in module_slug or "hoer" in module_slug
    is_sprechen = "sprechen" in module_slug
    if not (is_horen or is_sprechen):
        return

    phases = t.get("phases")
    if not phases:
        warnings.append(f"{label} : 'phases' absent (déroulé audio non défini).")
        return
    if not isinstance(phases, list):
        errors.append(f"{label} : 'phases' doit être une liste.")
        return

    for i, p in enumerate(phases, start=1):
        ptype = p.get("type") if isinstance(p, dict) else None
        if ptype in TIMED_PHASES:
            sec = p.get("seconds")
            if not _is_number(sec) or sec < 0 or (ptype in ("prep", "speak") and sec == 0):
                errors.append(f"{label} : phase {i} ({ptype}) sans durée valide.")
        elif ptype in AUDIO_PHASES:
            if not p.get("file"):
                errors.append(f"{label} : phase {i} ({ptype}) sans fichier audio.")
        else:
            errors.append(f"{label} : phase {i} de type inconnu '{ptype}'.")

    types = [p.get("type") for p in phases if isinstance(p, dict)]
    if is_horen and types.count("media") != 1:
        errors.append(f"{label} : une phase 'media' attendue, {types.count('media')} trouvée(s).")
    if is_sprechen:
        if types.count("speak") != 1:
            errors.append(f"{label} : une phase 'speak' attendue, {types.count('speak')} trouvée(s).")
        elif types[-1] != "speak":
            errors.append(f"{label} : la phase 'speak' doit être la dernière.")


def _audio_duration(content: bytes) -> float | None:
    """Durée d'un MP3 en secondes (sert au timer de l'Aufgabe), None si illisible."""
    try:
        from mutagen.mp3 import MP3
        return round(MP3(io.BytesIO(content)).info.length, 1)
    except Exception:
        return None
    
def _validate_exam_json(data: dict, provider: str) -> tuple[list[str], list[str]]:
    """Retourne (erreurs bloquantes, avertissements)."""
    errors: list[str] = []
    warnings: list[str] = []

    modules = data.get("modules") or []
    if not modules:
        errors.append("Aucun module dans le JSON.")

    seen_slugs: set[str] = set()

    for m in modules:
        name = m.get("name") or m.get("slug") or "?"
        slug = _normalize_slug(m.get("slug", ""))

        if not slug:
            errors.append(f"Module '{name}' : champ 'slug' manquant.")
        elif slug in seen_slugs:
            errors.append(f"Module '{name}' : slug '{slug}' en double.")
        seen_slugs.add(slug)

        mmax = m.get("max_score")
        if not _is_number(mmax) or mmax <= 0:
            errors.append(f"Module '{name}' : max_score manquant ou nul.")
            mmax = None

        teile = m.get("teile") or []
        if not teile:
            errors.append(f"Module '{name}' : aucun Teil.")
            continue

        teile_total = 0.0
        teil_maxes: list[float] = []
        seen_teile: set = set()
        # Teile au choix marqués 'wahl_gruppe' (TELC/ÖSD B2 : Aufgabe A ou B) :
        # chaque groupe compte une seule fois, pour son max.
        wahl_maxes: dict = {}

        for t in teile:
            tn = t.get("teil_number")
            label = f"{name} Teil {tn if tn is not None else '?'}"

            if tn is None:
                errors.append(f"{label} : champ 'teil_number' manquant.")
            elif tn in seen_teile:
                errors.append(f"{label} : numéro de Teil en double.")
            seen_teile.add(tn)

            fmt = _normalize_format(t.get("format_type", ""))
            parser = PARSERS.get(fmt)
            if not parser:
                errors.append(f"{label} : format '{fmt}' non supporté.")
                continue

            tmax = t.get("max_score")
            
            # ECL Sprechen Teil 1 (Vorstellung) : présent dans l'examen mais non noté
            if t.get("bewertet") is False and tmax == 0:
                continue
            
            if not _is_number(tmax) or tmax <= 0:
                errors.append(f"{label} : max_score manquant ou nul.")
                tmax = None
            else:
                teil_maxes.append(float(tmax))
                wahl = t.get("wahl_gruppe")
                if wahl is not None:
                    wahl_maxes[wahl] = max(wahl_maxes.get(wahl, 0.0), float(tmax))
                else:
                    teile_total += tmax

            try:
                questions = parser(t)
            except (KeyError, TypeError, AttributeError) as exc:
                errors.append(f"{label} : structure invalide (champ {exc} manquant ou mal formé).")
                continue

            if not questions:
                errors.append(f"{label} : aucune question trouvée.")
            elif (
                provider in SCALED_PROVIDERS
                and _is_auto_format(fmt)
                and tmax
                and len(questions) != tmax
            ):
                warnings.append(
                    f"{label} : {len(questions)} question(s) pour un max_score de {tmax:g} "
                    f"(question manquante ?)."
                )

            if provider == "TestDaF":
                _validate_testdaf_teil(t, slug, label, len(questions), errors, warnings)
                
        teile_total += sum(wahl_maxes.values())

        # Module a choix (ex. TELC B2 Schriftlicher Ausdruck : Aufgabe A ou B) :
        # chaque Teil vaut a elle seule le max du module, le candidat n'en traite qu'une.
        is_choice_module = (
            mmax
            and len(teil_maxes) > 1
            and len(teil_maxes) == len(teile)
            and all(abs(tm - mmax) <= 0.01 for tm in teil_maxes)
        )

        if (
            mmax
            and teile_total
            and not is_choice_module
            and abs(teile_total - mmax) > 0.01
        ):
            msg = (
                f"Module '{name}' : somme des Teile ({teile_total:g}) "
                f"différente du max du module ({mmax:g})."
            )
            if provider in STRICT_SUM_PROVIDERS:
                errors.append(msg)
            elif provider not in SCALED_PROVIDERS:
                warnings.append(msg)

    return errors, warnings


def _build_teil_config(teil_data: dict, format_type: str) -> dict | None:
    config = {}

    # Champs globaux présents sur n'importe quel format
    if "stimulus_text" in teil_data:
        config["stimulus_text"] = teil_data["stimulus_text"]
    if "texts" in teil_data:
        config["texts"] = _strip_solutions(teil_data["texts"])

    if format_type == "richtig_falsch":
        if "context" in teil_data:
            config["context"] = teil_data["context"]
            config["transcription"] = teil_data.get("transcription", "")
            config["audio_file"] = teil_data.get("audio_file", "")

    if format_type == "ja_nein":
        config["topic"] = teil_data.get("topic", "")

    if format_type == "matching":
        config["anzeigen"] = teil_data.get("anzeigen", {})

    if format_type == "zuordnung_speaker":
        config["speakers"] = teil_data.get("speakers", {})
        config["transcription"] = teil_data.get("transcription", "")

    if format_type == "qcm_abc":
        if "context" in teil_data:
            config["context"] = teil_data["context"]
            config["transcription"] = teil_data.get("transcription", "")
            config["audio_file"] = teil_data.get("audio_file", "")

    if format_type == "zuordnung_titre":
        config["titres"] = teil_data.get("titres", {})

    if format_type == "selektives_matching":
        config["anzeigen"] = teil_data.get("anzeigen", {})
        config["context"] = teil_data.get("context", "")

    if format_type == "qcm_gap_fill":
        config["text_with_gaps"] = teil_data.get("text_with_gaps", "")

    if format_type == "word_bank_gap_fill":
        config["text_with_gaps"] = teil_data.get("text_with_gaps", "")
        config["word_bank"] = teil_data.get("word_bank", {})

    if format_type == "oral_kennenlernen":
        config["topics"] = teil_data.get("topics", [])

    if format_type == "oral_thema":
        config["topic"] = teil_data.get("topic", "")
        config["opinion_a"] = teil_data.get("opinion_a", {})
        config["opinion_b"] = teil_data.get("opinion_b", {})

    if format_type == "zuordnung_personen":
        config["persons"] = teil_data.get("persons", {})

    if format_type == "lueckentext_saetze":
        config["article_text"] = teil_data.get("article_text", "")
        config["article_title"] = teil_data.get("article_title", "")
        config["candidates"] = teil_data.get("candidates", {})

    if format_type == "zuordnung_meinungen":
        config["opinions"] = teil_data.get("opinions", {})
        config["topic"] = teil_data.get("topic", "")

    if format_type == "zuordnung_paragraphen":
        config["headings"] = teil_data.get("headings", {})
        config["paragraphs"] = teil_data.get("paragraphs", {})

    # free_text : Schreiben (Goethe et TELC)
    if format_type == "free_text":
        if "stimulus_email" in teil_data:
            config["stimulus_email"] = teil_data["stimulus_email"]
        if "stimulus" in teil_data:
            config["stimulus"] = teil_data["stimulus"]
            config["stimulus_author"] = teil_data.get("stimulus_author", "")
        if "scenario" in teil_data:
            config["scenario"] = teil_data["scenario"]
        if "prompts" in teil_data:
            config["prompts"] = teil_data["prompts"]
        config["word_count_target"] = (
            teil_data.get("word_count_target") or teil_data.get("word_count_min") or 80
        )
        config["register"] = teil_data.get("register", "informell")
        config["text_type"] = teil_data.get("text_type", "")

    # Champs Hören
    if "audios" in teil_data:
        config["audios"] = _strip_solutions(teil_data.get("audios", []))
    if (
        "transcription" in teil_data
        and "transcription" not in config
        and format_type not in HIDDEN_TRANSCRIPTION_FORMATS
    ):
        config["transcription"] = teil_data["transcription"]
    if "context" in teil_data and "context" not in config:
        config["context"] = teil_data["context"]
    if "audio_file" in teil_data and "audio_file" not in config:
        config["audio_file"] = teil_data["audio_file"]

    # Nombre d'écoutes : 'ecoutes' (format actuel) ou 'max_plays' (ancien format)
    plays = teil_data.get("ecoutes") or teil_data.get("max_plays")
    if plays:
        config["max_plays"] = plays
    elif "audios" in teil_data:
        config["max_plays"] = 2

    if format_type == "gap_fill_letters":
        config["beispiele"] = teil_data.get("beispiele", [])
        config["thema"] = teil_data.get("thema", "")

    if format_type == "gap_fill_words":
        config["text_with_gaps"] = teil_data.get("text_with_gaps", "")
        config["beispiel"] = teil_data.get("beispiel", {})

    if format_type == "tableau_mixed":
        config["spalten"] = teil_data.get("spalten", [])
        config["zeilen"] = teil_data.get("zeilen", [])
        config["thema"] = teil_data.get("thema", "")
        config["transcription"] = teil_data.get("transcription", "")

    if format_type == "bildbeschreibung":
        config["kandidat_a"] = teil_data.get("kandidat_a", {})
        config["kandidat_b"] = teil_data.get("kandidat_b", {})

    if format_type == "oral_meinungsaustausch":
        config["thema"] = teil_data.get("thema", "")
        config["person1"] = teil_data.get("person1", {})
        config["person2"] = teil_data.get("person2", {})

    # TestDaF digital : tableaux, graphiques, résumés, textes à ordonner, temps de l'oral
    for key in TESTDAF_CONFIG_KEYS + ECL_CONFIG_KEYS:
        if key in teil_data and teil_data[key] is not None and key not in config:
            config[key] = teil_data[key]

    # Contexte commun à tout le Teil (nom, thème, article, Beispiel, temps de lecture...)
    for key in TEIL_DISPLAY_KEYS:
        if key in teil_data and key not in config:
            config[key] = teil_data[key]

    return config or None


def _to_minutes(value) -> int | None:
    """Accepte 20, "20", "3-5" ou "5-8" et renvoie un entier (borne haute pour une plage)."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return int(value)
    nums = re.findall(r"\d+", str(value))
    return int(nums[-1]) if nums else None

class ExamImportService:

    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Remplacement d'un sujet ──────────────────────────

    async def _ensure_replaceable(self, subject: Subject) -> None:
        """Refuse de remplacer un sujet déjà utilisé : ses réponses d'élèves seraient perdues."""
        from app.modules.assignments.models import Assignment
        from app.modules.exam_sessions.models import ExamSession

        sessions = (
            await self.db.execute(
                select(func.count()).select_from(ExamSession).where(ExamSession.subject_id == subject.id)
            )
        ).scalar() or 0
        assignments = (
            await self.db.execute(
                select(func.count()).select_from(Assignment).where(Assignment.subject_id == subject.id)
            )
        ).scalar() or 0

        if sessions or assignments:
            raise BadRequestException(
                detail=(
                    f"Le sujet {subject.subject_number} ne peut pas être remplacé : "
                    f"{sessions} session(s) d'élèves et {assignments} devoir(s) l'utilisent. "
                    f"Importez-le sous un autre numéro ou supprimez d'abord ces données."
                )
            )

    async def _clear_subject(self, subject: Subject) -> None:
        """Supprime modules, Teile et questions du sujet. Le sujet garde son id et son nom."""
        module_ids = select(Module.id).where(Module.subject_id == subject.id)
        teil_ids = select(Teil.id).where(Teil.module_id.in_(module_ids))
        await self.db.execute(delete(Question).where(Question.teil_id.in_(teil_ids)))
        await self.db.execute(delete(Teil).where(Teil.module_id.in_(module_ids)))
        await self.db.execute(delete(Module).where(Module.subject_id == subject.id))
        await self.db.flush()

    # ── Import JSON ──────────────────────────────────────

    async def import_from_json(
        self,
        json_bytes: bytes,
        filename: str | None = None,
        replace: bool = False,
        dry_run: bool = False,
    ) -> dict:
        try:
            data = json.loads(json_bytes.decode("utf-8"))
            data = normalize_exam_json(data)
        except Exception:
            raise BadRequestException(detail="Fichier JSON invalide.")

        slug = data.get("slug")
        if not slug:
            raise BadRequestException(detail="Le JSON doit contenir un champ 'slug'.")
        if not data.get("name"):
            raise BadRequestException(detail="Le JSON doit contenir un champ 'name' (nom de l'examen).")

        total_questions = 0
        log: list[str] = []

        # 0. Lecture seule : exam existant éventuel (pour connaître le provider)
        result = await self.db.execute(select(Exam).where(Exam.slug == slug))
        exam = result.scalar_one_or_none()
        provider = exam.provider if exam else _extract_provider(data)

        # 1. Validation complète AVANT toute écriture
        errors, warnings = _validate_exam_json(data, provider)
        if errors:
            raise BadRequestException(
                detail="Import refusé, barème ou structure incohérents :\n- " + "\n- ".join(errors)
            )
        log.extend(f"⚠️ {w}" for w in warnings)

        # 2. Exam : réutilisé ou créé
        if exam:
            log.append(f"↪️ Examen existant : {exam.name}")
        else:
            exam = Exam(
                name=data["name"],
                slug=slug,
                provider=provider,
                description=None,
                is_active=True,
            )
            self.db.add(exam)
            await self.db.flush()
            log.append(f"✅ Examen créé : {exam.name} ({provider})")

        # 3. Level : réutilisé ou créé
        # Niveau : 'cefr_code' ou 'level', comparé sans tenir compte de la casse (b2 = B2)
        raw_level = data.get("cefr_code") or data.get("level")
        cefr_code = (raw_level.strip().upper() if isinstance(raw_level, str) and raw_level.strip() else "B1")
        result = await self.db.execute(
            select(Level).where(
                Level.exam_id == exam.id,
                func.upper(Level.cefr_code) == cefr_code,
            )
        )
        level = result.scalar_one_or_none()
        # Goethe : 'pass_threshold_percent' ; TELC : pas de scoring_model dans le JSON
        pass_threshold = data.get("pass_threshold") or data.get("pass_threshold_percent") or 60
        scoring_model = data.get("scoring_model") or DEFAULT_SCORING_MODEL.get(exam.provider)
        if level:
            log.append(f"↪️ Niveau existant : {cefr_code}")
        else:
            level = Level(
                exam_id=exam.id,
                cefr_code=cefr_code,
                total_pass_score=pass_threshold,
                scoring_notes=scoring_model or "",
                display_order=0,
                is_free=False,
                exam_config={
                    "scoring_model": scoring_model,
                    "pass_threshold": pass_threshold,
                    **DEFAULT_PASS_RULES.get(exam.provider, {}),
                    # TestDaF : échelle 0-20 par module et bandes TDN fournies par le JSON
                    **({"scoring_details": data["scoring_details"]} if data.get("scoring_details") else {}),
                },
            )
            self.db.add(level)
            await self.db.flush()
            log.append(f"✅ Niveau créé : {cefr_code}")

        # 4. Sujet : numéro du JSON ou du fichier, sinon le suivant
        number = _subject_number_from(data, filename)
        subject: Subject | None = None
        action = "created"
        # « Remplacer » coché : on ne crée jamais de nouveau sujet en silence
        if replace and not subject:
            raise BadRequestException(
                detail=(
                    f"Remplacement impossible : aucun sujet trouvé pour {exam.name} {cefr_code}, "
                    f"numéro {number if number is not None else 'absent du fichier'}. "
                    f"Vérifiez 'slug', 'cefr_code' et 'subject_number' dans le JSON "
                    f"(ou nommez le fichier sujetN.json), ou décochez « Remplacer » pour créer un nouveau sujet."
                )
            )
            
        if number is not None:
            result = await self.db.execute(
                select(Subject).where(
                    Subject.level_id == level.id,
                    Subject.subject_number == number,
                )
            )
            subject = result.scalar_one_or_none()

        if subject:
            if not replace:
                raise BadRequestException(
                    detail=(
                        f"Le sujet {number} existe déjà pour {exam.name} {cefr_code}. "
                        f"Cochez « Remplacer » pour l'écraser."
                    )
                )
            await self._ensure_replaceable(subject)
            await self._clear_subject(subject)
            action = "replaced"
            log.append(f"🔄 Sujet {number} : ancien contenu supprimé, réimport")
        else:
            if number is None:
                result = await self.db.execute(
                    select(func.max(Subject.subject_number)).where(Subject.level_id == level.id)
                )
                number = (result.scalar() or 0) + 1
                log.append(f"⚠️ Numéro de sujet absent du fichier : attribué automatiquement ({number})")
            subject = Subject(
                level_id=level.id,
                subject_number=number,
                name=f"Sujet {number}",
                is_active=True,
            )
            self.db.add(subject)
            await self.db.flush()
            log.append(f"✅ Sujet créé : Sujet {number}")

        # 5. Modules → Teile → Questions (toujours neufs : le sujet est neuf ou vidé)
        for order, module_data in enumerate(data.get("modules", [])):
            module = Module(
                subject_id=subject.id,
                slug=_normalize_slug(module_data["slug"]),
                name=module_data["name"],
                time_limit_minutes=module_data.get("time_limit_minutes", 60),
                max_score=module_data["max_score"],
                display_order=order,
            )
            self.db.add(module)
            await self.db.flush()
            log.append(f"  ✅ Module : {module.name} ({module.slug})")

            for teil_data in module_data.get("teile", []):
                format_type = _normalize_format(teil_data.get("format_type", ""))
                teil = Teil(
                    module_id=module.id,
                    teil_number=teil_data["teil_number"],
                    format_type=format_type,
                    instructions=teil_data.get("instructions"),
                    max_score=teil_data["max_score"],
                    time_minutes=_to_minutes(teil_data.get("time_minutes") or teil_data.get("duration_minutes")),
                    config=_build_teil_config(teil_data, format_type),
                )
                self.db.add(teil)
                await self.db.flush()

                questions_data = attach_explanations(teil_data, PARSERS[format_type](teil_data))

                # ECL : numéro affiché dans l'examen (1-10 par Teil), la numérotation interne reste continue
                display_numbers = {
                    q.get("number"): q["display_number"]
                    for q in teil_data.get("questions", [])
                    if isinstance(q, dict) and q.get("display_number") is not None
                }
                for q in questions_data:
                    if q["question_number"] in display_numbers:
                        q["content"] = {**q["content"], "display_number": display_numbers[q["question_number"]]}

                instances = [Question(teil_id=teil.id, **q) for q in questions_data]
                self.db.add_all(instances)
                total_questions += len(instances)
                log.append(
                    f"    ✅ Teil {teil.teil_number} ({format_type}) : "
                    f"{len(instances)} questions, {teil.max_score:g} pts"
                )

        # 6. Import à blanc : on annule tout ; sinon on enregistre
        if dry_run:
            await self.db.rollback()
            log.insert(0, "🧪 Vérification à blanc : rien n'a été enregistré.")
        else:
            await self.db.commit()

        return {
            "success": True,
            "dry_run": dry_run,
            "action": action,
            "exam_name": data["name"],
            "cefr_code": cefr_code,
            "subject_number": number,
            "total_questions": total_questions,
            "log": log,
        }

    # ── Import Audio (multi-fichiers) ────────────────────

    async def import_audio_files(
        self,
        exam_id: UUID,
        files: list[UploadFile],
        subject_number: int,
    ) -> dict:
        """
        Reçoit plusieurs fichiers MP3 et les associe aux questions.

        Convention de nommage :
          horen_teil1_audio1.mp3  → Hören, Teil 1, audio_number 1
          horen_teil1_audio2.mp3  → Hören, Teil 1, audio_number 2
          horen_teil2.mp3         → Hören, Teil 2 (1 seul audio long)
          horen_teil3_audio1.mp3  → Hören, Teil 3, audio_number 1
        """
        # Vérifier exam
        result = await self.db.execute(select(Exam).where(Exam.id == exam_id))
        exam = result.scalar_one_or_none()
        if not exam:
            raise NotFoundException(resource="Exam", identifier=str(exam_id))

        # Trouver le subject
        result = await self.db.execute(
            select(Subject)
            .join(Level, Level.id == Subject.level_id)
            .where(
                Level.exam_id == exam_id,
                Subject.subject_number == subject_number,
            )
        )
        subject = result.scalar_one_or_none()
        if not subject:
            raise NotFoundException(
                resource="Subject",
                identifier=f"Sujet {subject_number} de l'exam {exam_id}"
            )

        # Dossier de destination
        storage_dir = Path(f"storage/audio/exams/{exam_id}/subjects/{subject.id}")
        storage_dir.mkdir(parents=True, exist_ok=True)

        updated = 0
        skipped = 0
        log = []

        # Module Hören (obligatoire) et module Sprechen (TestDaF : consignes orales en audio)
        result = await self.db.execute(
            select(Module).where(
                Module.subject_id == subject.id,
                or_(
                    Module.slug.ilike("%horen%"),
                    Module.slug.ilike("%hören%"),
                    Module.slug.ilike("%hoeren%"),
                    Module.slug.ilike("%hoerverstehen%"),
                    Module.slug.ilike("%hörverstehen%"),
                ),
            ),
        )
        horen_module = result.scalar_one_or_none()
        if not horen_module:
            raise NotFoundException(
                resource="Module Hören",
                identifier=f"Sujet {subject_number}"
            )
        result = await self.db.execute(
            select(Module).where(
                Module.subject_id == subject.id,
                or_(Module.slug.ilike("%sprechen%"), Module.slug.ilike("%muendlich%")),
            ),
        )
        sprechen_module = result.scalar_one_or_none()

        for upload in files:
            filename = upload.filename or ""
            if not filename.lower().endswith(".mp3"):
                log.append(f"⚠️ {filename} : pas un MP3, ignoré.")
                skipped += 1
                continue

            base = Path(filename).stem  # ex: horen_teil1_audio1, testdaf_duo_mt_hoeren_aufgabe3
            parts = base.lower().split("_")

            # Extraire teil_number : 'teilN' ou 'aufgabeN' (TestDaF)
            try:
                teil_part = next(p for p in parts if re.fullmatch(r"(teil|aufgabe)\d+", p))
                teil_number = int(re.sub(r"\D", "", teil_part))
            except (StopIteration, ValueError):
                log.append(
                    f"⚠️ {filename} : nom non reconnu "
                    f"(attendu : horen_teilN_audioM.mp3 ou ..._hoeren_aufgabeN.mp3), ignoré."
                )
                skipped += 1
                continue

            # Module visé : Sprechen si le nom le dit, sinon Hören
            target_module = horen_module
            if "sprechen" in parts:
                if not sprechen_module:
                    log.append(f"⚠️ {filename} : module Sprechen introuvable, ignoré.")
                    skipped += 1
                    continue
                target_module = sprechen_module

            # Extraire audio_number (optionnel)
            audio_number = None
            for p in parts:
                if re.fullmatch(r"audio\d+", p):
                    try:
                        audio_number = int(p.replace("audio", ""))
                    except ValueError:
                        pass
                    break

            # Trouver le Teil
            result = await self.db.execute(
                select(Teil).where(
                    Teil.module_id == target_module.id,
                    Teil.teil_number == teil_number,
                )
            )
            teil = result.scalar_one_or_none()
            if not teil:
                log.append(f"⚠️ {filename} : Teil {teil_number} introuvable.")
                skipped += 1
                continue

            # Sauvegarder le fichier
            dest_path = storage_dir / filename
            content = await upload.read()
            dest_path.write_bytes(content)
            relative_path = f"exams/{exam_id}/subjects/{subject.id}/{filename}"

            # TestDaF : fichier d'une phase du déroulé (consigne, Hörtext, stimulus, question)
            phases = (teil.config or {}).get("phases") or []
            phase_idx = [
                i for i, p in enumerate(phases)
                if isinstance(p, dict) and Path(str(p.get("file", ""))).name.lower() == filename.lower()
            ]
            if phase_idx:
                config = deepcopy(teil.config)
                duration = _audio_duration(content)
                for i in phase_idx:
                    config["phases"][i]["file"] = relative_path
                    if duration:
                        config["phases"][i]["duration_seconds"] = duration
                teil.config = config
                kinds = ", ".join(phases[i]["type"] for i in phase_idx)
                log.append(
                    f"✅ {filename} → Teil {teil_number}, phase {kinds}"
                    + (f" ({duration:g} s)" if duration else " (durée illisible)")
                )
                continue
            
            # Mettre à jour les questions
            result = await self.db.execute(
                select(Question).where(Question.teil_id == teil.id)
            )
            questions = result.scalars().all()

            q_updated = 0
            if audio_number is not None:
                # Teil avec plusieurs audios : matcher par audio_number dans content
                for q in questions:
                    content_data = q.content or {}
                    if content_data.get("audio_number") == audio_number:
                        q.audio_file = relative_path
                        q_updated += 1
            else:
                # Teil découpé en plusieurs audios (Goethe Hören 1 : audio1..audio5) :
                # un fichier global écraserait l'association question par question
                # telc B2 : audio_number sert à regrouper les questions, mais le
                # Teil n'a qu'un enregistrement. On ne bloque que si les questions
                # pointent déjà vers des fichiers distincts (cas Goethe).
                current_files = {q.audio_file for q in questions if q.audio_file}
                if len(current_files) > 1:
                    log.append(
                        f"⚠️ {filename} : Teil {teil_number} attend des fichiers "
                        f"..._teil{teil_number}_audioN.mp3, fichier global ignoré."
                    )
                    skipped += 1
                    continue
                # Teil avec 1 seul audio long : toutes les questions du teil
                for q in questions:
                    q.audio_file = relative_path
                    q_updated += 1
                # Mettre à jour aussi le config du Teil
                config = dict(teil.config or {})
                config["audio_file"] = relative_path
                teil.config = config

            updated += q_updated
            log.append(f"✅ {filename} → {q_updated} question(s) mises à jour")

        await self.db.commit()

        return {
            "success": True,
            "exam_id": str(exam_id),
            "subject_number": subject_number,
            "files_processed": len(files) - skipped,
            "files_skipped": skipped,
            "questions_updated": updated,
            "log": log,
        }