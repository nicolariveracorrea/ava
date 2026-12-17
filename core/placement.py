"""Examen de nivel de Ava: 10 preguntas de inglés real y CEFR."""

from __future__ import annotations

from typing import Any

QUESTIONS: list[dict[str, Any]] = [
    {
        "id": "q1",
        "focus": "Vocabulary · real register",
        "question": "You're extremely busy. Which sounds most natural?",
        "options": [
            "I'm swamped right now.",
            "I have much work.",
            "I am full of work.",
            "My work is very busy.",
        ],
        "answer": 0,
    },
    {
        "id": "q2",
        "focus": "Native expression",
        "question": "A friend says: 'Something came up — I'm gonna have to bail.' What do they mean?",
        "options": [
            "They have to cancel the plan.",
            "They will arrive late.",
            "They have to pay for something.",
            "They want to leave work early.",
        ],
        "answer": 0,
    },
    {
        "id": "q3",
        "focus": "Idioms · plans",
        "question": "What does 'Let's take a rain check' mean?",
        "options": [
            "Let's postpone it.",
            "Let's buy an umbrella.",
            "Let's check the weather.",
            "Let's cancel forever.",
        ],
        "answer": 0,
    },
    {
        "id": "q4",
        "focus": "Grammar · third conditional",
        "question": "If I ___ about the deadline, I would have started earlier.",
        "options": ["had known", "knew", "have known", "know"],
        "answer": 0,
    },
    {
        "id": "q5",
        "focus": "Grammar · present perfect",
        "question": "I've been working here ___ three years.",
        "options": ["for", "since", "from", "during"],
        "answer": 0,
    },
    {
        "id": "q6",
        "focus": "Native reaction",
        "question": "Your friend forgets his keys again. You say: 'That tracks.' What does it mean?",
        "options": [
            "That makes sense; it fits the pattern.",
            "That follows a railway line.",
            "That is a train.",
            "That is completely wrong.",
        ],
        "answer": 0,
    },
    {
        "id": "q7",
        "focus": "Diplomatic disagreement",
        "question": "Which is the most natural way to disagree at work?",
        "options": [
            "I see where you're coming from, but I'm not sure I agree.",
            "You are completely wrong.",
            "That is a stupid idea.",
            "I don't care what you think.",
        ],
        "answer": 0,
    },
    {
        "id": "q8",
        "focus": "Grammar · inversion",
        "question": "___ late, but he also forgot the slides.",
        "options": [
            "Not only was he",
            "Not only he was",
            "Not only he is",
            "Not only did he was",
        ],
        "answer": 0,
    },
    {
        "id": "q9",
        "focus": "Work slang",
        "question": "Your manager asks for the report. Which reply sounds most native?",
        "options": [
            "I'm on it — I'll get back to you by end of day.",
            "I am standing on it and will return.",
            "I will contact you at the end of the day.",
            "I am in it until the day ends.",
        ],
        "answer": 0,
    },
    {
        "id": "q10",
        "focus": "C1 structure",
        "question": "Which sentence sounds most advanced and natural?",
        "options": [
            "Had I known how difficult it would be, I would have prepared differently.",
            "If I would have known how difficult it was, I would prepare different.",
            "I had known it was difficult, so I prepared different.",
            "If I knew how difficult it would be, I would acted differently.",
        ],
        "answer": 0,
    },
]


# Reparte la respuesta correcta para que no esté siempre en la opción A.
_POSITIONS = [2, 1, 3, 1, 2, 3, 1, 2, 3, 1]
for _index, _question in enumerate(QUESTIONS):
    _correct = _question["options"].pop(_question["answer"])
    _position = _POSITIONS[_index % len(_POSITIONS)]
    _question["options"].insert(_position, _correct)
    _question["answer"] = _position


def public_questions() -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "focus": item["focus"],
            "question": item["question"],
            "options": item["options"],
        }
        for item in QUESTIONS
    ]


def score_answers(answers: list[int]) -> int:
    score = 0
    for index, question in enumerate(QUESTIONS):
        try:
            selected = int(answers[index])
        except (IndexError, TypeError, ValueError):
            continue
        if selected == question["answer"]:
            score += 1
    return score


def placement_result(score: int) -> dict[str, Any]:
    total = len(QUESTIONS)
    if score >= 8:
        level = "C1"
        label = "C1 · ready to stretch"
        recommended = 3
        message = (
            "You have strong control of natural English. You can move quickly through the early chapters "
            "and focus on precision, debate and advanced structures."
        )
    elif score >= 5:
        level = "B2"
        label = "Strong B2 · almost C1"
        recommended = 2
        message = (
            "You're solid at B2. Your next step is pushing natural phrases, connected speech and C1 structures "
            "without losing accuracy."
        )
    else:
        level = "B2"
        label = "B2 · building real fluency"
        recommended = 1
        message = (
            "You have a good base. Focus on the phrases people actually use, then build speed and confidence "
            "before reaching for C1 structures."
        )
    return {
        "score": score,
        "total": total,
        "level": level,
        "label": label,
        "recommended_chapter": recommended,
        "message": message,
    }
