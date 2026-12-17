"""Retos de speaking y evaluación CEFR para Ava."""

from __future__ import annotations

import json
import re
from typing import Any

from . import languages

CHALLENGES: list[dict[str, Any]] = [
    {
        "id": "b2_week",
        "level": "B2",
        "category": "Fluency",
        "title": "Your week in 60 seconds",
        "prompt": "Tell me about your week so far. What went well, what was difficult, and what are you looking forward to?",
        "task": "Speak for 60 seconds without stopping. Use at least three time expressions (e.g. 'so far', 'by Wednesday', 'later this week').",
        "target": "Fluency, time expressions, natural connectors",
        "seconds": 60,
        "tip": "Don't translate from Spanish. If you get stuck, paraphrase.",
    },
    {
        "id": "b2_travel_story",
        "level": "B2",
        "category": "Narrative",
        "title": "A trip you'll never forget",
        "prompt": "Describe a trip or journey that you will never forget. Where did you go, what happened, and why did it matter?",
        "task": "Tell it as a story in the past. Use past simple, past continuous and at least one 'had + participle'.",
        "target": "Narrative tenses, descriptive adjectives",
        "seconds": 75,
        "tip": "Set the scene first: 'I had been planning this trip for months...'.",
    },
    {
        "id": "b2_job_interview",
        "level": "B2",
        "category": "Roleplay",
        "title": "The job interview",
        "prompt": "Roleplay: I'm the hiring manager. Introduce yourself and tell me why you're a strong candidate for your dream job.",
        "task": "Speak for 90 seconds. Mention experience, a strength, and one measurable result.",
        "target": "Professional register, present perfect, STAR structure",
        "seconds": 90,
        "tip": "Use 'I have + participle' for experience and 'I'm particularly good at...' for strengths.",
    },
    {
        "id": "b2_process",
        "level": "B2",
        "category": "Fluency",
        "title": "Explain a process",
        "prompt": "Explain how to do something you know well: make your favourite drink, fix a bike, prepare for a trip...",
        "task": "Use sequencing words: first, then, after that, once, finally. Speak for 60 seconds.",
        "target": "Sequencing, imperative, passive voice",
        "seconds": 60,
        "tip": "Imagine you're teaching a complete beginner. Be precise.",
    },
    {
        "id": "b2_remote_work",
        "level": "B2",
        "category": "Debate",
        "title": "Remote work: yes or no?",
        "prompt": "Do you think companies should let employees work from home permanently? Give your opinion and respond to the opposite view.",
        "task": "Speak for 75 seconds. Use opinion phrases and at least one concession ('although', 'while it's true that...').",
        "target": "Opinion language, concession, linking words",
        "seconds": 75,
        "tip": "A strong answer acknowledges the other side before rejecting it.",
    },
    {
        "id": "b2_airport",
        "level": "B2",
        "category": "Roleplay",
        "title": "Lost suitcase",
        "prompt": "Roleplay: your suitcase didn't arrive at the airport. Explain the problem politely and ask for a solution.",
        "task": "Speak for 60 seconds. Use polite requests and check information ('Could you...', 'Would it be possible...', 'Just to confirm...').",
        "target": "Politeness, indirect questions, problem-solving",
        "seconds": 60,
        "tip": "Stay calm and firm. Repeat the key information to confirm.",
    },
    {
        "id": "c1_ai_creativity",
        "level": "C1",
        "category": "Debate",
        "title": "AI and creativity",
        "prompt": "Some people claim AI will eventually make human creativity obsolete. To what extent do you agree?",
        "task": "Speak for 90 seconds. Hedge your claims and use at least two concessive structures.",
        "target": "Hedging, concession, complex noun phrases",
        "seconds": 90,
        "tip": "Try: 'While there is a case for..., I would argue that...'.",
    },
    {
        "id": "c1_failure",
        "level": "C1",
        "category": "Narrative",
        "title": "A failure that taught you something",
        "prompt": "Tell me about a time you failed at something meaningful. What did you learn, and what would you do differently?",
        "task": "Speak for 90 seconds. Use inversion for emphasis at least once ('Not only did I...', 'Had I known...').",
        "target": "Inversion, reflection, advanced narrative",
        "seconds": 90,
        "tip": "A C1 story has a clear turning point, not just a list of events.",
    },
    {
        "id": "c1_pitch",
        "level": "C1",
        "category": "Presentation",
        "title": "The 60-second pitch",
        "prompt": "Pitch a product or service you would love to create. Hook me in the first sentence and end with a clear call to action.",
        "task": "Speak for 60 seconds. Use persuasive language, one vivid metaphor and a memorable closing line.",
        "target": "Persuasion, rhetorical devices, signposting",
        "seconds": 60,
        "tip": "Start with a problem, not with 'I want to talk about...'.",
    },
    {
        "id": "c1_deadline",
        "level": "C1",
        "category": "Roleplay",
        "title": "Negotiate a deadline",
        "prompt": "Roleplay: you need two more weeks for a project. Your manager is under pressure. Negotiate without sounding defensive.",
        "task": "Speak for 75 seconds. Use diplomatic language, conditionals and a concrete compromise.",
        "target": "Diplomacy, conditionals, softeners",
        "seconds": 75,
        "tip": "Aim for 'If we were to..., would that work for you?' rather than 'I can't'.",
    },
    {
        "id": "c1_cars",
        "level": "C1",
        "category": "Debate",
        "title": "Should cities ban cars?",
        "prompt": "Should city centres ban private cars entirely? Consider the environment, the economy and quality of life.",
        "task": "Speak for 90 seconds. Structure your answer with signposting and evaluate at least two perspectives.",
        "target": "Argument structure, evaluation, cohesion",
        "seconds": 90,
        "tip": "Use 'On the one hand...', 'That said...', 'The real question is whether...'.",
    },
    {
        "id": "c1_networking",
        "level": "C1",
        "category": "Roleplay",
        "title": "Networking small talk",
        "prompt": "Roleplay: you're at a conference and meet someone interesting. Start a natural conversation and find a shared interest.",
        "task": "Speak for 60 seconds. Ask at least two follow-up questions and avoid interview-style interrogation.",
        "target": "Small talk, follow-up questions, active listening",
        "seconds": 60,
        "tip": "React before you ask: 'That's interesting — how did you get into that?'.",
    },
    {
        "id": "b2_opinion_learning",
        "level": "B2",
        "category": "Fluency",
        "title": "How you learn best",
        "prompt": "What is the most effective way for you to learn a language? Describe your routine and one habit you want to change.",
        "task": "Speak for 60 seconds. Use frequency adverbs and at least one conditional ('If I...').",
        "target": "Habits, frequency, conditionals",
        "seconds": 60,
        "tip": "Be concrete: times, apps, people, situations.",
    },
    {
        "id": "c1_remote_culture",
        "level": "C1",
        "category": "Debate",
        "title": "Remote teams and culture",
        "prompt": "Can a fully remote company build a strong culture? What are the trade-offs?",
        "task": "Speak for 90 seconds. Use cleft sentences and at least one rhetorical question.",
        "target": "Cleft sentences, trade-offs, rhetorical questions",
        "seconds": 90,
        "tip": "Try: 'What really matters is...', 'It's not the office that creates culture — it's...'.",
    },
]

CATEGORIES = sorted({challenge["category"] for challenge in CHALLENGES})
LEVELS = ["B2", "C1"]


def challenge_by_id(challenge_id: str) -> dict[str, Any] | None:
    return next((challenge for challenge in CHALLENGES if challenge["id"] == challenge_id), None)


def _extract_json(text: str) -> dict | None:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _number(value: Any, default: float = 3.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return max(1.0, min(5.0, round(number * 2) / 2))


def _text(value: Any) -> str:
    return str(value or "").strip()


def _normalize(data: dict, challenge: dict, transcript: str, duration: float) -> dict:
    scores_in = data.get("scores") if isinstance(data.get("scores"), dict) else {}
    scores = {
        "task": _number(scores_in.get("task")),
        "fluency": _number(scores_in.get("fluency")),
        "vocabulary": _number(scores_in.get("vocabulary")),
        "grammar": _number(scores_in.get("grammar")),
    }
    overall = round(sum(scores.values()) / len(scores), 1)

    corrections = []
    for item in data.get("corrections") or []:
        if not isinstance(item, dict):
            continue
        you = _text(item.get("you"))
        better = _text(item.get("better"))
        why = _text(item.get("why"))
        if better:
            corrections.append({"you": you, "better": better, "why": why})
    corrections = corrections[:3]

    strengths = [_text(item) for item in (data.get("strengths") or []) if _text(item)][:4]
    words = len(transcript.split())
    wpm = round(words / duration * 60) if duration > 0 else 0

    return {
        "scores": scores,
        "overall": overall,
        "strengths": strengths,
        "corrections": corrections,
        "upgrade": _text(data.get("upgrade")),
        "coach_note": _text(data.get("coach_note")),
        "next_question": _text(data.get("next_question")),
        "model_answer": _text(data.get("model_answer")),
        "words": words,
        "wpm": int(data.get("wpm") or wpm),
        "duration": round(duration, 1),
        "level": challenge["level"],
        "challenge_id": challenge["id"],
        "challenge_title": challenge["title"],
        "transcript": transcript,
    }


def evaluate_attempt(client, challenge: dict, transcript: str, duration: float,
                     level: str = "B2", goal: str = "", interests: str = "",
                     language: dict | None = None) -> dict:
    """Evalúa el transcript con una rúbrica CEFR y devuelve JSON normalizado."""

    target_lang = languages.resolve(language) if language else None
    non_english = bool(target_lang and not languages.is_english(target_lang))
    if non_english:
        lang_name = target_lang["name"]
        native = target_lang["native"]
        label = native if native.casefold() == lang_name.casefold() else f"{native} ({lang_name})"
        system = f"""You are a CEFR examiner and expert {label} speaking coach. You evaluate spoken {label} by learners at B2–C1.

Evaluate ONLY the transcript and the duration. You cannot hear pronunciation, so never score pronunciation. Be honest but encouraging: do not inflate scores, but do not destroy confidence. Reward risk-taking, natural collocations and clear structure.

LANGUAGE RULE (CRITICAL): The learner is practising {label}. The transcript and the challenge are in {label}. Write EVERY human-readable value in the JSON — strengths, corrections[].better, corrections[].why, upgrade, coach_note, next_question, model_answer — entirely in {native}, using its native script and natural style. Do NOT write explanations or feedback in English or Spanish. Keep JSON keys exactly as shown in English. corrections[].you must be the exact phrase from the transcript.

Return ONLY a valid JSON object with this exact schema (no markdown, no commentary):
{{
  "scores": {{"task": 1-5, "fluency": 1-5, "vocabulary": 1-5, "grammar": 1-5}},
  "strengths": ["specific strength in {native}", "specific strength in {native}"],
  "corrections": [
    {{"you": "exact phrase from transcript (or empty if paraphrased)", "better": "a more natural B2/C1 version in {native}", "why": "short explanation in {native}"}}
  ],
  "upgrade": "one C1-level phrase or structure in {native} the learner should steal for next time",
  "coach_note": "2-4 sentences of direct, personalised feedback in {native}",
  "next_question": "one follow-up speaking question in {native} that extends the same topic",
  "model_answer": "a natural 60-90 second C1 model answer in {native} to the original challenge, 120-180 words"
}}

Scoring guide:
- 1 = barely communicates the task
- 2 = basic ideas but limited control
- 3 = solid B2: clear, some errors
- 4 = strong B2 / emerging C1: natural, flexible, few errors
- 5 = confident C1: precise, cohesive, idiomatic.
Use .5 increments when useful. Corrections must be real phrases from the transcript. Limit to 3 corrections with the highest impact. Do not comment on spelling or punctuation. Do not mention being an AI."""
        user = f"""LEVEL TARGET: {level}
LEARNER GOAL: {goal or 'Speak confidently'}
LEARNER INTERESTS: {interests or 'general topics'}

CHALLENGE: {challenge['title']} ({challenge['level']} · {challenge['category']})
PROMPT: {challenge['prompt']}
TASK: {challenge['task']}
TARGET: {challenge['target']}
DURATION: {duration:.1f} seconds

TRANSCRIPT:
\"\"\"{transcript}\"\"\"

Evaluate this speaking attempt in {native}. All feedback values must be written in {native}. Return only the JSON object."""
    else:
        system = """You are a CEFR examiner and expert English speaking coach. You evaluate spoken English for Spanish-speaking learners at B2–C1.

Evaluate ONLY the transcript and the duration. You cannot hear pronunciation, so never score pronunciation. Be honest but encouraging: do not inflate scores, but do not destroy confidence. Reward risk-taking, natural collocations and clear structure.

Return ONLY a valid JSON object with this exact schema (no markdown, no commentary):
{
  "scores": {"task": 1-5, "fluency": 1-5, "vocabulary": 1-5, "grammar": 1-5},
  "strengths": ["specific strength", "specific strength"],
  "corrections": [
    {"you": "exact phrase from transcript (or empty if paraphrased)", "better": "a more natural B2/C1 version", "why": "short explanation in English"}
  ],
  "upgrade": "one C1-level phrase or structure the learner should steal for next time",
  "coach_note": "2-4 sentences of direct, personalised feedback in English",
  "next_question": "one follow-up speaking question that extends the same topic",
  "model_answer": "a natural 60-90 second C1 model answer to the original challenge, 120-180 words"
}

Scoring guide:
- 1 = barely communicates the task
- 2 = basic ideas but limited control
- 3 = solid B2: clear, some errors
- 4 = strong B2 / emerging C1: natural, flexible, few errors
- 5 = confident C1: precise, cohesive, idiomatic.
Use .5 increments when useful. Corrections must be real phrases from the transcript. Limit to 3 corrections with the highest impact. Do not comment on spelling or punctuation. Do not mention being an AI."""

        user = f"""LEVEL TARGET: {level}
LEARNER GOAL: {goal or 'Speak English confidently'}
LEARNER INTERESTS: {interests or 'general topics'}

CHALLENGE: {challenge['title']} ({challenge['level']} · {challenge['category']})
PROMPT: {challenge['prompt']}
TASK: {challenge['task']}
TARGET LANGUAGE: {challenge['target']}
DURATION: {duration:.1f} seconds

TRANSCRIPT:
\"\"\"{transcript}\"\"\"

Evaluate this speaking attempt. Return only the JSON object."""

    response = client.chat(
        [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        [],
    )
    content = response.get("content", "")
    data = _extract_json(content)

    if data is None:
        data = {
            "scores": {"task": 3, "fluency": 3, "vocabulary": 3, "grammar": 3},
            "strengths": [],
            "corrections": [],
            "upgrade": "",
            "coach_note": content[:1200],
            "next_question": "" if non_english else "Would you like to try the challenge again?",
            "model_answer": "",
        }

    return _normalize(data, challenge, transcript, duration)
