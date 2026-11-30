"""
app/modules/exams/import_parsers.py

Parsers JSON -> dicts de questions.
Partagés entre scripts/import_exam.py et import_service.py

Les champs de contexte communs à tout un Teil (name, topic, thema, situation,
article_title, sprachliche_mittel du Teil...) sont gardés dans Teil.config par
import_service._build_teil_config. Ici on ne met que ce qui concerne chaque question.
Ne jamais mettre de solution dans content : content est envoyé à l'apprenant.
"""


def parse_richtig_falsch(teil_data: dict) -> list[dict]:
    plays = teil_data.get("ecoutes") or teil_data.get("max_plays", 2)
    questions = []

    if "audios" in teil_data:
        for audio in teil_data.get("audios", []):
            audio_file = audio.get("audio_file", "")
            if audio_file:
                audio_file = audio_file.replace("\\", "/")
            for q in audio.get("questions", []):
                questions.append({
                    "question_number": q["number"],
                    "question_type": "richtig_falsch",
                    "content": {
                        "statement": q["statement"],
                        "audio_type": audio.get("audio_type", ""),
                        "transcription": audio.get("transcription", ""),
                        "audio_number": audio.get("audio_number"),
                        "max_plays": plays,
                    },
                    "correct_answer": {"answer": q["answer"]},
                    "points": 1,
                    "audio_file": audio_file or None,
                })
        return questions

    # ÖSD Hören T1 : questions regroupées par Abschnitt de l'audio
    abschnitt_of: dict = {}
    for ab in teil_data.get("abschnitte") or []:
        for qn in ab.get("questions") or []:
            abschnitt_of[qn] = ab.get("number")

    for q in teil_data.get("questions", []):
        content = {"statement": q["statement"]}
        if q["number"] in abschnitt_of:
            content["abschnitt"] = abschnitt_of[q["number"]]
        # Start Deutsch 1 Lesen 3 : panneau propre à la question (lieu + texte)
        for key in ("context", "text"):
            if q.get(key):
                content[key] = q[key]
        questions.append({
            "question_number": q["number"],
            "question_type": "richtig_falsch",
            "content": content,
            "correct_answer": {"answer": q["answer"]},
            "points": 1,
            "audio_file": None,
        })
    return questions


def parse_ja_nein(teil_data: dict) -> list[dict]:
    # Goethe B1 Lesen T4 : la question commune ("Ist die Person dafür oder dagegen...")
    fragestellung = teil_data.get("fragestellung", "")
    return [{
        "question_number": q["number"],
        "question_type": "ja_nein",
        "content": {
            "author": q.get("author", ""),
            "text": q.get("text", ""),
            "statement": q.get("statement", "") or fragestellung,
            "fragestellung": fragestellung,
        },
        "correct_answer": {"answer": q["answer"]},
        "points": 1,
        "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_qcm_abc(teil_data: dict) -> list[dict]:
    questions = []
    if "texts" in teil_data:
        for text_block in teil_data["texts"]:
            stimulus = text_block.get("stimulus_text", "")
            for q in text_block.get("questions", []):
                questions.append({
                    "question_number": q["number"],
                    "question_type": "qcm_abc",
                    "content": {
                        "stem": q["stem"],
                        "options": q["options"],
                        "stimulus_text": stimulus,
                        "source": text_block.get("source", ""),
                        "text_number": text_block.get("text_number"),
                    },
                    "correct_answer": {"answer": q["answer"]},
                    "points": 1, "audio_file": None,
                })
    else:
        for q in teil_data.get("questions", []):
            content = {"stem": q["stem"], "options": q["options"]}
            # Start Deutsch : adresse des pages web (Lesen 2), réponses en images (Hören 1)
            if q.get("option_sources"):
                content["option_sources"] = q["option_sources"]
            if q.get("image_options"):
                content["image_options"] = True
            questions.append({
                "question_number": q["number"],
                "question_type": "qcm_abc",
                "content": content,
                "correct_answer": {"answer": q["answer"]},
                "points": 1, "audio_file": None,
            })
    return questions


def parse_matching(teil_data: dict) -> list[dict]:
    # Goethe B1 Lesen T3 : anzeigen = {lettre: {title, text, contact}}
    anzeigen = teil_data.get("anzeigen", {})
    return [{
        "question_number": q["number"],
        "question_type": "matching",
        "content": {"situation": q["situation"], "anzeigen": anzeigen},
        "correct_answer": {"answer": q["answer"]},
        "points": 1, "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_mixed_richtig_falsch_qcm(teil_data: dict) -> list[dict]:
    plays = teil_data.get("ecoutes") or teil_data.get("max_plays", 2)
    questions = []
    for audio in teil_data.get("audios", []):
        audio_file = (audio.get("audio_file", "") or "").replace("\\", "/")
        for q in audio.get("questions", []):
            q_type = q.get("type", "richtig_falsch")
            content = {
                "audio_type": audio.get("audio_type", ""),
                "transcription": audio.get("transcription", ""),
                "audio_number": audio.get("audio_number"),
                "max_plays": plays,
            }
            if q_type == "richtig_falsch":
                content["statement"] = q["statement"]
            else:
                content["stem"] = q["stem"]
                content["options"] = q["options"]
            questions.append({
                "question_number": q["number"],
                "question_type": q_type,
                "content": content,
                "correct_answer": {"answer": q["answer"]},
                "points": 1,
                "audio_file": audio_file or None,
            })
    return questions


def parse_zuordnung_speaker(teil_data: dict) -> list[dict]:
    speakers = teil_data.get("speakers", {})
    return [{
        "question_number": q["number"],
        "question_type": "zuordnung_speaker",
        "content": {"statement": q["statement"], "speakers": speakers},
        "correct_answer": {"answer": q["answer"]},
        "points": 1, "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_free_text(teil_data: dict) -> list[dict]:
    content = {
        "word_count_target": teil_data.get("word_count_target", 80),
        "text_type": teil_data.get("text_type", ""),
        "register": teil_data.get("register", "informell"),
    }

    # TELC : réponse à un e-mail reçu
    if teil_data.get("stimulus_email"):
        content["stimulus_email"] = teil_data["stimulus_email"]

    # Goethe : commentaire d'un message de forum (str ou {author, text, title})
    if teil_data.get("stimulus"):
        content["stimulus"] = teil_data["stimulus"]
        content["stimulus_author"] = teil_data.get("stimulus_author", "")

    # Sujet simple : topic (Goethe forum) ou scenario (Goethe/TELC message)
    if teil_data.get("topic"):
        content["topic"] = teil_data["topic"]

    # "scenario" (Goethe/TELC) ou "situation" (Goethe-ÖSD B1) : même rôle
    if teil_data.get("scenario"):
        content["scenario"] = teil_data["scenario"]
    elif teil_data.get("situation"):
        content["scenario"] = teil_data["situation"]

    if teil_data.get("recipient"):
        content["recipient"] = teil_data["recipient"]

    # Cas "variantes d'opinion" (ÖSD B2) : gère prompts/leitpunkte plus bas
    has_opinion_variants = bool(
        teil_data.get("variante_a") or teil_data.get("variante_b")
    )

    # "prompts" (Goethe/TELC) ou "leitpunkte" (Goethe-ÖSD B1) : même rôle
    if teil_data.get("prompts"):
        content["prompts"] = teil_data["prompts"]
    elif teil_data.get("leitpunkte") and not has_opinion_variants:
        content["prompts"] = teil_data["leitpunkte"]

    # TELC/ÖSD B2 : choix entre 2 thèmes de lettre ("themen" liste)
    if teil_data.get("themen"):
        content["themes"] = {
            str(th["nummer"]): {
                "titel": th.get("titel", ""),
                "stimulus": th.get("stimulus", ""),
                "prompts": th.get("prompts", []),
            }
            for th in teil_data["themen"]
        }

    # ÖSD : e-mail de réclamation structurée (promesses vs réalité)
    if teil_data.get("versprechen") or teil_data.get("probleme"):
        content["info_comparison"] = {
            "anbieter": teil_data.get("anbieter", ""),
            "situation": teil_data.get("situation", ""),
            "versprechen": teil_data.get("versprechen", []),
            "probleme": teil_data.get("probleme", []),
            "kontakt": teil_data.get("kontakt", ""),
        }

    # ÖSD : choix entre 2 variantes d'opinion + leitpunkte communs
    if has_opinion_variants:
        variants = {}
        for key in ("a", "b"):
            v = teil_data.get(f"variante_{key}")
            if v:
                aeusserungen = list(v.get("aeusserungen") or [])
                schlagzeilen = list(v.get("schlagzeilen") or [])
                variants[key] = {
                    "thema": v.get("thema", ""),
                    "type": "schlagzeilen" if schlagzeilen and not aeusserungen else "aeusserungen",
                    "aussagen": aeusserungen + schlagzeilen,
                }
        content["opinion_variants"] = variants
        content["leitpunkte"] = teil_data.get("leitpunkte", [])

    # TestDaF Aufgabe 2 (Zusammenfassung) : texte source + description du graphique
    if teil_data.get("source_text"):
        content["source_text"] = teil_data["source_text"]
    if teil_data.get("graph_description"):
        content["graph_description"] = teil_data["graph_description"]

    # TestDaF digital : thème (Aufgabe 1), question + texte + graphique (Aufgabe 2), minimum de mots
    for key in ("thema", "fragestellung", "stimulus_text", "grafik", "statements"):
        if teil_data.get(key):
            content[key] = teil_data[key]
    if teil_data.get("word_count_min"):
        content["word_count_min"] = teil_data["word_count_min"]
        if "word_count_target" not in teil_data:
            content["word_count_target"] = teil_data["word_count_min"]

    correct_answer = {
        "musterlösung": teil_data.get("musterlösung", "") or teil_data.get("musterloesung", ""),
        "musterloesung_thema1": teil_data.get("musterloesung_thema1", ""),
        "musterloesung_thema2": teil_data.get("musterloesung_thema2", ""),
        "scoring_criteria": teil_data.get("scoring_criteria", {}),
    }
    # TestDaF (DUO) : pistes de correction quand il n'y a pas de Musterlösung complète
    if teil_data.get("loesungshinweise"):
        correct_answer["loesungshinweise"] = teil_data["loesungshinweise"]
    # ÖSD B2 : un corrigé modèle par variante
    for key in ("a", "b"):
        v = teil_data.get(f"variante_{key}") or {}
        if v.get("musterloesung"):
            correct_answer[f"musterloesung_variante_{key}"] = v["musterloesung"]

    return [{
        "question_number": 1,
        "question_type": "free_text",
        "content": content,
        "correct_answer": correct_answer,
        "points": teil_data.get("max_score", 40),
        "audio_file": None,
    }]


def parse_oral(teil_data: dict, question_type: str) -> list[dict]:
    content = {
        "scenario": teil_data.get("scenario", ""),
        "prompts": teil_data.get("prompts") or teil_data.get("leitpunkte", []),
        "tasks": teil_data.get("tasks", []),
    }
    if "titel" in teil_data:
        content["titel"] = teil_data["titel"]
    if "themes" in teil_data:
        content["themes"] = teil_data["themes"]
    # Diskussion (TELC B2 Teil 2) : titre + thème résumé
    if "diskussion_titel" in teil_data:
        content["diskussion_titel"] = teil_data["diskussion_titel"]
    if "diskussion_thema" in teil_data:
        content["diskussion_thema"] = teil_data["diskussion_thema"]
    # Texte de support (TELC B2 Teil 2 : article de presse à discuter)
    if teil_data.get("text"):
        content["text"] = teil_data["text"]
    # Avis de personnes sur le thème (autre forme de support du Teil 2)
    if teil_data.get("meinungen"):
        content["meinungen"] = teil_data["meinungen"]
    if teil_data.get("sprachliche_mittel"):
        content["sprachliche_mittel"] = teil_data["sprachliche_mittel"]
    # Goethe B1 Teil 1 : un Leitpunkt libre au choix du candidat
    if "leitpunkt_libre" in teil_data:
        content["leitpunkt_libre"] = bool(teil_data["leitpunkt_libre"])
    # Start Deutsch : cartes avec un mot ou une image
    if teil_data.get("karten_typ"):
        content["karten_typ"] = teil_data["karten_typ"]
    return [{
        "question_number": 1,
        "question_type": question_type,
        "content": content,
        "correct_answer": {"scoring_criteria": teil_data.get("scoring_criteria", {})},
        "points": teil_data.get("max_score", 32),
        "audio_file": None,
    }]


def parse_zuordnung_titre(teil_data: dict) -> list[dict]:
    titres = teil_data.get("titres", {})

    # Structure Goethe/TELC : "questions" avec number/stimulus_text/answer
    if teil_data.get("questions"):
        return [{
            "question_number": q["number"],
            "question_type": "zuordnung_titre",
            "content": {"stimulus_text": q["stimulus_text"], "titres": titres},
            "correct_answer": {"answer": q["answer"]},
            "points": 5,
            "audio_file": None,
        } for q in teil_data["questions"]]

    # Structure ÖSD B2 : "texte" avec text_number/content/answer
    if teil_data.get("texte"):
        return [{
            "question_number": q["text_number"],
            "question_type": "zuordnung_titre",
            "content": {"stimulus_text": q["content"], "titres": titres},
            "correct_answer": {"answer": q["answer"]},
            "points": 5,
            "audio_file": None,
        } for q in teil_data["texte"]]

    return []


def parse_selektives_matching(teil_data: dict) -> list[dict]:
    anzeigen = teil_data.get("anzeigen", {})
    return [{
        "question_number": q["number"],
        "question_type": "selektives_matching",
        "content": {"situation": q["situation"], "anzeigen": anzeigen},
        "correct_answer": {"answer": q["answer"]},
        "points": 1, "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_qcm_gap_fill(teil_data: dict) -> list[dict]:
    text_with_gaps = teil_data.get("text_with_gaps", "")
    return [{
        "question_number": q["number"],
        "question_type": "qcm_gap_fill",
        "content": {"text_with_gaps": text_with_gaps, "gap_number": q["number"], "options": q["options"]},
        "correct_answer": {"answer": q["answer"]},
        "points": 1, "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_word_bank_gap_fill(teil_data: dict) -> list[dict]:
    text_with_gaps = teil_data.get("text_with_gaps", "")
    word_bank = teil_data.get("word_bank", {})
    return [{
        "question_number": q["number"],
        "question_type": "word_bank_gap_fill",
        "content": {"text_with_gaps": text_with_gaps, "gap_number": q["number"], "word_bank": word_bank},
        "correct_answer": {"answer": q["answer"]},
        "points": 1, "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_oral_kennenlernen(teil_data: dict) -> list[dict]:
    content = {
        "topics": teil_data.get("topics", []),
        "instructions": teil_data.get("instructions", ""),
    }
    # ÖSD : variante avec situation/thema/hinweis/leitfragen
    if teil_data.get("situation"):
        content["situation"] = teil_data["situation"]
        content["thema"] = teil_data.get("thema", "")
        content["hinweis"] = teil_data.get("hinweis", "")
        content["leitfragen"] = teil_data.get("leitfragen", [])
        content["wortschatz_thema"] = teil_data.get("wortschatz_thema", "")
    return [{
        "question_number": 1,
        "question_type": "oral_kennenlernen",
        "content": content,
        "correct_answer": {"scoring_criteria": teil_data.get("scoring_criteria", {})},
        "points": teil_data.get("max_score", 15),
        "audio_file": None,
    }]


def parse_oral_monologue(teil_data: dict) -> list[dict]:
    content = {}
    # Goethe B2 : choix kandidat_a/kandidat_b (thèmes + leitpunkte)
    if teil_data.get("kandidat_a") or teil_data.get("kandidat_b"):
        content["kandidat_a"] = teil_data.get("kandidat_a", {})
        content["kandidat_b"] = teil_data.get("kandidat_b", {})
    # TELC B2 / Goethe B1 : thèmes avec Folien/slides
    if teil_data.get("themes"):
        content["themes"] = teil_data["themes"]
    if teil_data.get("titel"):
        content["titel"] = teil_data["titel"]
    if teil_data.get("sprachliche_mittel"):
        content["sprachliche_mittel"] = teil_data["sprachliche_mittel"]
    return [{
        "question_number": 1,
        "question_type": "oral_monologue",
        "content": content,
        "correct_answer": {"scoring_criteria": teil_data.get("scoring_criteria", {})},
        "points": teil_data.get("max_score", 32),
        "audio_file": None,
    }]


def parse_oral_discussion(teil_data: dict) -> list[dict]:
    content = {
        "question": teil_data.get("question", ""),
        "tasks": teil_data.get("tasks", []),
        "hints": teil_data.get("hints", []),
    }
    # Goethe B2 Teil 2 : position / zustimmen / widersprechen / zusammenfassen
    if teil_data.get("sprachliche_mittel"):
        content["sprachliche_mittel"] = teil_data["sprachliche_mittel"]
    return [{
        "question_number": 1,
        "question_type": "oral_discussion",
        "content": content,
        "correct_answer": {"scoring_criteria": teil_data.get("scoring_criteria", {})},
        "points": teil_data.get("max_score", 32),
        "audio_file": None,
    }]


def parse_oral_thema(teil_data: dict) -> list[dict]:
    content = {
        "topic": teil_data.get("topic", ""),
        "person_a": teil_data.get("person_a", {}),
        "person_b": teil_data.get("person_b", {}),
        "instructions": teil_data.get("instructions", ""),
    }
    # TELC B1 Teil 2 : formules pour donner son avis
    if teil_data.get("sprachliche_mittel"):
        content["sprachliche_mittel"] = teil_data["sprachliche_mittel"]
    return [{
        "question_number": 1,
        "question_type": "oral_thema",
        "content": content,
        "correct_answer": {"scoring_criteria": teil_data.get("scoring_criteria", {})},
        "points": teil_data.get("max_score", 30),
        "audio_file": None,
    }]


def parse_zuordnung_personen(teil_data: dict) -> list[dict]:
    persons = teil_data.get("persons", {})
    return [{
        "question_number": q["number"],
        "question_type": "zuordnung_personen",
        "content": {
            "statement": q["statement"],
            "persons": {
                key: {
                    "name": p.get("name", key.upper()),
                    "text": p.get("text", "")
                }
                for key, p in persons.items()
            }
        },
        "correct_answer": {"answer": q["answer"]},
        "points": 1,
        "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_lueckentext_saetze(teil_data: dict) -> list[dict]:
    candidates = teil_data.get("candidates", {})
    article_text = teil_data.get("article_text", "")
    article_title = teil_data.get("article_title", "")
    return [{
        "question_number": q["number"],
        "question_type": "lueckentext_saetze",
        "content": {
            "gap_number": q["number"],
            "article_text": article_text,
            "article_title": article_title,
            "candidates": candidates,
        },
        "correct_answer": {"answer": q["answer"]},
        "points": 1,
        "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_zuordnung_meinungen(teil_data: dict) -> list[dict]:
    opinions = teil_data.get("opinions", {})
    return [{
        "question_number": q["number"],
        "question_type": "zuordnung_meinungen",
        "content": {
            "title": q["title"],
            "opinions": {
                key: {
                    "author": op.get("author", ""),
                    "text": op.get("text", "")
                }
                for key, op in opinions.items()
            }
        },
        "correct_answer": {"answer": q["answer"]},
        "points": 1,
        "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_zuordnung_paragraphen(teil_data: dict) -> list[dict]:
    headings = teil_data.get("headings", {})
    paragraphs = teil_data.get("paragraphs", {})
    return [{
        "question_number": q["number"],
        "question_type": "zuordnung_paragraphen",
        "content": {
            "paragraph_number": q.get("paragraph", ""),
            "paragraph_text": paragraphs.get(f"p{q['paragraph']}", {}).get("text", ""),
            "headings": headings,
        },
        "correct_answer": {"answer": q["answer"]},
        "points": 1,
        "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_gap_fill_letters(teil_data: dict) -> list[dict]:
    """Lesen ÖSD Teil 3 : texte continu, lacunes de quelques lettres.
    full_text_reconstructed (la solution) n'est volontairement pas importé."""
    return [{
        "question_number": q["number"],
        "question_type": "gap_fill_letters",
        "content": {"visible_text": q["visible_text"]},
        "correct_answer": {"answer": q["answer"]},
        "points": 1,
        "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_gap_fill_words(teil_data: dict) -> list[dict]:
    """Lesen ÖSD Teil 4 : texte à trous, réponse libre (pas de choix)."""
    text_with_gaps = teil_data.get("text_with_gaps", "")
    return [{
        "question_number": q["number"],
        "question_type": "gap_fill_words",
        "content": {"text_with_gaps": text_with_gaps, "gap_number": q["number"]},
        "correct_answer": {"answer": q["answer"]},
        "points": 1,
        "audio_file": None,
    } for q in teil_data.get("questions", [])]


def parse_tableau_mixed(teil_data: dict) -> list[dict]:
    """Hören ÖSD Teil 2 : tableau comparatif, une question par ligne (zeile)."""
    spalten = teil_data.get("spalten", [])
    audio_file = (teil_data.get("audio_file") or "").replace("\\", "/")
    questions = []
    for row in teil_data.get("tableau", []):
        questions.append({
            "question_number": row["zeile_number"],
            "question_type": "tableau_mixed",
            "content": {
                "zeile_name": row["zeile_name"],
                "type": row["type"],
                "spalten": spalten,
                "options": row.get("options", []),
            },
            "correct_answer": {"answers": row["answers"]},
            "points": 1,
            "audio_file": audio_file or None,
        })
    return questions


def parse_bildbeschreibung(teil_data: dict) -> list[dict]:
    """Sprechen : description/interprétation d'image, choix parmi 3 par candidat."""
    content = {
        "kandidat_a": teil_data.get("kandidat_a", {}),
        "kandidat_b": teil_data.get("kandidat_b", {}),
        "sprachliche_mittel": teil_data.get("sprachliche_mittel", []),
        "instructions": teil_data.get("instructions", ""),
        "hinweis": teil_data.get("hinweis", ""),
    }
    return [{
        "question_number": 1,
        "question_type": "bildbeschreibung",
        "content": content,
        "correct_answer": {"scoring_criteria": teil_data.get("scoring_criteria", {})},
        "points": teil_data.get("max_score", 10),
        "audio_file": None,
    }]


def parse_oral_meinungsaustausch(teil_data: dict) -> list[dict]:
    """Sprechen : échange d'opinions, deux positions contradictoires à défendre."""
    content = {
        "thema": teil_data.get("thema", ""),
        "person1": teil_data.get("person1", {}),
        "person2": teil_data.get("person2", {}),
        "sprachliche_mittel": teil_data.get("sprachliche_mittel", []),
        "instructions": teil_data.get("instructions", ""),
    }
    return [{
        "question_number": 1,
        "question_type": "oral_meinungsaustausch",
        "content": content,
        "correct_answer": {"scoring_criteria": teil_data.get("scoring_criteria", {})},
        "points": teil_data.get("max_score", 10),
        "audio_file": None,
    }]


def parse_oral_semidirect(teil_data: dict) -> list[dict]:
    """TestDaF digital (ESQUISSE) : tâche orale semi-directe, réponse à un interlocuteur fictif."""
    content = {
        "scenario": teil_data.get("scenario", ""),
        "prompts": teil_data.get("prompts") or teil_data.get("leitpunkte", []),
        "partner_line": teil_data.get("partner_line", ""),
    }
    # Tâches intégrées : texte à lire / extrait de cours à écouter
    if teil_data.get("text"):
        content["text"] = teil_data["text"]
    if teil_data.get("transcription"):
        content["transcription"] = teil_data["transcription"]
    return [{
        "question_number": 1,
        "question_type": "oral_semidirect",
        "content": content,
        "correct_answer": {"scoring_criteria": teil_data.get("scoring_criteria", {})},
        "points": teil_data.get("max_score", 5),
        "audio_file": None,
    }]


# ── TestDaF digital ─────────────────────────────────────────────
# Champs communs au Teil (segments, options, tabelle, grafik, summary_sentences,
# transcript_shown...) : gardés dans Teil.config par import_service.
# Réponses dans n'importe quel ordre (Lesen 6/7, Hören 3/7) : chaque question
# porte slot_group + accepted_answers dans correct_answer ; la correction doit
# accepter toute réponse du groupe, chacune une seule fois.

def _q(q: dict, question_type: str, content: dict, correct: dict, points=1) -> dict:
    return {
        "question_number": q["number"],
        "question_type": question_type,
        "content": content,
        "correct_answer": correct,
        "points": points,
        "audio_file": None,
    }


def _slot_answer(q: dict) -> dict:
    correct = {"answer": q["answer"]}
    if q.get("slot_group"):
        correct["slot_group"] = q["slot_group"]
        correct["accepted_answers"] = q.get("accepted_answers", [])
    return correct


def _slot_content(q: dict, index: int) -> dict:
    """Le nom du groupe n'est pas une solution : il sert à placer la case (colonne, rang)."""
    content = {"slot_index": index}
    if q.get("slot_group"):
        content["slot_group"] = q["slot_group"]
    return content


def parse_textabschnitte_ordnen(teil_data: dict) -> list[dict]:
    """Lesen 2 : remettre les textes a-e dans l'ordre, une question par position."""
    segments = teil_data.get("segments", {})
    return [
        _q(q, "textabschnitte_ordnen", {"position": q["position"], "segments": segments}, {"answer": q["answer"]})
        for q in teil_data.get("questions", [])
    ]


def parse_zuordnung(teil_data: dict) -> list[dict]:
    """Lesen 4/5/6, Hören 4 : un énoncé (item) à associer à une option (lettre)."""
    options = teil_data.get("options", {})
    reusable = bool(teil_data.get("options_reusable", False))
    out = []
    for i, q in enumerate(teil_data.get("questions", []), start=1):
        content = {"options": options, "options_reusable": reusable, **_slot_content(q, i)}
        if q.get("item"):
            content["item"] = q["item"]
        out.append(_q(q, "zuordnung", content, _slot_answer(q)))
    return out


def parse_fehler_in_zusammenfassung(teil_data: dict) -> list[dict]:
    """Lesen 7, Hören 3 : cliquer les phrases fausses d'un résumé (une question par phrase à trouver)."""
    return [
        _q(q, "fehler_in_zusammenfassung", _slot_content(q, i), _slot_answer(q))
        for i, q in enumerate(teil_data.get("questions", []), start=1)
    ]


def parse_kurzantwort(teil_data: dict) -> list[dict]:
    """Hören 1/2/5 : réponse courte écrite. Correction auto par mots-clés, puis validation enseignant."""
    out = []
    for q in teil_data.get("questions", []):
        content = {"prompt": q.get("prompt", "")}
        for key in ("person", "max_words"):
            if q.get(key) is not None:
                content[key] = q[key]
        accepted = q.get("accepted_answers", [])
        correct = {
            "answer": accepted[0] if accepted else "",
            "accepted_answers": accepted,
            "keywords": q.get("keywords", []),
            "correction": q.get("correction", "auto_puis_enseignant"),
        }
        # ECL : nombre d'éléments exigés ("(2)" dans la question), réponses refusées par le corrigé officiel
        for key in ("required_parts", "rejected_answers", "hinweis_korrektur"):
            if q.get(key) is not None:
                correct[key] = q[key]
        out.append(_q(q, "kurzantwort", content, correct))
    return out


def parse_woerter_im_transkript(teil_data: dict) -> list[dict]:
    """Hören 7 : cliquer les 4 mots du texte affiché qui diffèrent de l'audio.
    spoken_word reste côté solution : il révèle la réponse."""
    out = []
    for i, q in enumerate(teil_data.get("questions", []), start=1):
        correct = _slot_answer(q)
        correct["spoken_word"] = q.get("spoken_word", "")
        out.append(_q(q, "woerter_im_transkript", _slot_content(q, i), correct))
    return out


ORAL_TESTDAF_KEYS = (
    "situation", "instructions", "audio_prompt", "audio_prompt_speaker",
    "prep_seconds", "speak_seconds", "listen_seconds",
    "stimulus_text", "stimulus_hidden_after_seconds",
    "grafik", "grafik_seconds", "gliederung", "gliederung_title", "notizen_hinweis",
)


def parse_oral_testdaf(teil_data: dict) -> list[dict]:
    """Sprechen TestDaF digital : une tâche, préparation puis enregistrement, seul face à l'écran."""
    content = {k: teil_data[k] for k in ORAL_TESTDAF_KEYS if teil_data.get(k) is not None}
    audio_file = (teil_data.get("audio_file") or "").replace("\\", "/")
    return [{
        "question_number": 1,
        "question_type": "oral_testdaf",
        "content": content,
        "correct_answer": {
            "musterlösung": teil_data.get("musterlösung") or "",
            "loesungshinweise": teil_data.get("loesungshinweise") or "",
            "scoring_criteria": teil_data.get("scoring_criteria", {}),
        },
        "points": teil_data.get("max_score", 3),
        "audio_file": audio_file or None,
    }]


# ── ECL ─────────────────────────────────────────────────────────

ORAL_ECL_KEYS = (
    "instructions", "situation", "thema", "leitfragen", "moegliche_fragen",
    "duration_minutes", "bewertet",
)


def parse_oral_ecl(teil_data: dict) -> list[dict]:
    """Sprechen ECL (à deux) : Teil 1 Vorstellung (non noté), Teil 2 gelenktes Gespräch,
    Teil 3 Bildmontage. Les images restent dans Teil.config["bilder"] (import d'images)."""
    content = {k: teil_data[k] for k in ORAL_ECL_KEYS if teil_data.get(k) is not None}
    return [{
        "question_number": 1,
        "question_type": "oral_ecl",
        "content": content,
        "correct_answer": {
            "musterlösung": teil_data.get("musterlösung") or "",
            "scoring_criteria": teil_data.get("scoring_criteria", {}),
        },
        "points": teil_data.get("max_score", 0),
        "audio_file": None,
    }]

# ── Explications (page de résultat, tous examens) ───────────────
# Champ facultatif "explanation" sur chaque question du JSON.
# Rangé dans correct_answer : renvoyé seulement avec le résultat, jamais pendant l'examen.

def _explanation_map(teil_data: dict) -> dict:
    """{numéro de question: explication}, quelle que soit la structure du Teil."""
    found: dict = {}

    def take(items, number_key: str = "number") -> None:
        for q in items or []:
            if isinstance(q, dict) and q.get("explanation") and q.get(number_key) is not None:
                found[q[number_key]] = q["explanation"]

    take(teil_data.get("questions"))
    for block in (teil_data.get("audios") or []) + (teil_data.get("texts") or []):
        if isinstance(block, dict):
            take(block.get("questions"))
    take(teil_data.get("texte"), "text_number")      # ÖSD B2 Lesen : zuordnung_titre
    take(teil_data.get("tableau"), "zeile_number")   # ÖSD Hören : tableau_mixed
    return found


def attach_explanations(teil_data: dict, questions: list[dict]) -> list[dict]:
    explanations = _explanation_map(teil_data)
    for q in questions:
        text = explanations.get(q["question_number"])
        if isinstance(text, str) and text.strip():
            q["correct_answer"] = {**q["correct_answer"], "explanation": text.strip()}
    return questions

PARSERS = {
    "richtig_falsch":           parse_richtig_falsch,
    "ja_nein":                  parse_ja_nein,
    "qcm_abc":                  parse_qcm_abc,
    "matching":                 parse_matching,
    "mixed_richtig_falsch_qcm": parse_mixed_richtig_falsch_qcm,
    "zuordnung_speaker":        parse_zuordnung_speaker,
    "free_text":                parse_free_text,
    "oral_interaction":         lambda d: parse_oral(d, "oral_interaction"),
    "oral_monologue":           parse_oral_monologue,
    "oral_feedback":            lambda d: parse_oral(d, "oral_feedback"),
    "zuordnung_titre":          parse_zuordnung_titre,
    "selektives_matching":      parse_selektives_matching,
    "qcm_gap_fill":             parse_qcm_gap_fill,
    "word_bank_gap_fill":       parse_word_bank_gap_fill,
    "oral_kennenlernen":        parse_oral_kennenlernen,
    "oral_thema":               parse_oral_thema,
    "zuordnung_personen":       parse_zuordnung_personen,
    "lueckentext_saetze":       parse_lueckentext_saetze,
    "zuordnung_meinungen":      parse_zuordnung_meinungen,
    "zuordnung_paragraphen":    parse_zuordnung_paragraphen,
    "oral_discussion":          parse_oral_discussion,
    "gap_fill_letters":         parse_gap_fill_letters,
    "gap_fill_words":           parse_gap_fill_words,
    "tableau_mixed":            parse_tableau_mixed,
    "bildbeschreibung":         parse_bildbeschreibung,
    "oral_meinungsaustausch":   parse_oral_meinungsaustausch,
    "oral_semidirect":          parse_oral_semidirect,
    # TestDaF digital
    "textabschnitte_ordnen":     parse_textabschnitte_ordnen,
    "zuordnung":                 parse_zuordnung,
    "fehler_in_zusammenfassung": parse_fehler_in_zusammenfassung,
    "kurzantwort":               parse_kurzantwort,
    "woerter_im_transkript":     parse_woerter_im_transkript,
    "oral_testdaf":              parse_oral_testdaf,
    # ECL
    "oral_ecl":                  parse_oral_ecl,
}