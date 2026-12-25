"""Grabación de micrófono y transcripción para el Speaking Lab."""

from __future__ import annotations

import array
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

from . import security

PROJECT_DIR = Path(__file__).resolve().parent.parent
VENDOR = PROJECT_DIR / "vendor"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

MIN_PEAK = 250  # por debajo de esto consideramos silencio
MAX_SECONDS = 120


def _parecord_available() -> bool:
    return bool(shutil.which("parecord") or shutil.which("arecord"))


def stt_available() -> bool:
    try:
        import speech_recognition  # noqa: F401
        return _parecord_available()
    except Exception:
        return False


def wav_info(path: Path) -> tuple[float, int]:
    try:
        with wave.open(str(path), "rb") as handle:
            frames = handle.getnframes()
            rate = handle.getframerate() or 1
            duration = frames / rate
            handle.rewind()
            data = handle.readframes(min(frames, rate * MAX_SECONDS))
    except Exception:
        return 0.0, 0
    if not data:
        return duration, 0
    try:
        samples = array.array("h")
        samples.frombytes(data)
        if sys.byteorder == "big":
            samples.byteswap()
        peak = max((abs(value) for value in samples), default=0)
    except Exception:
        peak = 0
    return duration, peak


def transcribe_wav(path: Path, language: str = "en-US") -> tuple[str, str | None]:
    try:
        import speech_recognition as sr
    except Exception as exc:
        return "", f"Falta el módulo de transcripción: {exc}"

    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(str(path)) as source:
            audio = recognizer.record(source)
    except Exception as exc:
        return "", f"No pude leer el audio: {exc}"

    try:
        text = recognizer.recognize_google(audio, language=language or "en-US")
        return (text or "").strip(), None
    except sr.UnknownValueError:
        return "", "No entendí el audio. Habla un poco más alto y cerca del micrófono, o escribe tu respuesta."
    except sr.RequestError as exc:
        return "", f"El servicio de transcripción no está disponible ahora: {exc}. Puedes escribir tu respuesta."
    except Exception as exc:
        return "", f"Error transcribiendo: {type(exc).__name__}: {exc}"


class Recorder:
    """Graba el micrófono del sistema con parecord/arecord y transcribe al parar."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._path: Path | None = None
        self._started = 0.0

    @property
    def recording(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def start(self) -> tuple[bool, str]:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                return False, "Ya hay una grabación en curso."
            if shutil.which("parecord"):
                cmd = [
                    "parecord",
                    "-d", "@DEFAULT_SOURCE@",
                    "--rate=16000",
                    "--channels=1",
                    "--format=s16le",
                    "--file-format=wav",
                ]
            elif shutil.which("arecord"):
                cmd = ["arecord", "-q", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "wav"]
            else:
                return False, "No encontré parecord/arecord en el sistema."

            out_dir = PROJECT_DIR / "data"
            out_dir.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(prefix="ava_rec_", suffix=".wav", dir=str(out_dir))
            os.close(fd)
            self._path = Path(name)
            cmd.append(str(self._path))
            try:
                self._proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    env=security.child_env(),
                    start_new_session=True,
                )
            except Exception as exc:
                self._path.unlink(missing_ok=True)
                self._path = None
                return False, f"No pude abrir el micrófono: {exc}"

            time.sleep(0.45)
            if self._proc.poll() is not None:
                error = ""
                try:
                    error = self._proc.stderr.read().decode("utf-8", "replace").strip()
                except Exception:
                    pass
                self._proc = None
                self._cleanup()
                return False, (error[-300:] or "El micrófono no arrancó. Revisa la entrada de audio.")

            self._started = time.time()
            return True, "Grabando."

    def stop(self, language: str = "en-US") -> dict:
        with self._lock:
            proc = self._proc
            path = self._path
            started = self._started
            self._proc = None
        if proc is None or path is None:
            return {"ok": False, "error": "No hay una grabación en curso."}

        duration = max(0.0, time.time() - started)
        if proc.poll() is None:
            try:
                proc.send_signal(signal.SIGINT)
            except Exception:
                proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2)
        if duration > MAX_SECONDS + 5:
            self._cleanup()
            return {"ok": False, "error": "La grabación era demasiado larga."}
        if not path.exists() or path.stat().st_size < 100:
            self._cleanup()
            return {"ok": False, "error": "No se guardó audio. Revisa tu micrófono."}

        actual_duration, peak = wav_info(path)
        if actual_duration > 0:
            duration = actual_duration
        if peak < MIN_PEAK:
            self._cleanup()
            return {
                "ok": False,
                "error": "No se detectó voz. El micrófono está en silencio o muteado.",
                "peak": peak,
            }

        transcript, error = transcribe_wav(path, language=language or "en-US")
        self._cleanup()
        if error:
            return {"ok": False, "error": error, "duration": round(duration, 1), "peak": peak}
        return {
            "ok": True,
            "transcript": transcript,
            "duration": round(duration, 1),
            "peak": peak,
        }

    def cancel(self) -> None:
        with self._lock:
            proc = self._proc
            self._proc = None
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        self._cleanup()

    def _cleanup(self) -> None:
        with self._lock:
            path = self._path
            self._path = None
        if path is not None:
            try:
                path.unlink(missing_ok=True)
            except Exception:
                pass
