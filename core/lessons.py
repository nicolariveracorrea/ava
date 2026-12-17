"""Currículo de inglés real de Ava: unidades, lecciones y ejercicios.

El objetivo no es enseñar inglés de examen, sino las frases que los nativos
usan de verdad en el día a día: small talk, trabajo, planes, texting, quedadas.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any


def _choice(prompt: str, options: list[str], answer: int, explanation: str) -> dict[str, Any]:
    return {
        "type": "choice",
        "prompt": prompt,
        "options": options,
        "answer": answer,
        "explanation": explanation,
    }


def _fill(sentence: str, options: list[str], answer: int, explanation: str) -> dict[str, Any]:
    return {
        "type": "fill",
        "prompt": "Complete it like a native.",
        "sentence": sentence,
        "options": options,
        "answer": answer,
        "explanation": explanation,
    }


def _order(words: list[str], answer: str, explanation: str) -> dict[str, Any]:
    return {
        "type": "order",
        "prompt": "Build the most natural sentence.",
        "words": words,
        "answer": answer,
        "explanation": explanation,
    }


def _listen(phrase: str, options: list[str], answer: int, explanation: str) -> dict[str, Any]:
    return {
        "type": "listen",
        "prompt": "Listen and choose what it means.",
        "phrase": phrase,
        "options": options,
        "answer": answer,
        "explanation": explanation,
    }


UNITS: list[dict[str, Any]] = [
    {
        "id": "u1",
        "number": 1,
        "title": "Small talk, but make it real",
        "subtitle": "Greetings, check-ins and effortless replies",
        "color": "#c6ff00",
        "light": "#1a2400",
        "icon": "👋",
        "lessons": [
            {
                "id": "u1l1",
                "title": "How's it going?",
                "subtitle": "The greeting you'll actually hear",
                "xp": 18,
                "exercises": [
                    _choice(
                        "Your friend texts: 'How's it going?' What sounds most natural?",
                        ["Pretty good, you?", "I am fine, thank you.", "How do you do?", "I am well, and you?"],
                        0,
                        "'Pretty good, you?' is relaxed and reciprocal. 'How do you do?' is very formal and old-fashioned.",
                    ),
                    _fill(
                        "Not gonna ___ — it's been a crazy week.",
                        ["lie", "joke", "pretend", "complain"],
                        0,
                        "'Not gonna lie' is a super common way to admit something honestly.",
                    ),
                    _order(
                        ["Not", "much,", "you?"],
                        "Not much, you?",
                        "A short, natural reply to 'What's up?'. You don't need a full sentence.",
                    ),
                    _listen(
                        "I'm good, thanks. How about you?",
                        ["I'm fine, thanks. And you?", "I am excellent, thank you, sir.", "I am good at it.", "I have been good."],
                        0,
                        "This is the normal casual version. 'And you?' or 'How about you?' keeps the conversation going.",
                    ),
                ],
            },
            {
                "id": "u1l2",
                "title": "Can't complain",
                "subtitle": "How to say life is fine without sounding like a robot",
                "xp": 18,
                "exercises": [
                    _choice(
                        "Someone asks: 'How's life?' What's the most natural answer?",
                        ["Can't complain — keeping busy.", "I cannot make a complaint.", "Life is complaining.", "My life is very complained."],
                        0,
                        "'Can't complain' means things are fine. It's a relaxed, very common reply.",
                    ),
                    _fill(
                        "Same old, same old — ___, you know how it is.",
                        ["keeping busy", "making busy", "doing a busy", "busy-ing"],
                        0,
                        "'Keeping busy' is the natural collocation. 'Same old, same old' means nothing much has changed.",
                    ),
                    _order(
                        ["I've", "been", "keeping", "busy,", "but", "I", "can't", "complain."],
                        "I've been keeping busy, but I can't complain.",
                        "This is a classic small-talk answer: positive, casual and easy to respond to.",
                    ),
                    _listen(
                        "Not too bad, thanks. Yourself?",
                        ["Pretty good — and you?", "I am not bad at all.", "Thank you, yourself.", "I am not too bad at this."],
                        0,
                        "'Not too bad' is a relaxed way to say you're okay. 'Yourself?' is a short, natural 'and you?'.",
                    ),
                ],
            },
            {
                "id": "u1l3",
                "title": "Catch you later",
                "subtitle": "Goodbyes that don't sound like an email",
                "xp": 18,
                "exercises": [
                    _choice(
                        "You're leaving a casual hangout. What do you say?",
                        ["Catch you later!", "I shall see you at a subsequent time.", "Goodbye forever.", "I am leaving now."],
                        0,
                        "'Catch you later' is friendly and casual. It doesn't mean a specific time.",
                    ),
                    _fill(
                        "Right, I'm ___ — have a good one!",
                        ["off", "in", "on", "up"],
                        0,
                        "'I'm off' means 'I'm leaving'. 'Have a good one' is a casual way to say 'have a nice day'.",
                    ),
                    _order(
                        ["Let's", "grab", "a", "coffee", "sometime", "soon."],
                        "Let's grab a coffee sometime soon.",
                        "'Grab a coffee' is much more natural than 'drink a coffee' in casual conversation.",
                    ),
                    _listen(
                        "Have a good one!",
                        ["Have a nice day!", "You have one good item.", "Be a good person.", "I want a good one."],
                        0,
                        "A very common casual goodbye. You can also say 'Have a good evening' or 'Take care'.",
                    ),
                ],
            },
        ],
    },
    {
        "id": "u2",
        "number": 2,
        "title": "Plans, flaking & keeping it casual",
        "subtitle": "Invitations, cancellations and flexible plans",
        "color": "#00e5ff",
        "light": "#001c24",
        "icon": "📅",
        "lessons": [
            {
                "id": "u2l1",
                "title": "Wanna grab a coffee?",
                "subtitle": "Invite someone without sounding formal",
                "xp": 18,
                "exercises": [
                    _choice(
                        "You want to invite a friend for coffee. What's the most natural text?",
                        ["Wanna grab a coffee later?", "Would you like to consume a coffee at a later time?", "Do you want to drink coffee?", "Are you able to coffee?"],
                        0,
                        "'Wanna' = 'want to'. 'Grab a coffee' is the natural casual phrase. The other options are stiff or wrong.",
                    ),
                    _fill(
                        "I'm ___ — what time works for you?",
                        ["down", "up", "in", "on"],
                        0,
                        "'I'm down' means 'I'm in' or 'I'm up for it'. Very common in casual plans.",
                    ),
                    _order(
                        ["Are", "you", "free", "to", "grab", "a", "bite?"],
                        "Are you free to grab a bite?",
                        "'Grab a bite' means get something to eat. It's casual and friendly.",
                    ),
                    _listen(
                        "Fancy grabbing a drink?",
                        ["Would you like to get a drink?", "Do you fancy this drink?", "Is the drink fancy?", "Are you drinking?"],
                        0,
                        "Very British and casual. 'Fancy' here means 'would you like to'.",
                    ),
                ],
            },
            {
                "id": "u2l2",
                "title": "I'm gonna have to bail",
                "subtitle": "Cancel plans without sounding like a contract",
                "xp": 18,
                "exercises": [
                    _choice(
                        "You can't go tonight. What's the most natural message?",
                        ["Something came up — I'm gonna have to bail.", "I cancel my participation tonight.", "I will not attend, therefore goodbye.", "I am unable to make an appearance."],
                        0,
                        "'Something came up' + 'I'm gonna have to bail' is the natural casual combo. 'Bail' = cancel at the last minute.",
                    ),
                    _fill(
                        "Can we take a rain ___?",
                        ["check", "day", "coat", "drop"],
                        0,
                        "'Take a rain check' means postpone. It's friendly, not a hard cancellation.",
                    ),
                    _order(
                        ["Can", "we", "push", "it", "to", "next", "week?"],
                        "Can we push it to next week?",
                        "'Push it' means move the plan to a later time. Very common in work and social plans.",
                    ),
                    _listen(
                        "I'm really sorry, but I can't make it.",
                        ["I can't come.", "I can't make anything.", "I won't make it myself.", "I am not able to create it."],
                        0,
                        "'I can't make it' is the standard natural way to say you can't attend.",
                    ),
                ],
            },
            {
                "id": "u2l3",
                "title": "Let's play it by ear",
                "subtitle": "Flexible plans and low-pressure invites",
                "xp": 18,
                "exercises": [
                    _choice(
                        "What does 'Let's play it by ear' mean?",
                        ["Let's decide as we go.", "Let's meet at the ear doctor.", "Let's cancel the plan.", "Let's book tickets now."],
                        0,
                        "It means you'll decide later based on how things go. Perfect when you don't want to lock in a time.",
                    ),
                    _fill(
                        "I'm not sure yet — let's ___.",
                        ["play it by ear", "make a plan", "decide now", "cancel it"],
                        0,
                        "'Play it by ear' is the idiom for staying flexible. The other options change the meaning.",
                    ),
                    _order(
                        ["I'll", "give", "you", "a", "shout", "when", "I'm", "free."],
                        "I'll give you a shout when I'm free.",
                        "'Give you a shout' means contact you. It's casual and common in UK and US English.",
                    ),
                    _listen(
                        "I'm easy either way.",
                        ["I don't mind — you choose.", "I am easy to please.", "Either way is difficult.", "I am easy to find."],
                        0,
                        "'I'm easy' means 'I don't have a strong preference'. It's casual; use 'I'm flexible' in more formal situations.",
                    ),
                ],
            },
        ],
    },
    {
        "id": "u3",
        "number": 3,
        "title": "Work talk that sounds native",
        "subtitle": "Busy, follow-ups and meeting phrases",
        "color": "#ff2bd6",
        "light": "#24001f",
        "icon": "💼",
        "lessons": [
            {
                "id": "u3l1",
                "title": "I'm swamped",
                "subtitle": "Say you're busy without saying 'I am very busy'",
                "xp": 18,
                "exercises": [
                    _choice(
                        "Your manager asks if you can take on more work. What's the most natural reply?",
                        ["I'm swamped right now, but I can look at it tomorrow.", "I am flooded with tasks, therefore no.", "I have a lot of work, so I refuse.", "I am extremely busy like a bee."],
                        0,
                        "'Swamped' is the natural informal word for extremely busy. The others sound unnatural or too blunt.",
                    ),
                    _fill(
                        "I've got a lot on my ___ at the moment.",
                        ["plate", "table", "desk", "head"],
                        0,
                        "'Have a lot on your plate' is a common idiom for having a lot of work or problems.",
                    ),
                    _order(
                        ["Can", "we", "circle", "back", "on", "this", "tomorrow?"],
                        "Can we circle back on this tomorrow?",
                        "'Circle back' = return to a topic later. Very common in meetings.",
                    ),
                    _listen(
                        "I'm slammed this week.",
                        ["I'm extremely busy this week.", "I was hit this week.", "I'm closed this week.", "I'm drunk this week."],
                        0,
                        "'Slammed' is another informal way to say extremely busy, especially in US work English.",
                    ),
                ],
            },
            {
                "id": "u3l2",
                "title": "Let's circle back",
                "subtitle": "Meetings, follow-ups and looping people in",
                "xp": 18,
                "exercises": [
                    _choice(
                        "We didn't finish the topic. What's the most natural thing to say?",
                        ["Let's circle back to this next meeting.", "Let's return on this next meeting.", "Let's repeat this next meeting.", "Let's come again to this next meeting."],
                        0,
                        "'Circle back to' is the natural meeting phrase. 'Return to' would also work, but 'return on' is wrong.",
                    ),
                    _fill(
                        "I'll loop you ___ on the email thread.",
                        ["in", "on", "up", "with"],
                        0,
                        "'Loop someone in' means include them in a conversation or email.",
                    ),
                    _order(
                        ["I'll", "touch", "base", "with", "you", "on", "Friday."],
                        "I'll touch base with you on Friday.",
                        "'Touch base' = check in briefly. It's common in work English and sounds natural.",
                    ),
                    _listen(
                        "Let's take this offline.",
                        ["Let's discuss it separately later.", "Let's turn off the internet.", "Let's leave the office.", "Let's cancel the project."],
                        0,
                        "In meetings, 'take this offline' means discuss it privately or later, not in the main meeting.",
                    ),
                ],
            },
            {
                "id": "u3l3",
                "title": "I'm on it",
                "subtitle": "Sound reliable without writing an essay",
                "xp": 18,
                "exercises": [
                    _choice(
                        "Your boss asks for the report. What's the most natural reply?",
                        ["Yep, I'm on it.", "Yes, I am standing on it.", "I am in it.", "I will be on the report physically."],
                        0,
                        "'I'm on it' means I'm already working on it. Short, confident and natural.",
                    ),
                    _fill(
                        "I'll get back to you ___ end of day.",
                        ["by", "in", "at", "on"],
                        0,
                        "'By end of day' is standard work English. You can also say 'by EOD'.",
                    ),
                    _order(
                        ["Just", "a", "heads-up:", "the", "deadline", "moved."],
                        "Just a heads-up: the deadline moved.",
                        "'Heads-up' is a friendly warning or piece of information. Very common in work chats.",
                    ),
                    _listen(
                        "I'll keep you posted.",
                        ["I'll keep you updated.", "I'll send you a postcard.", "I'll post you somewhere.", "I'll keep the post."],
                        0,
                        "'Keep you posted' = keep you informed. A natural alternative to 'I will update you'.",
                    ),
                ],
            },
        ],
    },
    {
        "id": "u4",
        "number": 4,
        "title": "Reacting like an actual human",
        "subtitle": "Surprise, disbelief and 'that makes sense'",
        "color": "#ff9f1c",
        "light": "#241500",
        "icon": "😅",
        "lessons": [
            {
                "id": "u4l1",
                "title": "That tracks",
                "subtitle": "The internet's favourite 'that makes sense'",
                "xp": 18,
                "exercises": [
                    _choice(
                        "He forgot his keys again. What's the most natural reaction?",
                        ["That tracks.", "That follows the tracks.", "He is a train.", "That is tracking."],
                        0,
                        "'That tracks' means that makes sense or fits the pattern. It's very common in casual online English.",
                    ),
                    _fill(
                        "I'm not surprised — that ___.",
                        ["tracks", "tracks it", "is tracked", "has tracks"],
                        0,
                        "Again, 'that tracks' is the fixed expression. Don't add an object.",
                    ),
                    _order(
                        ["No", "way,", "that's", "actually", "wild."],
                        "No way, that's actually wild.",
                        "'That's wild' = that's crazy/surprising. 'Actually' makes the reaction sound more conversational.",
                    ),
                    _listen(
                        "I'm dead.",
                        ["I'm laughing so hard.", "I am literally dead.", "I am no longer alive.", "I am dead tired."],
                        0,
                        "In texting and memes, 'I'm dead' usually means 'that's hilarious'. Context changes everything: 'I'm dead tired' means exhausted.",
                    ),
                ],
            },
            {
                "id": "u4l2",
                "title": "No way!",
                "subtitle": "React to good news like a real person",
                "xp": 18,
                "exercises": [
                    _choice(
                        "'I got the job!' What's the best reaction?",
                        ["No way! Congrats!", "I do not believe you exist.", "That is not a way.", "No road! Congratulations."],
                        0,
                        "'No way!' expresses surprise or disbelief in a friendly way. 'Congrats' is the natural short form of congratulations.",
                    ),
                    _fill(
                        "You're ___ me!",
                        ["kidding", "kidding me", "a kid", "kid"],
                        0,
                        "'You're kidding me!' = I can't believe it. Very common in spoken English.",
                    ),
                    _order(
                        ["Wait,", "are", "you", "serious", "right", "now?"],
                        "Wait, are you serious right now?",
                        "'Wait' + 'right now' makes the reaction sound spontaneous and conversational.",
                    ),
                    _listen(
                        "That's sick!",
                        ["That's awesome!", "That's ill.", "That's disgusting.", "That's unhealthy."],
                        0,
                        "In casual English, 'sick' can mean excellent/impressive. Tone and context matter; it can also mean ill.",
                    ),
                ],
            },
            {
                "id": "u4l3",
                "title": "Fair enough",
                "subtitle": "Accept an answer without starting a debate",
                "xp": 18,
                "exercises": [
                    _choice(
                        "'I can't come tonight — I'm exhausted.' What's the most natural reply?",
                        ["Fair enough.", "That is fair enough money.", "You are fair.", "Enough fair."],
                        0,
                        "'Fair enough' means 'that's reasonable, I accept it'. It's friendly and closes the topic.",
                    ),
                    _fill(
                        "I see where you're ___ from.",
                        ["coming", "going", "walking", "driving"],
                        0,
                        "'I see where you're coming from' = I understand your perspective. Great for disagreeing politely.",
                    ),
                    _order(
                        ["To", "be", "fair,", "she", "did", "warn", "us."],
                        "To be fair, she did warn us.",
                        "'To be fair' adds balance to an opinion. Very common in everyday arguments.",
                    ),
                    _listen(
                        "That's a bit of a stretch.",
                        ["That's an exaggeration.", "That's a long stretch.", "That's a bit of exercise.", "That's a stretch of road."],
                        0,
                        "'That's a stretch' means the claim is hard to believe or exaggerated. 'A bit of a' softens it.",
                    ),
                ],
            },
        ],
    },
    {
        "id": "u5",
        "number": 5,
        "title": "Out & about",
        "subtitle": "Food, drinks, paying and low-pressure plans",
        "color": "#ff4d6d",
        "light": "#24040b",
        "icon": "🍽️",
        "lessons": [
            {
                "id": "u5l1",
                "title": "Grab a bite",
                "subtitle": "Food plans that sound effortless",
                "xp": 18,
                "exercises": [
                    _choice(
                        "I'm starving. Wanna grab a ___?",
                        ["bite", "food", "meal", "eat"],
                        0,
                        "'Grab a bite' is the natural phrase. 'Grab a food' is not English; 'grab a meal' is possible but less casual.",
                    ),
                    _fill(
                        "This place is a bit of a hole in the ___.",
                        ["wall", "floor", "street", "corner"],
                        0,
                        "A 'hole in the wall' is a small, unpretentious place — often with great food.",
                    ),
                    _order(
                        ["Let's", "split", "the", "bill,", "yeah?"],
                        "Let's split the bill, yeah?",
                        "'Split the bill' = share the cost. 'Yeah?' at the end makes it casual and collaborative.",
                    ),
                    _listen(
                        "It's on me tonight.",
                        ["I'm paying tonight.", "I'm standing on it tonight.", "It's my turn to cook.", "I'm on top of it tonight."],
                        0,
                        "'It's on me' means I'm paying. Very common when someone offers to treat you.",
                    ),
                ],
            },
            {
                "id": "u5l2",
                "title": "I'm easy",
                "subtitle": "Say you don't mind without being boring",
                "xp": 18,
                "exercises": [
                    _choice(
                        "Where do you want to eat? What's the most natural reply?",
                        ["I'm easy — you pick.", "I am easy to eat.", "I am a simple person.", "Easy, where do you want?"],
                        0,
                        "'I'm easy' means 'I don't mind, I'm flexible'. Don't use it in formal situations; 'I'm flexible' is safer.",
                    ),
                    _fill(
                        "I'm not really in the ___ for a big night.",
                        ["mood", "feeling", "head", "mind"],
                        0,
                        "'In the mood for' is the fixed phrase. It means you feel like doing something.",
                    ),
                    _order(
                        ["I", "could", "go", "for", "a", "cold", "drink."],
                        "I could go for a cold drink.",
                        "'I could go for' = I'd really like. Very natural when suggesting food or drink.",
                    ),
                    _listen(
                        "I'll pass, thanks.",
                        ["No, thank you.", "I will walk past, thanks.", "I passed the exam, thanks.", "Give me a pass, thanks."],
                        0,
                        "'I'll pass' is a polite, casual way to decline an offer.",
                    ),
                ],
            },
            {
                "id": "u5l3",
                "title": "It's on me",
                "subtitle": "Pay, split and offer like a local",
                "xp": 18,
                "exercises": [
                    _choice(
                        "Let me get this. What's the most natural reply?",
                        ["No, it's on me this time.", "No, it's on my body.", "No, I am on it.", "No, it stands on me."],
                        0,
                        "'It's on me' means I'm paying. 'Let me get this' is also a natural way to offer to pay.",
                    ),
                    _fill(
                        "Do you want to ___ the bill?",
                        ["split", "cut", "break", "share"],
                        0,
                        "'Split the bill' is the standard phrase. 'Share the bill' is possible, but less idiomatic.",
                    ),
                    _order(
                        ["I'll", "grab", "the", "next", "round."],
                        "I'll grab the next round.",
                        "'Grab the next round' = buy the next drinks for everyone. Very common in bars.",
                    ),
                    _listen(
                        "Put it on my tab.",
                        ["Add it to my bill for later.", "Put it on my table.", "Write it on my tab.", "Leave it on top of me."],
                        0,
                        "A 'tab' is a running bill at a bar. 'Put it on my tab' means I'll pay at the end.",
                    ),
                ],
            },
        ],
    },
    {
        "id": "u6",
        "number": 6,
        "title": "Texting & group chats",
        "subtitle": "The abbreviations natives actually type",
        "color": "#39ff88",
        "light": "#002414",
        "icon": "💬",
        "lessons": [
            {
                "id": "u6l1",
                "title": "omw, sorry",
                "subtitle": "Late, but make it casual",
                "xp": 18,
                "exercises": [
                    _choice(
                        "Your friend texts 'omw'. What does it mean?",
                        ["On my way.", "Oh my word.", "On Monday, whatever.", "One more week."],
                        0,
                        "'omw' = on my way. A tiny, extremely common text abbreviation.",
                    ),
                    _fill(
                        "Running five minutes late — ___!",
                        ["omw", "brb", "tbh", "idk"],
                        0,
                        "'omw' fits here: you're on your way. The other abbreviations mean different things.",
                    ),
                    _order(
                        ["lmk", "when", "you're", "free"],
                        "lmk when you're free",
                        "'lmk' = let me know. It doesn't need a capital letter in a casual text.",
                    ),
                    _listen(
                        "brb",
                        ["Be right back.", "Bring beer.", "Be really busy.", "Bye, really bye."],
                        0,
                        "'brb' = be right back. Used when you leave a chat for a moment.",
                    ),
                ],
            },
            {
                "id": "u6l2",
                "title": "ngl, that's wild",
                "subtitle": "Text reactions with attitude",
                "xp": 18,
                "exercises": [
                    _choice(
                        "What does 'ngl' mean in a text?",
                        ["not gonna lie", "no good luck", "never go late", "not great, later"],
                        0,
                        "'ngl' = not gonna lie. It usually introduces an honest or slightly blunt opinion.",
                    ),
                    _fill(
                        "___ I didn't expect that.",
                        ["ngl", "idk", "omw", "brb"],
                        0,
                        "'ngl' works because you're being honest. 'idk' means 'I don't know'; it doesn't fit the sentence.",
                    ),
                    _order(
                        ["tbh", "I'm", "not", "surprised"],
                        "tbh I'm not surprised",
                        "'tbh' = to be honest. Very common at the start of a casual opinion.",
                    ),
                    _listen(
                        "idk, maybe?",
                        ["I don't know, maybe?", "I do know, maybe?", "I didn't know, maybe?", "I don't care, maybe?"],
                        0,
                        "'idk' = I don't know. The question mark makes it sound unsure and casual.",
                    ),
                ],
            },
            {
                "id": "u6l3",
                "title": "Let's link up",
                "subtitle": "Make plans without writing a formal email",
                "xp": 18,
                "exercises": [
                    _choice(
                        "What does 'Let's link up soon' mean?",
                        ["Let's meet up soon.", "Let's connect our phones.", "Let's walk in a line.", "Let's link websites."],
                        0,
                        "'Link up' is slang for meet up or connect. Very natural in casual messages.",
                    ),
                    _fill(
                        "I'll hit you ___ later.",
                        ["up", "on", "in", "at"],
                        0,
                        "'Hit you up' = contact you. It's casual; don't use it in a formal email.",
                    ),
                    _order(
                        ["Are", "you", "around", "this", "weekend?"],
                        "Are you around this weekend?",
                        "'Are you around?' = are you available / in town? Much more natural than 'Do you exist this weekend?'",
                    ),
                    _listen(
                        "I'm out of town.",
                        ["I'm away from the city.", "I'm outside the town.", "I'm out of ideas.", "I'm going downtown."],
                        0,
                        "'Out of town' means away from your city. Very common when declining plans.",
                    ),
                ],
            },
        ],
    },
]


DAILY_PHRASES: list[dict[str, str]] = [
    {
        "phrase": "I'm swamped.",
        "meaning": "I'm extremely busy.",
        "example": "Can we talk later? I'm swamped right now.",
        "register": "casual / work",
    },
    {
        "phrase": "Let's play it by ear.",
        "meaning": "Let's decide as we go.",
        "example": "I'm not sure what time I'll finish — let's play it by ear.",
        "register": "casual",
    },
    {
        "phrase": "I'm down.",
        "meaning": "I'm in / I'd like to.",
        "example": "We're getting pizza later. You in? — I'm down.",
        "register": "casual",
    },
    {
        "phrase": "That tracks.",
        "meaning": "That makes sense; that fits the pattern.",
        "example": "He forgot his keys again. — That tracks.",
        "register": "casual / online",
    },
    {
        "phrase": "No worries.",
        "meaning": "It's okay; don't worry about it.",
        "example": "Sorry I'm late! — No worries, we just sat down.",
        "register": "casual",
    },
    {
        "phrase": "I'll touch base with you.",
        "meaning": "I'll check in with you later.",
        "example": "I'll touch base with you on Friday once I have an update.",
        "register": "work",
    },
    {
        "phrase": "It's a double-edged sword.",
        "meaning": "It has both advantages and disadvantages.",
        "example": "Remote work is a double-edged sword: more freedom, less connection.",
        "register": "neutral / work",
    },
    {
        "phrase": "Long story short.",
        "meaning": "To summarise quickly.",
        "example": "Long story short, we missed the train and had to take a taxi.",
        "register": "casual",
    },
    {
        "phrase": "I'm not gonna lie.",
        "meaning": "To be honest (often before a blunt opinion).",
        "example": "I'm not gonna lie, that meeting could have been an email.",
        "register": "casual",
    },
    {
        "phrase": "It is what it is.",
        "meaning": "It's not ideal, but we can't change it.",
        "example": "We lost the client. It is what it is — let's learn from it.",
        "register": "casual / work",
    },
]


LESSON_ORDER: list[str] = [lesson["id"] for unit in UNITS for lesson in unit["lessons"]]


def lesson_by_id(lesson_id: str) -> dict[str, Any] | None:
    for unit in UNITS:
        for lesson in unit["lessons"]:
            if lesson["id"] == lesson_id:
                return lesson
    return None


def unit_for_lesson(lesson_id: str) -> dict[str, Any] | None:
    for unit in UNITS:
        if any(lesson["id"] == lesson_id for lesson in unit["lessons"]):
            return unit
    return None


def daily_phrase() -> dict[str, str]:
    day = _dt.date.today().toordinal()
    return DAILY_PHRASES[day % len(DAILY_PHRASES)]
