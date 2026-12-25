#!/usr/bin/env python3
"""Ava — Real-English Studio.

Uso:
    python3 ava.py                 # conversación interactiva
    python3 ava.py "your question" # una sola respuesta
    python3 ava.py --voz           # respuestas habladas
    python3 ava.py --ayuda
"""

from __future__ import annotations

import argparse
import sys

from core import __version__, security, ui, voice
from core.agent import Agent
from core.config import DATA_DIR, DB_PATH, ENV_PATH, load_config
from core.llm import LLMError
from core.memory import Memory

HELP = """
Comandos disponibles:
  /ayuda              Muestra esta ayuda
  /nueva              Nueva conversación (el cuaderno se conserva)
  /cuaderno           Lista tu vocabulario y correcciones guardadas
  /olvida <clave>     Borra una entrada del cuaderno
  /progreso           Estadísticas de speaking
  /voz                Activa/desactiva la voz
  /modelo [nombre]    Muestra o cambia el modelo
  /modelos            Lista modelos disponibles en NVIDIA NIM
  /tokens             Consumo de tokens de esta sesión
  /limpia             Limpia la pantalla
  /salir              Salir

Ejemplos:
  "Give me a B2 speaking challenge about travel."
  "Correct my English: I have been living here since three years."
  "Roleplay a job interview for a product manager role."
  "Explain the difference between 'used to' and 'be used to'."
  "Dame un reto C1 para practicar hedging."
  "What does 'nuanced' mean? Give me three examples."
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ava",
        description="Ava — Real-English Studio: lessons, speaking, feedback and progress.",
    )
    parser.add_argument("prompt", nargs="*", help="Mensaje para Ava (si se omite, modo interactivo).")
    parser.add_argument("-m", "--modelo", help="Modelo de NVIDIA NIM a usar.")
    parser.add_argument("--nivel", choices=["B2", "C1"], help="Nivel objetivo (B2 o C1).")
    parser.add_argument("--voz", action="store_true", help="Leer las respuestas en voz alta.")
    parser.add_argument("-v", "--verbose", action="store_true", help="Mostrar la salida completa de las herramientas.")
    parser.add_argument("--sin-historial", action="store_true", help="No cargar la conversación anterior.")
    parser.add_argument("--version", action="version", version=f"Ava English Coach {__version__}")
    return parser


def list_models(config) -> None:
    try:
        import requests

        resp = requests.get(
            f"{config.base_url}/models",
            headers={"Authorization": f"Bearer {config.api_key}"},
            timeout=20,
        )
        resp.raise_for_status()
        models = sorted(item["id"] for item in resp.json().get("data", []))
    except Exception as exc:
        ui.error(security.redact(f"No pude listar modelos: {type(exc).__name__}: {exc}"))
        return
    ui.info(f"{len(models)} modelos disponibles:")
    for model in models:
        marker = "  ← activo" if model == config.model else ""
        print(f"  {model}{marker}")


def handle_command(command: str, agent: Agent, config, memory: Memory) -> bool:
    """Devuelve False si hay que salir."""
    parts = command.strip().split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd in ("/salir", "/exit", "/q"):
        return False
    if cmd in ("/ayuda", "/help", "/?"):
        print(HELP)
    elif cmd == "/nueva":
        agent.new_conversation()
        ui.success("Conversación reiniciada. El cuaderno y el progreso siguen intactos.")
    elif cmd in ("/cuaderno", "/memoria"):
        print(agent.memory.memory_text())
    elif cmd == "/olvida":
        if not arg:
            ui.warn("Uso: /olvida <clave>")
        elif memory.forget(arg):
            ui.success(f"Olvidé '{arg}'.")
        else:
            ui.warn(f"No existe la clave '{arg}'.")
    elif cmd in ("/progreso", "/progress"):
        stats = memory.attempt_stats()
        if not stats["total"]:
            ui.info("Aún no hay intentos de speaking. Abre la app y ve a Speaking Lab.")
        else:
            print(
                f"Speaking attempts: {stats['total']} · average: {stats['average']}/5 "
                f"· best: {stats['best']}/5 · streak: {stats['streak']} day(s)\n"
                f"skills: task {stats['skills']['task']} · fluency {stats['skills']['fluency']} "
                f"· vocabulary {stats['skills']['vocabulary']} · grammar {stats['skills']['grammar']}"
            )
    elif cmd == "/voz":
        config.voice = not config.voice
        if config.voice and not voice.available():
            ui.warn("No hay espeak-ng instalado; no podré hablar.")
            config.voice = False
        else:
            ui.success(f"Voz {'activada' if config.voice else 'desactivada'}.")
    elif cmd == "/modelo":
        if arg:
            agent.set_model(arg)
            ui.success(f"Modelo cambiado a {arg}.")
        else:
            print(f"Activo: {agent.client.model}")
            if config.fallbacks:
                print("Fallbacks: " + ", ".join(config.fallbacks))
    elif cmd == "/modelos":
        list_models(config)
    elif cmd == "/tokens":
        print(agent.usage_text())
    elif cmd == "/limpia":
        if sys.stdout.isatty():
            sys.stdout.write("\033[2J\033[H")
            sys.stdout.flush()
        else:
            print("\n" * 3)
    else:
        ui.warn(f"Comando desconocido: {cmd}. Escribe /ayuda.")
    return True


def speak_answer(text: str, config) -> None:
    if config.voice:
        voice.speak(text)


def run_once(agent: Agent, config, text: str) -> int:
    try:
        answer = agent.ask(text)
    except LLMError as exc:
        ui.error(str(exc))
        return 1
    except KeyboardInterrupt:
        print()
        ui.warn("Interrumpido.")
        return 130
    ui.assistant(answer)
    speak_answer(answer, config)
    return 0


def repl(agent: Agent, config, memory: Memory) -> int:
    ui.banner(agent.client.model, voice=config.voice)
    if config.voice:
        voice.speak("Hi, I'm Ava. Ready to practise your English?")

    while True:
        try:
            raw = input(ui.prompt())
        except KeyboardInterrupt:
            print()
            continue
        except EOFError:
            print()
            break

        text = raw.strip()
        if not text:
            continue

        if text.startswith("/"):
            try:
                if not handle_command(text, agent, config, memory):
                    break
            except KeyboardInterrupt:
                print()
            continue

        try:
            answer = agent.ask(text)
            ui.assistant(answer)
            speak_answer(answer, config)
        except LLMError as exc:
            ui.error(security.redact(str(exc)))
        except KeyboardInterrupt:
            print()
            ui.warn("Interrumpido. Puedes seguir escribiendo.")
        except Exception as exc:
            ui.error(security.redact(f"Error inesperado: {type(exc).__name__}: {exc}"))

    print()
    print(ui.dim("See you next session. Keep speaking!"))
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        config = load_config(model=args.modelo)
    except SystemExit as exc:
        print(exc)
        return 1
    for warning in security.harden_runtime(
        data_dir=DATA_DIR,
        env_path=ENV_PATH,
        db_path=DB_PATH,
        settings_path=DATA_DIR / "app_settings.json",
    ):
        ui.warn(security.redact(warning))

    config.voice = bool(args.voz)
    config.verbose = bool(args.verbose)
    if args.nivel:
        config.learner_level = args.nivel

    if config.voice and not voice.available():
        ui.warn("Pediste voz, pero no hay espeak-ng/espeak instalado. Sigo en texto.")
        config.voice = False

    memory = Memory(DB_PATH)
    agent = Agent(config, memory, load_history=not args.sin_historial)

    try:
        if args.prompt:
            return run_once(agent, config, " ".join(args.prompt).strip())
        return repl(agent, config, memory)
    finally:
        memory.close()


if __name__ == "__main__":
    raise SystemExit(main())
