"""Configuración central de Ava, tu profesora de inglés real."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from . import languages

PROJECT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_DIR / ".env"
DATA_DIR = PROJECT_DIR / "data"
DB_PATH = DATA_DIR / "ava.db"

APP_NAME = "Ava"
APP_TAGLINE = "Real-English Studio"

DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_FALLBACKS = [
    "mistralai/mistral-large-4-1t-a52b",
    "z-ai/glm-5.3-flash",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
]

# Ava no necesita ejecutar comandos ni tocar archivos: solo aprender contigo.
TUTOR_TOOLS = {
    "web_search",
    "fetch_url",
    "remember",
    "recall",
    "forget",
    "speak",
}


def load_env(path: Path = ENV_PATH) -> None:
    """Carga .env sin dependencias externas. No pisa variables ya definidas."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


@dataclass
class Config:
    api_key: str
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    fallbacks: list[str] = field(default_factory=lambda: list(DEFAULT_FALLBACKS))
    max_steps: int = 20
    timeout: int = 120
    max_tokens: int = 8192
    history_limit: int = 12
    voice: bool = False
    auto_yes: bool = False
    verbose: bool = False
    silent: bool = False
    learner_level: str = "B2"
    learner_goal: str = "Speak English confidently at work and in real conversations."
    learner_interests: str = "technology, travel, films, career growth"
    app_mode: str = "tutor"
    language: dict = field(default_factory=languages.default_language)


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


def load_config(model: str | None = None) -> Config:
    load_env()

    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        raise SystemExit(
            "❌ Falta NVIDIA_API_KEY.\n"
            f"   Edita {ENV_PATH} y vuelve a intentarlo."
        )

    base_url = os.environ.get("NVIDIA_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    chosen = (model or os.environ.get("AVA_MODEL") or DEFAULT_MODEL).strip()

    raw_fallbacks = os.environ.get("AVA_FALLBACKS", "").strip()
    if raw_fallbacks:
        fallbacks = [m.strip() for m in raw_fallbacks.split(",") if m.strip()]
    else:
        fallbacks = list(DEFAULT_FALLBACKS)
    fallbacks = [m for m in fallbacks if m != chosen]

    level = os.environ.get("AVA_LEARNER_LEVEL", "B2").strip().upper()
    if level not in ("B2", "C1"):
        level = "B2"

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    return Config(
        api_key=api_key,
        base_url=base_url,
        model=chosen,
        fallbacks=fallbacks,
        max_steps=_env_int("AVA_MAX_STEPS", 20),
        timeout=_env_int("AVA_TIMEOUT", 120),
        max_tokens=_env_int("AVA_MAX_TOKENS", 8192),
        learner_level=level,
        learner_goal=os.environ.get(
            "AVA_LEARNER_GOAL",
            "Speak English confidently at work and in real conversations.",
        ),
        learner_interests=os.environ.get(
            "AVA_LEARNER_INTERESTS",
            "technology, travel, films, career growth",
        ),
        language=languages.resolve(os.environ.get("AVA_LEARNER_LANGUAGE", "eng"))
        or languages.default_language(),
    )
