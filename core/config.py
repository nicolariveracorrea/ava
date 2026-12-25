"""Configuración central de Ava, tu profesora de inglés real."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from . import languages, security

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

_ALLOWED_ENV_KEYS = {"NVIDIA_API_KEY", "NVIDIA_BASE_URL", "NO_COLOR"}
_FILE_ENV: dict[str, str] = {}


def _env_key_allowed(key: str) -> bool:
    return key in _ALLOWED_ENV_KEYS or key.startswith("AVA_")


def _env_text(name: str, default: str = "") -> str:
    if name in os.environ:
        return os.environ[name]
    return _FILE_ENV.get(name, default)


def load_env(path: Path = ENV_PATH) -> None:
    """Carga .env de forma segura. No pisa variables ya definidas."""
    if not path.exists():
        return
    if path.is_symlink():
        return
    security.secure_private_file(path, 0o600)
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for raw in raw_text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if not key or not _env_key_allowed(key):
            continue
        _FILE_ENV.setdefault(key, value)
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
        return int(_env_text(name, str(default)))
    except ValueError:
        return default


def _validated_base_url(base_url: str) -> str:
    parsed = urlsplit(base_url)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise SystemExit("❌ NVIDIA_BASE_URL no es una URL válida.")
    if parsed.scheme == "http" and not security.is_loopback_host(parsed.hostname):
        raise SystemExit(
            "❌ NVIDIA_BASE_URL debe usar https:// (HTTP solo se permite en localhost)."
        )
    return base_url


def load_config(model: str | None = None) -> Config:
    try:
        os.umask(0o077)
    except OSError:
        pass
    load_env()
    security.secure_private_dir(DATA_DIR, 0o700)

    api_key = _env_text("NVIDIA_API_KEY").strip()
    if not api_key:
        raise SystemExit(
            "❌ Falta NVIDIA_API_KEY.\n"
            f"   Edita {ENV_PATH} y vuelve a intentarlo."
        )
    security.register_secret(api_key)
    _FILE_ENV["NVIDIA_API_KEY"] = api_key
    os.environ.pop("NVIDIA_API_KEY", None)

    base_url = _validated_base_url(
        _env_text("NVIDIA_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    )
    chosen = (model or _env_text("AVA_MODEL") or DEFAULT_MODEL).strip()

    raw_fallbacks = _env_text("AVA_FALLBACKS").strip()
    if raw_fallbacks:
        fallbacks = [m.strip() for m in raw_fallbacks.split(",") if m.strip()]
    else:
        fallbacks = list(DEFAULT_FALLBACKS)
    fallbacks = [m for m in fallbacks if m != chosen]

    level = _env_text("AVA_LEARNER_LEVEL", "B2").strip().upper()
    if level not in ("B2", "C1"):
        level = "B2"

    return Config(
        api_key=api_key,
        base_url=base_url,
        model=chosen,
        fallbacks=fallbacks,
        max_steps=_env_int("AVA_MAX_STEPS", 20),
        timeout=_env_int("AVA_TIMEOUT", 120),
        max_tokens=_env_int("AVA_MAX_TOKENS", 8192),
        learner_level=level,
        learner_goal=_env_text(
            "AVA_LEARNER_GOAL",
            "Speak English confidently at work and in real conversations.",
        ),
        learner_interests=_env_text(
            "AVA_LEARNER_INTERESTS",
            "technology, travel, films, career growth",
        ),
        language=languages.resolve(_env_text("AVA_LEARNER_LANGUAGE", "eng"))
        or languages.default_language(),
    )
