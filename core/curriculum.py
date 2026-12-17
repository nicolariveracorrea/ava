"""Currículo multiidioma: inglés fijo + generación cacheada para el resto.

El inglés usa el contenido curado de lessons.py / placement.py / tutor.py.
Para cualquier otro idioma, Ava pide al modelo un temario, lecciones, test de
nivel y retos de speaking 100% en el idioma meta, los valida y los guarda en
SQLite (tabla language_content) para no regenerarlos en cada petición.
"""

from __future__ import annotations

import datetime as _dt
import json
import random
import re
import threading
from typing import Any, Callable

from . import languages, lessons, placement, tutor

SKELETON_KEY = "v1"
PLACEMENT_KEY = "v1"
CHALLENGES_KEY = "v1"
EXERCISE_TYPES = ("choice", "fill", "order", "listen")


class CurriculumError(RuntimeError):
    pass


_LOCKS_GUARD = threading.Lock()
_LOCKS: dict[str, threading.Lock] = {}


def _lang_lock(lang_id: str) -> threading.Lock:
    with _LOCKS_GUARD:
        lock = _LOCKS.get(lang_id)
        if lock is None:
            lock = threading.Lock()
            _LOCKS[lang_id] = lock
        return lock


def _resolve(language: Any) -> dict[str, Any]:
    return languages.resolve(language) or languages.default_language()


def _is_english(lang: dict[str, Any]) -> bool:
    return languages.is_english(lang)


def _label(lang: dict[str, Any]) -> str:
    name = str(lang.get("name") or lang.get("id"))
    native = str(lang.get("native") or name)
    return native if native.casefold() == name.casefold() else f"{native} ({name})"


def _text(value: Any, limit: int = 1200) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return " ".join(value.split()).strip()[:limit]


def _extract_json(text: str) -> Any:
    raw = str(text or "").strip()
    if not raw:
        return None
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.I)
    raw = re.sub(r"\s*```$", "", raw)
    try:
        return json.loads(raw)
    except Exception:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        start = raw.find(opener)
        end = raw.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(raw[start : end + 1])
            except Exception:
                continue
    return None


def _call_json(client, system: str, user: str, validator: Callable[[Any], Any], what: str) -> Any:
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            response = client.chat(messages, [])
            content = response.get("content", "") if isinstance(response, dict) else str(response or "")
            data = _extract_json(content)
            if data is None:
                raise CurriculumError("la respuesta no es JSON válido")
            return validator(data)
        except Exception as exc:
            last_error = exc
            if attempt == 0:
                messages = [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                    {
                        "role": "assistant",
                        "content": content if "content" in locals() and isinstance(content, str) else "",
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Your previous answer was invalid ({exc}). "
                            "Fix it and return ONLY the valid JSON object, with no markdown or commentary."
                        ),
                    },
                ]
    raise CurriculumError(f"No pude generar {what}: {last_error}")


def _cached_or_generate(client, memory, lang: dict[str, Any], kind: str, key: str,
                        system: str, user: str, validator: Callable[[Any], Any], what: str) -> Any:
    lang_id = lang["id"]
    cached = memory.get_language_content(lang_id, kind, key)
    if cached is not None:
        return cached
    with _lang_lock(lang_id):
        cached = memory.get_language_content(lang_id, kind, key)
        if cached is not None:
            return cached
        value = _call_json(client, system, user, validator, what)
        memory.set_language_content(lang_id, kind, key, value)
        return value


# --------------------------------------------------------------------------- #
# Temario (6 unidades × 3 lecciones + frases del día)
# --------------------------------------------------------------------------- #

def _normalize_skeleton(data: Any, lang: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise CurriculumError("el temario debe ser un objeto JSON")
    raw_units = data.get("units")
    if not isinstance(raw_units, list) or len(raw_units) != 6:
        raise CurriculumError("el temario debe tener exactamente 6 unidades")
    raw_phrases = data.get("daily_phrases")
    if not isinstance(raw_phrases, list) or len(raw_phrases) < 6:
        raise CurriculumError("el temario debe incluir al menos 6 frases del día")

    units: list[dict[str, Any]] = []
    order: list[str] = []
    for index, raw_unit in enumerate(raw_units, start=1):
        if not isinstance(raw_unit, dict):
            raise CurriculumError(f"la unidad {index} no es un objeto")
        title = _text(raw_unit.get("title"), 120)
        subtitle = _text(raw_unit.get("subtitle"), 240)
        raw_lessons = raw_unit.get("lessons")
        if not title or not subtitle:
            raise CurriculumError(f"la unidad {index} necesita title y subtitle")
        if not isinstance(raw_lessons, list) or len(raw_lessons) != 3:
            raise CurriculumError(f"la unidad {index} debe tener exactamente 3 lecciones")
        base = lessons.UNITS[index - 1]
        unit_id = f"u{index}"
        unit_lessons: list[dict[str, Any]] = []
        for lesson_index, raw_lesson in enumerate(raw_lessons, start=1):
            if not isinstance(raw_lesson, dict):
                raise CurriculumError(f"la lección {index}.{lesson_index} no es un objeto")
            lesson_title = _text(raw_lesson.get("title"), 120)
            lesson_subtitle = _text(raw_lesson.get("subtitle"), 240)
            if not lesson_title or not lesson_subtitle:
                raise CurriculumError(
                    f"la lección {index}.{lesson_index} necesita title y subtitle"
                )
            lesson_id = f"{lang['id']}:{unit_id}l{lesson_index}"
            order.append(lesson_id)
            unit_lessons.append(
                {
                    "id": lesson_id,
                    "title": lesson_title,
                    "subtitle": lesson_subtitle,
                    "xp": 18,
                    "exercise_count": 4,
                }
            )
        units.append(
            {
                "id": unit_id,
                "number": base.get("number", index),
                "title": title,
                "subtitle": subtitle,
                "color": base.get("color", "#c6ff00"),
                "light": base.get("light", "#1a2400"),
                "icon": base.get("icon", "✨"),
                "lessons": unit_lessons,
            }
        )

    phrases: list[dict[str, str]] = []
    for raw in raw_phrases:
        if not isinstance(raw, dict):
            continue
        phrase = _text(raw.get("phrase"), 240)
        meaning = _text(raw.get("meaning"), 300)
        example = _text(raw.get("example"), 400)
        register = _text(raw.get("register"), 60)
        if phrase and meaning and example:
            phrases.append(
                {
                    "phrase": phrase,
                    "meaning": meaning,
                    "example": example,
                    "register": register,
                }
            )
    if len(phrases) < 4:
        raise CurriculumError("el temario necesita al menos 4 frases del día válidas")

    return {
        "language_id": lang["id"],
        "units": units,
        "lesson_order": order,
        "daily_phrases": phrases,
    }


def _skeleton_prompts(lang: dict[str, Any]) -> tuple[str, str]:
    label = _label(lang)
    native = lang["native"]
    system = f"""You are a CEFR curriculum designer for Ava, a language-learning app. You are building a B2-to-C1 course in {label}.

LANGUAGE RULE (CRITICAL): Every human-readable value in the JSON must be written entirely in {native}, using its natural native script and spelling. Do not write titles, subtitles, phrases, meanings, examples or registers in English or Spanish. JSON keys stay exactly as specified in English.

Return ONLY a valid JSON object, no markdown and no commentary."""
    user = f"""Create a 6-chapter, 18-session course skeleton for learners of {label} (B2 to C1).

The 6 chapters should progress naturally, for example: everyday fluency, storytelling, work and career, travel and social life, opinions and debate, C1 precision and nuance.
Each chapter must have exactly 3 lessons (18 lessons total). Each lesson is one focused speaking/language session.

ALSO write at least 8 "daily phrases" in {native}: useful natural expressions with their meaning, an example sentence and a register note (e.g. neutral, informal, formal), all in {native}.

Return ONLY this JSON shape:
{{
  "units": [
    {{
      "title": "chapter title in {native}",
      "subtitle": "short chapter description in {native}",
      "lessons": [
        {{"title": "lesson title in {native}", "subtitle": "short lesson description in {native}"}},
        {{"title": "...", "subtitle": "..."}},
        {{"title": "...", "subtitle": "..."}}
      ]
    }}
  ],
  "daily_phrases": [
    {{"phrase": "natural phrase in {native}", "meaning": "meaning in {native}", "example": "example sentence in {native}", "register": "register note in {native}"}}
  ]
}}
Use exactly 6 objects in "units" and exactly 3 objects in each "lessons" array."""
    return system, user


def get_skeleton(client, memory, language: Any) -> dict[str, Any]:
    lang = _resolve(language)
    if _is_english(lang):
        units = []
        for unit in lessons.UNITS:
            units.append(
                {
                    "id": unit["id"],
                    "number": unit["number"],
                    "title": unit["title"],
                    "subtitle": unit["subtitle"],
                    "color": unit["color"],
                    "light": unit["light"],
                    "icon": unit["icon"],
                    "lessons": [
                        {
                            "id": item["id"],
                            "title": item["title"],
                            "subtitle": item["subtitle"],
                            "xp": item.get("xp", 18),
                            "exercise_count": len(item.get("exercises", [])),
                        }
                        for item in unit["lessons"]
                    ],
                }
            )
        return {
            "language_id": "eng",
            "units": units,
            "lesson_order": list(lessons.LESSON_ORDER),
            "daily_phrases": list(lessons.DAILY_PHRASES),
        }
    system, user = _skeleton_prompts(lang)
    return _cached_or_generate(
        client,
        memory,
        lang,
        "skeleton",
        SKELETON_KEY,
        system,
        user,
        lambda data: _normalize_skeleton(data, lang),
        f"el temario en {lang['native']}",
    )


def daily_phrase(skeleton: dict[str, Any]) -> dict[str, Any]:
    phrases = skeleton.get("daily_phrases") or []
    if not phrases:
        return {"phrase": "", "meaning": "", "example": "", "register": ""}
    return phrases[_dt.date.today().toordinal() % len(phrases)]


def find_lesson_shell(skeleton: dict[str, Any], lesson_id: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    for unit in skeleton.get("units", []):
        for lesson in unit.get("lessons", []):
            if lesson.get("id") == lesson_id:
                return unit, lesson
    return None


def lesson_shell(client, memory, language: Any, lesson_id: str) -> dict[str, Any] | None:
    lang = _resolve(language)
    if _is_english(lang):
        lesson = lessons.lesson_by_id(lesson_id)
        return {**lesson, "exercise_count": len(lesson.get("exercises", []))} if lesson else None
    skeleton = get_skeleton(client, memory, lang)
    found = find_lesson_shell(skeleton, lesson_id)
    if not found:
        return None
    _, shell = found
    return dict(shell)


def lesson_expected_total(lesson: dict[str, Any]) -> int:
    if lesson.get("exercises"):
        return len(lesson["exercises"])
    return int(lesson.get("exercise_count") or 4)


# --------------------------------------------------------------------------- #
# Lecciones (4 ejercicios: choice, fill, order, listen)
# --------------------------------------------------------------------------- #

def _parse_answer(raw: Any, options: list[str]) -> int:
    if isinstance(raw, bool):
        raise CurriculumError("answer debe ser un índice numérico")
    if isinstance(raw, int):
        index = raw
    elif isinstance(raw, float) and raw.is_integer():
        index = int(raw)
    elif isinstance(raw, str):
        stripped = raw.strip()
        if stripped.isdigit():
            index = int(stripped)
        else:
            folded = stripped.casefold()
            matches = [i for i, option in enumerate(options) if option.casefold() == folded]
            if not matches:
                raise CurriculumError("answer no coincide con ninguna opción")
            index = matches[0]
    else:
        raise CurriculumError("answer debe ser un índice numérico")
    if index < 0 or index >= len(options):
        raise CurriculumError(f"answer {index} fuera de rango (0..{len(options) - 1})")
    return index


def _options(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        raise CurriculumError("options debe ser una lista")
    options = [_text(item, 300) for item in raw]
    options = [item for item in options if item]
    if len(options) < 2 or len(options) > 6:
        raise CurriculumError("options necesita entre 2 y 6 opciones no vacías")
    seen: set[str] = set()
    unique: list[str] = []
    for option in options:
        key = option.casefold()
        if key not in seen:
            seen.add(key)
            unique.append(option)
    if len(unique) < 2:
        raise CurriculumError("options necesita al menos 2 opciones distintas")
    return unique


def _normalize_exercises(data: Any, lang: dict[str, Any], lesson_id: str) -> list[dict[str, Any]]:
    if not isinstance(data, dict) or not isinstance(data.get("exercises"), list):
        raise CurriculumError("la lección debe ser un objeto con 'exercises'")
    raw_exercises = data["exercises"]
    if len(raw_exercises) != 4:
        raise CurriculumError("la lección debe tener exactamente 4 ejercicios")
    by_type: dict[str, dict[str, Any]] = {}
    for raw in raw_exercises:
        if not isinstance(raw, dict):
            raise CurriculumError("cada ejercicio debe ser un objeto")
        kind = str(raw.get("type") or "").strip().lower()
        if kind not in EXERCISE_TYPES:
            raise CurriculumError(f"tipo de ejercicio inválido: {kind or '(vacío)'}")
        if kind in by_type:
            raise CurriculumError(f"tipo de ejercicio repetido: {kind}")
        by_type[kind] = raw

    exercises: list[dict[str, Any]] = []
    for kind in EXERCISE_TYPES:
        raw = by_type.get(kind)
        if raw is None:
            raise CurriculumError(f"falta el ejercicio de tipo {kind}")
        prompt = _text(raw.get("prompt"), 400)
        explanation = _text(raw.get("explanation"), 800)
        if not prompt or not explanation:
            raise CurriculumError(f"el ejercicio {kind} necesita prompt y explanation")

        if kind == "choice":
            options = _options(raw.get("options"))
            answer = _parse_answer(raw.get("answer"), options)
            exercises.append(
                {
                    "type": "choice",
                    "prompt": prompt,
                    "options": options,
                    "answer": answer,
                    "explanation": explanation,
                }
            )
        elif kind == "fill":
            sentence = _text(raw.get("sentence"), 500)
            if "___" not in sentence:
                raise CurriculumError("el ejercicio fill necesita '___' en sentence")
            options = _options(raw.get("options"))
            answer = _parse_answer(raw.get("answer"), options)
            exercises.append(
                {
                    "type": "fill",
                    "prompt": prompt,
                    "sentence": sentence,
                    "options": options,
                    "answer": answer,
                    "explanation": explanation,
                }
            )
        elif kind == "order":
            answer = _text(raw.get("answer"), 600)
            tokens = answer.split()
            if len(tokens) < 2:
                raise CurriculumError("el ejercicio order necesita una respuesta de al menos 2 palabras")
            words_raw = raw.get("words")
            words = [_text(item, 120) for item in words_raw] if isinstance(words_raw, list) else []
            words = [item for item in words if item]
            if sorted(item.casefold() for item in words) != sorted(
                token.casefold() for token in tokens
            ):
                words = list(tokens)
                rng = random.Random(f"{lang['id']}|{lesson_id}|order")
                rng.shuffle(words)
                if words == tokens and len(words) > 1:
                    words = words[1:] + words[:1]
            exercises.append(
                {
                    "type": "order",
                    "prompt": prompt,
                    "words": words,
                    "answer": answer,
                    "explanation": explanation,
                }
            )
        else:  # listen
            phrase = _text(raw.get("phrase"), 500)
            if not phrase:
                raise CurriculumError("el ejercicio listen necesita phrase")
            options = _options(raw.get("options"))
            answer = _parse_answer(raw.get("answer"), options)
            exercises.append(
                {
                    "type": "listen",
                    "prompt": prompt,
                    "phrase": phrase,
                    "options": options,
                    "answer": answer,
                    "explanation": explanation,
                }
            )
    return exercises


def _lesson_prompts(lang: dict[str, Any], unit: dict[str, Any], shell: dict[str, Any]) -> tuple[str, str]:
    label = _label(lang)
    native = lang["native"]
    system = f"""You are a CEFR {label} item writer for Ava, a language-learning app. You write B2–C1 exercises entirely in {label}.

LANGUAGE RULE (CRITICAL): Every prompt, sentence, option, phrase, explanation and answer text must be written entirely in {native}, using its natural native script. Do not include English or Spanish text inside those values. JSON keys and the "type" values stay in English exactly as specified.

Return ONLY a valid JSON object, no markdown and no commentary."""
    user = f"""Write the 4 exercises for this lesson of {label}:
CHAPTER: {unit.get('title')} — {unit.get('subtitle')}
LESSON: {shell.get('title')} — {shell.get('subtitle')}

Create EXACTLY these 4 exercises, in this order:
1. "choice": a multiple-choice question about natural usage. 4 options, "answer" is the 0-based index of the correct option.
2. "fill": complete the sentence. "sentence" must contain exactly one blank written as three underscores "___". 4 options, "answer" is the 0-based index.
3. "order": build the most natural sentence. "words" is the list of exact word tokens in the correct "answer", shuffled; "answer" is the full sentence as a string.
4. "listen": the learner hears "phrase" and chooses what it means (or the best reply). 4 options, "answer" is the 0-based index.

All prompts, sentences, options, phrases, answers and explanations must be natural {native} in the native script.

Return ONLY this JSON shape:
{{
  "exercises": [
    {{"type": "choice", "prompt": "...", "options": ["...", "...", "...", "..."], "answer": 0, "explanation": "..."}},
    {{"type": "fill", "prompt": "...", "sentence": "... ___ ...", "options": ["...", "...", "...", "..."], "answer": 0, "explanation": "..."}},
    {{"type": "order", "prompt": "...", "words": ["...", "..."], "answer": "...", "explanation": "..."}},
    {{"type": "listen", "prompt": "...", "phrase": "...", "options": ["...", "...", "...", "..."], "answer": 0, "explanation": "..."}}
  ]
}}"""
    return system, user


def get_lesson(client, memory, language: Any, lesson_id: str) -> dict[str, Any] | None:
    lang = _resolve(language)
    lesson_id = str(lesson_id or "").strip()
    if _is_english(lang):
        lesson = lessons.lesson_by_id(lesson_id)
        return dict(lesson) if lesson else None
    if not lesson_id.startswith(f"{lang['id']}:"):
        return None
    skeleton = get_skeleton(client, memory, lang)
    found = find_lesson_shell(skeleton, lesson_id)
    if not found:
        return None
    unit, shell = found
    system, user = _lesson_prompts(lang, unit, shell)

    def validator(data: Any) -> list[dict[str, Any]]:
        return _normalize_exercises(data, lang, lesson_id)

    exercises = _cached_or_generate(
        client,
        memory,
        lang,
        "lesson",
        lesson_id,
        system,
        user,
        validator,
        f"la lección «{shell.get('title')}» en {lang['native']}",
    )
    return {
        **shell,
        "language_id": lang["id"],
        "unit_id": unit.get("id"),
        "exercises": exercises,
        "exercise_count": len(exercises),
    }


# --------------------------------------------------------------------------- #
# Test de nivel
# --------------------------------------------------------------------------- #

def _normalize_placement(data: Any, lang: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise CurriculumError("el test de nivel debe ser un objeto JSON")
    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list) or len(raw_questions) != 10:
        raise CurriculumError("el test de nivel debe tener exactamente 10 preguntas")
    results = data.get("results")
    if not isinstance(results, dict):
        raise CurriculumError("el test de nivel necesita 'results' con c1, b2_high y b2_low")
    normalized_results: dict[str, dict[str, str]] = {}
    for key in ("c1", "b2_high", "b2_low"):
        raw_result = results.get(key)
        if not isinstance(raw_result, dict):
            raise CurriculumError(f"falta results.{key}")
        label = _text(raw_result.get("label"), 160)
        message = _text(raw_result.get("message"), 700)
        if not label or not message:
            raise CurriculumError(f"results.{key} necesita label y message")
        normalized_results[key] = {"label": label, "message": message}

    questions: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_questions, start=1):
        if not isinstance(raw, dict):
            raise CurriculumError(f"la pregunta {index} no es un objeto")
        question = _text(raw.get("question"), 800)
        focus = _text(raw.get("focus"), 120)
        if not question or not focus:
            raise CurriculumError(f"la pregunta {index} necesita focus y question")
        options = _options(raw.get("options"))
        answer = _parse_answer(raw.get("answer"), options)
        rng = random.Random(f"{lang['id']}|placement|{index}")
        order = list(range(len(options)))
        rng.shuffle(order)
        shuffled = [options[i] for i in order]
        new_answer = order.index(answer)
        questions.append(
            {
                "id": f"q{index}",
                "focus": focus,
                "question": question,
                "options": shuffled,
                "answer": new_answer,
            }
        )
    return {"language_id": lang["id"], "questions": questions, "results": normalized_results}


def _placement_prompts(lang: dict[str, Any]) -> tuple[str, str]:
    label = _label(lang)
    native = lang["native"]
    system = f"""You are a CEFR assessment designer for Ava, a language-learning app. You write a placement test entirely in {label}.

LANGUAGE RULE (CRITICAL): Every question, focus label, option, result label and result message must be written entirely in {native}, in its natural native script. Do not write any value in English or Spanish. JSON keys and keys c1/b2_high/b2_low stay exactly as specified.

Return ONLY a valid JSON object, no markdown and no commentary."""
    user = f"""Create a 10-question placement test for learners of {label} (target range B2–C1), mixing grammar, vocabulary in context, natural collocations and reading/listening-style comprehension.

Rules:
- Exactly 10 questions, increasing in difficulty.
- Each question has 4 options in {native} and "answer" is the 0-based index of the correct option.
- "focus" is a short skill label in {native}.
- "results" contains three feedback templates in {native}: "c1" (score 8-10), "b2_high" (score 5-7), "b2_low" (score 0-4). Each has a short "label" and a 2-3 sentence "message".

Return ONLY this JSON shape:
{{
  "questions": [
    {{"focus": "skill in {native}", "question": "question in {native}", "options": ["...", "...", "...", "..."], "answer": 0}}
  ],
  "results": {{
    "c1": {{"label": "level label in {native}", "message": "feedback in {native}"}},
    "b2_high": {{"label": "level label in {native}", "message": "feedback in {native}"}},
    "b2_low": {{"label": "level label in {native}", "message": "feedback in {native}"}}
  }}
}}"""
    return system, user


def get_placement_entry(client, memory, language: Any) -> dict[str, Any]:
    lang = _resolve(language)
    if _is_english(lang):
        return {
            "language_id": "eng",
            "questions": placement.public_questions(),
            "results": None,
        }
    system, user = _placement_prompts(lang)
    return _cached_or_generate(
        client,
        memory,
        lang,
        "placement",
        PLACEMENT_KEY,
        system,
        user,
        lambda data: _normalize_placement(data, lang),
        f"el test de nivel en {lang['native']}",
    )


def public_placement(client, memory, language: Any) -> list[dict[str, Any]]:
    entry = get_placement_entry(client, memory, language)
    if _is_english(_resolve(language)):
        return entry["questions"]
    return [
        {
            "id": item["id"],
            "focus": item["focus"],
            "question": item["question"],
            "options": item["options"],
        }
        for item in entry["questions"]
    ]


def evaluate_placement(client, memory, language: Any, answers: list) -> dict[str, Any]:
    lang = _resolve(language)
    if _is_english(lang):
        score = placement.score_answers(answers)
        return placement.placement_result(score)
    entry = get_placement_entry(client, memory, lang)
    questions = entry["questions"]
    score = 0
    for index, question in enumerate(questions):
        try:
            selected = int(answers[index])
        except (IndexError, TypeError, ValueError):
            continue
        if selected == question["answer"]:
            score += 1
    results = entry["results"]
    if score >= 8:
        level, recommended, key = "C1", 3, "c1"
    elif score >= 5:
        level, recommended, key = "B2", 2, "b2_high"
    else:
        level, recommended, key = "B2", 1, "b2_low"
    template = results[key]
    return {
        "score": score,
        "total": len(questions),
        "level": level,
        "label": template["label"],
        "recommended_chapter": recommended,
        "message": template["message"],
    }


# --------------------------------------------------------------------------- #
# Retos de speaking
# --------------------------------------------------------------------------- #

def _normalize_challenges(data: Any, lang: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict) or not isinstance(data.get("challenges"), list):
        raise CurriculumError("los retos deben ser un objeto con 'challenges'")
    raw_items = data["challenges"]
    if len(raw_items) < 8 or len(raw_items) > 16:
        raise CurriculumError("necesito entre 8 y 16 retos de speaking")
    challenges: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_items, start=1):
        if not isinstance(raw, dict):
            raise CurriculumError(f"el reto {index} no es un objeto")
        level = str(raw.get("level") or "").strip().upper()
        if level not in ("B2", "C1"):
            raise CurriculumError(f"el reto {index} necesita level B2 o C1")
        category = _text(raw.get("category"), 80)
        title = _text(raw.get("title"), 160)
        prompt = _text(raw.get("prompt"), 700)
        task = _text(raw.get("task"), 500)
        target = _text(raw.get("target"), 240)
        tip = _text(raw.get("tip"), 300)
        if not category or not title or not prompt or not task:
            raise CurriculumError(f"el reto {index} necesita category, title, prompt y task")
        try:
            seconds = int(float(raw.get("seconds") or 60))
        except (TypeError, ValueError):
            seconds = 60
        seconds = max(45, min(seconds, 180))
        challenges.append(
            {
                "id": f"{lang['id']}:c{index}",
                "level": level,
                "category": category,
                "title": title,
                "prompt": prompt,
                "task": task,
                "target": target,
                "seconds": seconds,
                "tip": tip,
            }
        )
    levels = {item["level"] for item in challenges}
    if levels != {"B2", "C1"}:
        raise CurriculumError("los retos deben incluir niveles B2 y C1")
    categories = sorted({item["category"] for item in challenges})
    return {
        "language_id": lang["id"],
        "challenges": challenges,
        "categories": categories,
        "levels": ["B2", "C1"],
    }


def _challenges_prompts(lang: dict[str, Any]) -> tuple[str, str]:
    label = _label(lang)
    native = lang["native"]
    system = f"""You are a CEFR speaking examiner and task designer for Ava, a language-learning app. You design speaking challenges entirely in {label}.

LANGUAGE RULE (CRITICAL): Every category, title, prompt, task, target and tip must be written entirely in {native}, in its natural native script. Do not write any of those values in English or Spanish. The "level" values must be exactly "B2" or "C1". JSON keys stay in English.

Return ONLY a valid JSON object, no markdown and no commentary."""
    user = f"""Create 12 speaking challenges for B2–C1 learners of {label}: 6 at level B2 and 6 at level C1.

Mix categories such as fluency, storytelling, roleplay, debate and presentation (write the category names in {native}).
Each challenge should take 60–120 seconds and include a realistic prompt, a concrete task, a short target-skills note and a practical tip. All in {native}.

Return ONLY this JSON shape:
{{
  "challenges": [
    {{
      "level": "B2",
      "category": "category in {native}",
      "title": "short title in {native}",
      "prompt": "what Ava asks the learner in {native}",
      "task": "instructions for the learner in {native}",
      "target": "skills targeted in {native}",
      "seconds": 60,
      "tip": "practical tip in {native}"
    }}
  ]
}}
Use exactly 12 challenges: 6 with level "B2" and 6 with level "C1"."""
    return system, user


def get_challenges_payload(client, memory, language: Any) -> dict[str, Any]:
    lang = _resolve(language)
    if _is_english(lang):
        return {
            "language_id": "eng",
            "challenges": tutor.CHALLENGES,
            "categories": tutor.CATEGORIES,
            "levels": tutor.LEVELS,
        }
    system, user = _challenges_prompts(lang)
    return _cached_or_generate(
        client,
        memory,
        lang,
        "challenges",
        CHALLENGES_KEY,
        system,
        user,
        lambda data: _normalize_challenges(data, lang),
        f"los retos de speaking en {lang['native']}",
    )


def challenge_by_id(client, memory, language: Any, challenge_id: str) -> dict[str, Any] | None:
    lang = _resolve(language)
    challenge_id = str(challenge_id or "").strip()
    if _is_english(lang):
        return tutor.challenge_by_id(challenge_id)
    if not challenge_id.startswith(f"{lang['id']}:"):
        return None
    payload = get_challenges_payload(client, memory, lang)
    for challenge in payload.get("challenges", []):
        if challenge.get("id") == challenge_id:
            return challenge
    return None
