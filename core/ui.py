"""Interfaz de terminal: colores, banner, spinner y helpers."""

from __future__ import annotations

import os
import re
import sys
import threading
import time

_USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def _wrap(code: str, text: str) -> str:
    if not _USE_COLOR:
        return text
    return f"\033[{code}m{text}\033[0m"


def cyan(t: str) -> str:
    return _wrap("96", t)


def green(t: str) -> str:
    return _wrap("92", t)


def yellow(t: str) -> str:
    return _wrap("93", t)


def red(t: str) -> str:
    return _wrap("91", t)


def dim(t: str) -> str:
    return _wrap("2", t)


def bold(t: str) -> str:
    return _wrap("1", t)


def clear_line() -> None:
    if sys.stdout.isatty():
        sys.stdout.write("\r\033[K")
        sys.stdout.flush()


BANNER = r"""
      █████╗ ██╗   ██╗ █████╗
     ██╔══██╗██║   ██║██╔══██╗
     ███████║██║   ██║███████║
     ██╔══██║╚██╗ ██╔╝██╔══██║
     ██║  ██║ ╚████╔╝ ██║  ██║
     ╚═╝  ╚═╝  ╚═══╝  ╚═╝  ╚═╝
"""


def banner(model: str, voice: bool = False) -> None:
    print(cyan(BANNER))
    print(f"  {bold(cyan('AVA'))}  {dim('·')}  Real-English Studio · lessons, speaking & progress")
    print(f"  {dim('modelo:')} {model}")
    extras = ["voz ON" if voice else "voz OFF", "escribe /ayuda para comandos"]
    print(f"  {dim(' · '.join(extras))}\n")


def info(message: str) -> None:
    print(f"{cyan('ℹ')} {message}")


def warn(message: str) -> None:
    print(f"{yellow('⚠')} {message}")


def error(message: str) -> None:
    print(f"{red('✖')} {message}")


def success(message: str) -> None:
    print(f"{green('✓')} {message}")


def prompt() -> str:
    return cyan("tú ▸ ") if _USE_COLOR else "tú ▸ "


def assistant(text: str) -> None:
    prefix = bold(cyan("AVA")) + " " + dim("▸")
    print(f"\n{prefix} {text}\n")


def ask_yes_no(question: str, default: bool = False) -> bool:
    suffix = "[S/n]" if default else "[s/N]"
    try:
        answer = input(f"\n{yellow('⚠ ACCIÓN SENSIBLE')}\n{question}\n{yellow(suffix)} ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    if not answer:
        return default
    return answer in {"s", "si", "sí", "y", "yes", "dale", "ok"}


_ICONS = {
    "run_shell": "💻",
    "run_python": "🐍",
    "read_file": "📄",
    "write_file": "✍️",
    "list_dir": "📁",
    "find_files": "🔎",
    "web_search": "🌐",
    "fetch_url": "🌐",
    "download_file": "⬇️",
    "info_system": "🖥️",
    "remember": "🧠",
    "recall": "🧠",
    "forget": "🧠",
    "task_add": "✅",
    "task_list": "✅",
    "task_done": "✅",
    "task_delete": "✅",
    "speak": "🔊",
    "notify": "🔔",
    "clipboard_get": "📋",
    "clipboard_set": "📋",
    "open_path": "🚀",
}


def tool_call(name: str, summary: str) -> None:
    icon = _ICONS.get(name, "⚙")
    print(f"  {icon} {cyan(name)} {dim(summary)}")


def tool_result(ok: bool, summary: str) -> None:
    mark = green("✓") if ok else red("✗")
    print(f"    {mark} {dim(summary)}")


def tool_output(text: str) -> None:
    for line in text.splitlines():
        print(f"      {dim(line)}")


class Spinner:
    """Spinner animado mientras el modelo piensa."""

    FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, label: str = "pensando"):
        self.label = label
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._start = 0.0

    def __enter__(self) -> "Spinner":
        if not sys.stdout.isatty():
            print(dim(f"… {self.label}"), flush=True)
            return self
        self._start = time.time()
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()
        return self

    def _spin(self) -> None:
        i = 0
        while not self._stop.wait(0.08):
            elapsed = time.time() - self._start
            frame = self.FRAMES[i % len(self.FRAMES)]
            sys.stdout.write(f"\r\033[2m{frame} {self.label}… {elapsed:4.1f}s\033[0m")
            sys.stdout.flush()
            i += 1

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=0.3)
        clear_line()


def plain_for_speech(text: str) -> str:
    """Limpia markdown para que espeak no lea símbolos raros."""
    text = re.sub(r"```.*?```", " bloque de código en pantalla. ", text, flags=re.DOTALL)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"https?://\S+", " enlace ", text)
    text = re.sub(r"[*_#>|~]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:900]
