"""Voz de Ava: Edge TTS neural multiidioma con espeak como respaldo."""

from __future__ import annotations

import asyncio
import hashlib
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import languages, security, ui

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

CACHE_DIR = ROOT / "data" / "voice_cache"
VOICE = os.environ.get("AVA_VOICE", "en-US-AvaNeural")
_LOCK = threading.Lock()
_VOICE_LOCK = threading.Lock()
_VOICE_CACHE: dict[str, str | None] = {}
_CACHE_LIMIT = 80


def _edge_importable() -> bool:
    try:
        import edge_tts  # noqa: F401
    except Exception:
        return False
    return True


def _player_available() -> bool:
    return bool(
        shutil.which("ffplay")
        or (shutil.which("ffmpeg") and (shutil.which("paplay") or shutil.which("aplay")))
    )


def _edge_available() -> bool:
    return _edge_importable() and _player_available()


def available() -> str | None:
    if _edge_importable():
        return "edge"
    return shutil.which("espeak-ng") or shutil.which("espeak")


def _locale_prefix(language: dict | None) -> str:
    if not isinstance(language, dict):
        return ""
    raw = str(language.get("bcp47") or language.get("code") or "").strip().lower()
    return raw.split("-", 1)[0].split("_", 1)[0]


def _lookup_edge_voice(locale_prefix: str) -> str | None:
    """Busca una voz Edge para el idioma (se cachea; nunca rompe si falla)."""
    if not locale_prefix:
        return None
    with _VOICE_LOCK:
        if locale_prefix in _VOICE_CACHE:
            return _VOICE_CACHE[locale_prefix]
    found: str | None = None
    try:
        import edge_tts

        async def run():
            return await asyncio.wait_for(edge_tts.list_voices(), timeout=8)

        voices = asyncio.run(run())
        matches = [
            item for item in voices
            if str(item.get("ShortName", "")).lower().startswith(f"{locale_prefix}-")
        ]
        female = [item for item in matches if str(item.get("Gender", "")).lower() == "female"]
        chosen = (female or matches or [None])[0]
        if chosen:
            found = str(chosen.get("ShortName") or "") or None
    except Exception:
        found = None
    with _VOICE_LOCK:
        _VOICE_CACHE[locale_prefix] = found
    return found


def voice_for(language: dict | None = None) -> str | None:
    """Devuelve el ShortName de Edge TTS para el idioma activo."""
    if not _edge_importable():
        return None
    if not language or languages.is_english(language):
        return VOICE
    hint = str(language.get("voice") or "").strip() if isinstance(language, dict) else ""
    if hint:
        return hint
    return _lookup_edge_voice(_locale_prefix(language))


def name(language: dict | None = None) -> str:
    if _edge_importable():
        if not language or languages.is_english(language):
            return f"{VOICE} · neural"
        hint = str(language.get("voice") or "").strip() if isinstance(language, dict) else ""
        if not hint:
            with _VOICE_LOCK:
                cached = _VOICE_CACHE.get(_locale_prefix(language))
            hint = cached or ""
        if hint:
            return f"{hint} · neural"
        return f"{language.get('bcp47') or language.get('code') or 'auto'} · voz automática"
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    return "espeak-ng · fallback" if exe else "sin voz"


def _cache_path(text: str, voice_name: str) -> Path:
    digest = hashlib.sha256(f"{voice_name}|{text}".encode("utf-8")).hexdigest()[:24]
    return CACHE_DIR / f"{digest}.mp3"


def _edge_save(text: str, path: Path, voice_name: str) -> None:
    import edge_tts

    async def run() -> None:
        communicate = edge_tts.Communicate(text, voice_name, rate="-2%")
        await communicate.save(str(path))

    asyncio.run(run())


def _play(path: Path) -> bool:
    ffplay = shutil.which("ffplay")
    if ffplay:
        try:
            subprocess.run(
                [ffplay, "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=180,
                env=security.child_env(),
                check=False,
            )
            return True
        except Exception:
            pass

    ffmpeg = shutil.which("ffmpeg")
    player = shutil.which("paplay") or shutil.which("aplay")
    if ffmpeg and player:
        try:
            wav = path.with_suffix(".wav")
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "quiet", "-i", str(path), str(wav)],
                check=False,
                timeout=30,
                env=security.child_env(),
            )
            subprocess.run(
                [player, str(wav)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=180,
                env=security.child_env(),
                check=False,
            )
            return True
        except Exception:
            pass
    return False


def ensure_audio(text: str, language: dict | None = None) -> Path | None:
    """Genera (o reutiliza) el MP3 de Ava en el idioma activo."""
    cleaned = ui.plain_for_speech(text)
    if not cleaned or not _edge_importable():
        return None
    voice_name = voice_for(language)
    if not voice_name:
        return None
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    target = _cache_path(cleaned, voice_name)
    with _LOCK:
        if not target.exists() or target.stat().st_size < 100:
            part = target.with_suffix(".part")
            last_error = None
            for attempt in range(2):
                try:
                    _edge_save(cleaned, part, voice_name)
                    if part.exists() and part.stat().st_size > 100:
                        os.replace(part, target)
                        break
                    last_error = RuntimeError("audio vacío")
                except Exception as exc:
                    last_error = exc
                time.sleep(0.8)
            if not target.exists() or target.stat().st_size < 100:
                part.unlink(missing_ok=True)
                raise RuntimeError(f"audio no generado: {last_error}")
        # Keep the cache bounded.
        files = sorted(CACHE_DIR.glob("*.mp3"), key=lambda item: item.stat().st_mtime)
        for old in files[:-_CACHE_LIMIT]:
            old.unlink(missing_ok=True)
        return target


def _speak_edge(text: str, language: dict | None = None) -> None:
    try:
        target = ensure_audio(text, language=language)
        if target is None or not _play(target):
            raise RuntimeError("no se pudo reproducir")
    except Exception:
        _speak_espeak(text, language=language)


def _speak_espeak(text: str, language: dict | None = None) -> None:
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        return
    code = _locale_prefix(language) or "en"
    if code == "en":
        code = "en-us"
    try:
        subprocess.run(
            [exe, "-v", code, "-s", "165", text],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=90,
            env=security.child_env(),
            check=False,
        )
    except Exception:
        pass


def speak(text: str, language: dict | None = None) -> bool:
    cleaned = ui.plain_for_speech(text)
    if not cleaned:
        return False
    if _edge_available():
        if voice_for(language):
            threading.Thread(
                target=_speak_edge,
                args=(cleaned, language),
                daemon=True,
                name="ava-voice",
            ).start()
            return True
        if shutil.which("espeak-ng") or shutil.which("espeak"):
            threading.Thread(
                target=_speak_espeak,
                args=(cleaned, language),
                daemon=True,
                name="ava-voice-espeak",
            ).start()
            return True
        return False
    if shutil.which("espeak-ng") or shutil.which("espeak"):
        threading.Thread(
            target=_speak_espeak,
            args=(cleaned, language),
            daemon=True,
            name="ava-voice-espeak",
        ).start()
        return True
    return False
