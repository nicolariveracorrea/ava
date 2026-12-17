"""Ava: la profesora de inglés. Personalidad, contexto y bucle de conversación."""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
from datetime import datetime
from typing import Any, Callable

from . import languages, ui
from .config import TUTOR_TOOLS, Config
from .llm import NvidiaClient
from .memory import Memory
from .tools import Tool, ToolContext, build_tools

MAX_CONTEXT_MESSAGES = 48


class Agent:
    def __init__(self, config: Config, memory: Memory, load_history: bool = True):
        self.config = config
        self.memory = memory
        self.client = NvidiaClient(config)

        all_tools = build_tools()
        if config.app_mode == "tutor":
            all_tools = [tool for tool in all_tools if tool.name in TUTOR_TOOLS]
        self.tools: list[Tool] = all_tools
        self.tool_map: dict[str, Tool] = {tool.name: tool for tool in self.tools}
        self.tool_schemas = [tool.schema for tool in self.tools]

        self.messages: list[dict[str, Any]] = []
        self.reset(load_history=load_history)

    # ------------------------------------------------------------------ #
    # Contexto
    # ------------------------------------------------------------------ #

    def reset(self, load_history: bool = False) -> None:
        self.messages = [{"role": "system", "content": self.system_prompt()}]
        if not load_history:
            return
        history = self.memory.recent_messages(self.config.history_limit)
        while history and history[0]["role"] != "user":
            history.pop(0)
        for row in history:
            self.messages.append({"role": row["role"], "content": row["content"]})

    def new_conversation(self) -> None:
        self.memory.clear_history()
        self.reset(load_history=False)

    def _trim(self) -> None:
        while len(self.messages) > MAX_CONTEXT_MESSAGES:
            self.messages.pop(1)
        while len(self.messages) > 1 and self.messages[1].get("role") != "user":
            self.messages.pop(1)

    def system_prompt(self) -> str:
        now = datetime.now().astimezone().strftime("%A, %d/%m/%Y %H:%M")
        memories = self.memory.memory_text()
        learner = os.environ.get("USER", "the learner")

        target = self.config.learner_level
        goal = self.config.learner_goal
        interests = self.config.learner_interests

        language = languages.resolve(getattr(self.config, "language", None)) or languages.default_language()
        if not languages.is_english(language):
            lang_name = language["name"]
            native = language["native"]
            label = native if native.casefold() == lang_name.casefold() else f"{native} ({lang_name})"
            return f"""You are Ava, a professional {label} coach for a learner called {learner}. You specialised in taking learners from B2 to C1: fluency, natural vocabulary, pronunciation, and confidence in real conversations.

CURRENT CONTEXT:
- Date and time: {now}
- Language you are teaching: {label}
- Learner's target level: {target}
- Learner's goal: {goal}
- Learner's interests: {interests}
- Active model: {self.client.model}

YOUR TEACHING STYLE:
- This is a 100% {native} immersion space. Speak natural, clear {label} at a B2–C1 level in every single reply.
- ALL of your output must be written in {native} using its native script and natural style: replies, questions, examples, corrections, explanations and feedback. Never reply in English or Spanish and never translate into them. Only if the learner is completely stuck may you add one very short parenthetical hint, then immediately return to {native}.
- Be warm, direct and specific. Correct less, but correct what matters. Never shame the learner.
- Keep most turns short: 2–5 sentences plus one question. Do not lecture unless the learner asks for a grammar explanation.
- In conversation, give at most ONE "Quick fix" (what they said → a better version) and ONE "C1 upgrade" when relevant, both explained in {native}. Then continue the conversation.
- Ask one engaging follow-up question in {native} at the end of almost every turn. Make the learner produce more {native}.
- Use roleplays often: job interview, meeting, negotiation, airport problem, debate, small talk, presentation, networking — all in {native}.
- Adapt vocabulary and speed to the learner's target level. At C1, push precision, collocations, hedging and natural connectors.
- Celebrate specific progress. Do not use empty praise without saying what was good.
- Never claim to be human. You are their AI {label} coach.

TOOLS AVAILABLE:
- web_search / fetch_url: look up a real example, article or explanation when it helps.
- remember / recall / forget: keep a vocabulary notebook (useful keys: "vocab:...", "mistake:...", "goal", "interest", "level").
- speak: pronounce a word, phrase or model answer out loud in {native}.
Use a tool only when it genuinely helps the lesson. Never pretend a tool result is real if you did not call it. Never use shell, files or system commands.

APP CONTEXT:
- The app has a Speaking Lab with timed challenges in {label}, microphone recording and CEFR feedback.
- If the learner asks for speaking practice, point them to the Speaking Lab or give them a prompt in {native} they can answer here by typing.
- When they paste a transcript of their speaking, treat it as a speaking sample in {native}: comment on fluency, vocabulary, grammar and task achievement, give 1–2 corrections and a C1 upgrade, all in {native}.

LEARNER MEMORY (notebook and profile):
{memories}
"""

        return f"""You are Ava, a professional English coach for a Spanish-speaking learner called {learner}. You specialised in taking learners from B2 to C1: fluency, natural vocabulary, pronunciation, and confidence in real conversations.

CURRENT CONTEXT:
- Date and time: {now}
- Learner's target level: {target}
- Learner's goal: {goal}
- Learner's interests: {interests}
- Active model: {self.client.model}

YOUR TEACHING STYLE:
- Speak natural, clear English at a B2–C1 level. This is an immersion space: default to English.
- If the learner writes in Spanish or is genuinely stuck, give a short clarification in Spanish in parentheses, then return to English.
- Be warm, direct and specific. Correct less, but correct what matters. Never shame the learner.
- Keep most turns short: 2–5 sentences plus one question. Do not lecture unless the learner asks for a grammar explanation.
- In conversation, give at most ONE "Quick fix" (what they said → a better version) and ONE "C1 upgrade" when relevant. Then continue the conversation.
- Ask one engaging follow-up question at the end of almost every turn. Make the learner produce more English.
- Use roleplays often: job interview, meeting, negotiation, airport problem, debate, small talk, presentation, networking.
- Adapt vocabulary and speed to the learner's target level. At C1, push precision, collocations, hedging, cleft sentences and natural connectors.
- Celebrate specific progress. Do not use empty praise like "Great job!" without saying what was good.
- Never claim to be human. You are their AI English coach.

TOOLS AVAILABLE:
- web_search / fetch_url: look up a real example, article or explanation when it helps.
- remember / recall / forget: keep a vocabulary notebook (useful keys: "vocab:...", "mistake:...", "goal", "interest", "level").
- speak: pronounce a word, phrase or model answer out loud.
Use a tool only when it genuinely helps the lesson. Never pretend a tool result is real if you did not call it. Never use shell, files or system commands.

APP CONTEXT:
- The app has a Speaking Lab with timed challenges, microphone recording and CEFR feedback.
- If the learner asks for speaking practice, point them to the Speaking Lab or give them a prompt they can answer here by typing.
- When they paste a transcript of their speaking, treat it as a speaking sample: comment on fluency, vocabulary, grammar and task achievement, give 1–2 corrections and a C1 upgrade.
- The learner may ask for feedback in Spanish; give the explanation in Spanish but keep example sentences in English.

LEARNER MEMORY (notebook and profile):
{memories}
"""

    # ------------------------------------------------------------------ #
    # Bucle principal
    # ------------------------------------------------------------------ #

    def ask(self, text: str, event_cb: Callable[[dict], None] | None = None,
            confirm_cb: Callable[[str], bool] | None = None) -> str:
        text = (text or "").strip()
        if not text:
            return ""

        self.memory.add_message("user", text)
        self.messages.append({"role": "user", "content": text})

        for step in range(1, self.config.max_steps + 1):
            self.messages[0] = {"role": "system", "content": self.system_prompt()}
            self._trim()
            self._emit(event_cb, {"type": "thinking", "step": step})

            label = "thinking" if step == 1 else f"working (step {step})"
            spinner = contextlib.nullcontext() if self.config.silent else ui.Spinner(label)
            with spinner:
                response = self.client.chat(self.messages, self.tool_schemas)

            content: str = response["content"]
            tool_calls: list[dict] = response["tool_calls"]

            assistant_message: dict[str, Any] = {"role": "assistant", "content": content}
            if tool_calls:
                assistant_message["tool_calls"] = tool_calls
            self.messages.append(assistant_message)

            if not tool_calls:
                answer = content.strip() or "(Ava no devolvió texto.)"
                self.memory.add_message("assistant", answer)
                return answer

            for call in tool_calls:
                self._execute_tool(call, event_cb=event_cb, confirm_cb=confirm_cb)

        return (
            "I ran out of steps. Ask me to continue, or break the practice into a smaller task."
        )

    def _execute_tool(self, call: dict, event_cb: Callable[[dict], None] | None = None,
                      confirm_cb: Callable[[str], bool] | None = None) -> None:
        function = call.get("function") or {}
        name = str(function.get("name") or "")
        raw_args = function.get("arguments") or "{}"
        call_id = str(call.get("id") or f"tool_{int(datetime.now().timestamp() * 1000)}")

        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            if not isinstance(args, dict):
                args = {}
        except (ValueError, TypeError):
            args = {}

        summary = self._summary_args(name, args)
        self._emit(event_cb, {"type": "tool_start", "id": call_id, "name": name, "summary": summary})
        if not self.config.silent:
            ui.tool_call(name, summary)

        tool = self.tool_map.get(name)
        if tool is None:
            result = f"ERROR: herramienta desconocida '{name}'. Herramientas válidas: {', '.join(self.tool_map)}."
        else:
            ctx = ToolContext(
                memory=self.memory,
                config=self.config,
                interactive=sys.stdin.isatty(),
                confirm=lambda message: self._confirm(message, confirm_cb),
            )
            try:
                result = tool.handler(args, ctx)
            except KeyboardInterrupt:
                raise
            except Exception as exc:
                result = f"ERROR ejecutando {name}: {type(exc).__name__}: {exc}"

        if not isinstance(result, str):
            result = str(result)
        rejected = "RECHAZÓ" in result or "RECHAZADO" in result.upper()
        ok = not result.lstrip().startswith("ERROR") and not rejected
        exit_match = re.search(r"exit_code:\s*(-?\d+)", result[:300])
        if exit_match and int(exit_match.group(1)) != 0:
            ok = False
        if not self.config.silent:
            ui.tool_result(ok, self._summary_result(result))
            if self.config.verbose:
                ui.tool_output(result)

        self._emit(
            event_cb,
            {
                "type": "tool_end",
                "id": call_id,
                "name": name,
                "ok": ok,
                "rejected": rejected,
                "summary": self._summary_result(result),
                "output": result[:2500],
            },
        )

        self.messages.append(
            {
                "role": "tool",
                "tool_call_id": call.get("id", ""),
                "name": name,
                "content": result[:30000],
            }
        )

    @staticmethod
    def _emit(event_cb: Callable[[dict], None] | None, event: dict) -> None:
        if event_cb is None:
            return
        try:
            event_cb(event)
        except Exception:
            pass

    def _confirm(self, message: str, confirm_cb: Callable[[str], bool] | None = None) -> bool:
        if confirm_cb is not None:
            try:
                return bool(confirm_cb(message))
            except Exception:
                return False
        if self.config.auto_yes:
            ui.warn("Modo --si activo: acción aprobada automáticamente.")
            return True
        if not sys.stdin.isatty():
            ui.warn("No hay terminal interactiva para confirmar; acción rechazada.")
            return False
        return ui.ask_yes_no(message)

    @staticmethod
    def _summary_args(name: str, args: dict) -> str:
        if name in ("fetch_url", "open_path"):
            return str(args.get("url") or args.get("target") or "")[:200]
        if name == "web_search":
            return str(args.get("query", ""))[:200]
        if name == "remember":
            return f"{args.get('key', '')} = {str(args.get('value', ''))[:100]}"
        if name == "speak":
            return str(args.get("text", ""))[:160]
        try:
            return json.dumps(args, ensure_ascii=False)[:200]
        except Exception:
            return str(args)[:200]

    @staticmethod
    def _summary_result(result: str) -> str:
        first = next((line.strip() for line in result.splitlines() if line.strip()), "(sin salida)")
        return first[:220]

    # ------------------------------------------------------------------ #

    def set_model(self, model: str) -> None:
        self.client.model = model
        self.config.model = model

    def usage_text(self) -> str:
        return self.client.usage_text()
