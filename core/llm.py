"""Cliente para el cerebro de Ava vía NVIDIA NIM (API compatible con OpenAI)."""

from __future__ import annotations

import json
import threading
import time
from typing import Any

import requests

from . import security, ui
from .config import Config


class LLMError(RuntimeError):
    pass


class _Retryable(Exception):
    pass


class _Fatal(Exception):
    pass


class NvidiaClient:
    def __init__(self, config: Config):
        self.config = config
        self.model = config.model
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {config.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "AvaEnglishCoach/2.0",
            }
        )
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.calls = 0
        self._lock = threading.Lock()

    def chat(self, messages: list[dict], tools: list[dict]) -> dict[str, Any]:
        models = [self.model] + [m for m in self.config.fallbacks if m != self.model]
        errors: list[str] = []

        with self._lock:
            for model in models:
                for attempt in range(2):
                    try:
                        result = self._request(model, messages, tools)
                        if model != self.model:
                            if not self.config.silent:
                                ui.warn(f"El modelo principal no respondió; usando {model}.")
                            self.model = model
                        return result
                    except _Retryable as exc:
                        errors.append(f"{model}: {exc}")
                        if attempt == 0:
                            time.sleep(1.2)
                            continue
                        break
                    except _Fatal as exc:
                        errors.append(f"{model}: {exc}")
                        break
                    except requests.RequestException as exc:
                        errors.append(f"{model}: red: {type(exc).__name__}")
                        break

        detail = "\n  ".join(errors[-5:]) if errors else "error desconocido"
        raise LLMError(
            "No pude contactar con el cerebro de Ava (NVIDIA NIM).\n"
            f"  {security.redact(detail)}\n"
            "Revisa tu conexión, la llave y el nombre del modelo."
        )

    def _request(self, model: str, messages: list[dict], tools: list[dict]) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": self.config.max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        url = f"{self.config.base_url}/chat/completions"
        try:
            resp = self.session.post(
                url,
                json=payload,
                timeout=(15, self.config.timeout),
            )
        except requests.Timeout as exc:
            raise _Retryable("timeout") from exc
        except requests.RequestException as exc:
            raise _Retryable(f"red: {type(exc).__name__}") from exc

        if resp.status_code in (429, 500, 502, 503, 504):
            body = security.redact(resp.text[:300].replace("\n", " "))
            raise _Retryable(f"HTTP {resp.status_code}: {body}")
        if resp.status_code >= 400:
            body = security.redact(resp.text[:400].replace("\n", " "))
            raise _Fatal(f"HTTP {resp.status_code}: {body}")

        try:
            data = resp.json()
        except ValueError as exc:
            raise _Retryable("la API devolvió algo que no es JSON") from exc

        choices = data.get("choices") or []
        if not choices:
            raise _Retryable("la API no devolvió choices")
        message = choices[0].get("message") or {}

        content = message.get("content")
        if isinstance(content, list):
            pieces = []
            for part in content:
                if isinstance(part, dict) and part.get("type") in ("text", "output_text"):
                    pieces.append(str(part.get("text", "")))
            content = "".join(pieces)
        content = content or ""

        tool_calls: list[dict[str, Any]] = []
        for index, call in enumerate(message.get("tool_calls") or []):
            function = call.get("function") or {}
            arguments = function.get("arguments", "{}")
            if isinstance(arguments, dict):
                arguments = json.dumps(arguments, ensure_ascii=False)
            if not isinstance(arguments, str):
                arguments = "{}"
            tool_calls.append(
                {
                    "id": call.get("id") or f"call_{int(time.time() * 1000)}_{index}",
                    "type": "function",
                    "function": {
                        "name": str(function.get("name") or ""),
                        "arguments": arguments,
                    },
                }
            )

        if not content.strip() and not tool_calls:
            raise _Retryable("respuesta vacía del modelo")

        usage = data.get("usage") or {}
        self.prompt_tokens += int(usage.get("prompt_tokens") or 0)
        self.completion_tokens += int(usage.get("completion_tokens") or 0)
        self.calls += 1

        return {
            "content": content,
            "tool_calls": tool_calls,
            "model": model,
            "reasoning": message.get("reasoning_content") or "",
            "usage": usage,
        }

    def usage_text(self) -> str:
        total = self.prompt_tokens + self.completion_tokens
        return (
            f"llamadas: {self.calls} · tokens: {total} "
            f"(prompt {self.prompt_tokens} / respuesta {self.completion_tokens})\n"
            f"modelo activo: {self.model}"
        )
