"""Herramientas de apoyo de Ava: web, memoria, voz y utilidades locales."""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin

import requests

from . import security, voice

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
MAX_OUTPUT = 14000


# --------------------------------------------------------------------------- #
# Infraestructura
# --------------------------------------------------------------------------- #

@dataclass
class ToolContext:
    memory: Any
    config: Any
    interactive: bool = True
    confirm: Callable[[str], bool] | None = None

    def ask(self, message: str) -> bool:
        if self.confirm is None:
            return False
        return bool(self.confirm(message))


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    handler: Callable[[dict, "ToolContext"], str]

    @property
    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def _obj(**props: Any) -> dict:
    """Construye un JSON Schema de objeto simple."""
    required = props.pop("_required", [])
    return {"type": "object", "properties": props, "required": required}


def _str(description: str, **extra: Any) -> dict:
    return {"type": "string", "description": description, **extra}


def _int(description: str, default: int | None = None, **extra: Any) -> dict:
    out = {"type": "integer", "description": description, **extra}
    if default is not None:
        out["default"] = default
    return out


def _bool(description: str, default: bool = False) -> dict:
    return {"type": "boolean", "description": description, "default": default}


def _truncate(text: str, limit: int = MAX_OUTPUT) -> str:
    text = str(text)
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n… [truncado: {len(text) - limit} caracteres más]"


def _resolve(path: str) -> Path:
    raw = str(path or "").strip()
    p = Path(os.path.expandvars(os.path.expanduser(raw)))
    if not p.is_absolute():
        p = Path.cwd() / p
    return p.resolve()


def _as_int(value: Any, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(int(value), high))
    except (TypeError, ValueError):
        return default


def _human_size(size: float) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while size >= 1024 and i < len(units) - 1:
        size /= 1024
        i += 1
    return f"{size:.1f} {units[i]}" if i else f"{int(size)} B"


_DANGEROUS = [
    r"\brm\b",
    r"\brmdir\b",
    r"\bunlink\b",
    r"\bshred\b",
    r"\bsudo\b",
    r"\bdoas\b",
    r"\bmkfs(\.\w+)?\b",
    r"\bdd\b",
    r"\bfdisk\b",
    r"\bparted\b",
    r"\bshutdown\b",
    r"\breboot\b",
    r"\bpoweroff\b",
    r"\bhalt\b",
    r"\bkill(all)?\b",
    r"\bpkill\b",
    r"\bchmod\s+-R\b",
    r"\bchown\s+-R\b",
    r"\bgit\s+reset\s+--hard\b",
    r"\bgit\s+clean\s+-[a-zA-Z]*f",
    r"\bgit\s+push\b[^\n]*--force",
    r"\bdrop\s+(table|database)\b",
    r"\btruncate\b",
    r"\b(apt|apt-get|dnf|yum|pacman)\s+(remove|purge|autoremove)\b",
    r"\bpip3?\s+uninstall\b",
    r"\bnpm\s+[^\n]*-g\b",
    r"\bcrontab\s+-r\b",
    r":\(\)\s*\{",
    r">\s*/dev/sd",
    r"\btee\s+/etc/",
    r">\s*/etc/",
    r"\bsystemctl\s+(stop|disable|mask|poweroff|reboot)\b",
    r"\b(curl|wget)\b[^|\n]*\|\s*(ba)?sh\b",
    r"\bfind\b[^\n]*-delete\b",
    r"\bmv\s+/\*",
    r"\bchmod\s+777\s+/",
    r"\bwipefs\b",
]


def dangerous_reason(command: str) -> str | None:
    for pattern in _DANGEROUS:
        match = re.search(pattern, command, re.IGNORECASE | re.MULTILINE)
        if match:
            return match.group(0)
    return None


# --------------------------------------------------------------------------- #
# Shell y procesos
# --------------------------------------------------------------------------- #

def _run_shell(args: dict, ctx: ToolContext) -> str:
    command = str(args.get("command", "")).strip()
    if not command:
        return "ERROR: el comando está vacío."

    timeout = _as_int(args.get("timeout"), 60, 1, 600)
    cwd_arg = str(args.get("cwd", "") or "").strip()
    cwd = _resolve(cwd_arg) if cwd_arg else None
    if cwd is not None and not cwd.is_dir():
        return f"ERROR: el directorio de trabajo no existe: {cwd}"

    reason = dangerous_reason(command)
    if reason:
        approved = ctx.ask(
            f"El comando coincide con un patrón riesgoso ({reason!r}):\n\n"
            f"  {command[:900]}\n\n¿Ejecutarlo de todas formas?"
        )
        if not approved:
            return (
                "El usuario RECHAZÓ ejecutar este comando peligroso. "
                "No lo reintentes sin permiso explícito; propón una alternativa segura."
            )

    try:
        proc = subprocess.Popen(
            ["bash", "-lc", command],
            cwd=str(cwd) if cwd else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=security.child_env(),
            start_new_session=True,
        )
    except Exception as exc:
        return f"ERROR al lanzar el comando: {type(exc).__name__}: {exc}"

    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
        except Exception:
            proc.kill()
        stdout, stderr = proc.communicate()
        partial = _truncate((stdout or "") + (stderr or ""), 6000)
        return (
            f"ERROR: el comando excedió el timeout de {timeout}s y fue terminado.\n"
            f"Salida parcial:\n{partial or '(ninguna)'}"
        )

    parts = [f"exit_code: {proc.returncode}"]
    if stdout.strip():
        parts.append("stdout:\n" + stdout.strip())
    if stderr.strip():
        parts.append("stderr:\n" + stderr.strip())
    if not stdout.strip() and not stderr.strip():
        parts.append("(sin salida)")
    return _truncate("\n".join(parts))


def _run_python(args: dict, ctx: ToolContext) -> str:
    code = str(args.get("code", "")).strip()
    if not code:
        return "ERROR: el código está vacío."
    timeout = _as_int(args.get("timeout"), 60, 1, 600)

    risky = re.search(
        r"rmtree|os\.remove|os\.unlink|os\.system|os\.popen|subprocess|shutil\.move|"
        r"\.unlink\(|/etc/|/boot/|/usr/|shutdown|reboot",
        code,
    )
    if risky:
        approved = ctx.ask(
            "El código Python contiene operaciones potencialmente destructivas "
            f"({risky.group(0)!r}):\n\n{code[:900]}\n\n¿Ejecutarlo?"
        )
        if not approved:
            return "El usuario RECHAZÓ ejecutar este código Python. Propón una alternativa segura."

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", suffix=".py", encoding="utf-8", delete=False
        ) as tmp:
            tmp.write(code)
            tmp_path = tmp.name
        proc = subprocess.Popen(
            [sys.executable, tmp_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=security.child_env(),
            start_new_session=True,
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                proc.kill()
            stdout, stderr = proc.communicate()
            return f"ERROR: el código excedió {timeout}s.\n{_truncate((stdout or '') + (stderr or ''), 6000)}"
        parts = [f"exit_code: {proc.returncode}"]
        if stdout.strip():
            parts.append("stdout:\n" + stdout.strip())
        if stderr.strip():
            parts.append("stderr:\n" + stderr.strip())
        if not stdout.strip() and not stderr.strip():
            parts.append("(sin salida)")
        return _truncate("\n".join(parts))
    except Exception as exc:
        return f"ERROR ejecutando Python: {type(exc).__name__}: {exc}"
    finally:
        if tmp_path:
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except Exception:
                pass


# --------------------------------------------------------------------------- #
# Archivos
# --------------------------------------------------------------------------- #

def _read_file(args: dict, ctx: ToolContext) -> str:
    path = _resolve(str(args.get("path", "")))
    if not path.exists():
        return f"ERROR: no existe: {path}"
    if path.is_dir():
        return f"ERROR: es un directorio, usa list_dir: {path}"
    try:
        if path.stat().st_size > 10 * 1024 * 1024:
            return f"ERROR: archivo demasiado grande ({_human_size(path.stat().st_size)}). Usa run_shell con head/tail."
        raw = path.read_bytes()
        if b"\x00" in raw[:4096]:
            return f"ERROR: parece un archivo binario ({_human_size(len(raw))}): {path}"
        text = raw.decode("utf-8", errors="replace")
    except Exception as exc:
        return f"ERROR leyendo {path}: {type(exc).__name__}: {exc}"

    lines = text.splitlines()
    start = _as_int(args.get("start_line"), 1, 1, max(1, len(lines)))
    max_lines = _as_int(args.get("max_lines"), 400, 1, 2000)
    selected = lines[start - 1 : start - 1 + max_lines]
    width = len(str(start + len(selected)))
    numbered = "\n".join(
        f"{start + i:>{width}} │ {line[:2000]}" for i, line in enumerate(selected)
    )
    header = f"{path}  ({len(lines)} líneas, mostrando {start}-{start + len(selected) - 1})\n"
    return _truncate(header + numbered)


def _write_file(args: dict, ctx: ToolContext) -> str:
    path = _resolve(str(args.get("path", "")))
    content = args.get("content", "")
    if not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False, indent=2)
    if not str(args.get("path", "")).strip():
        return "ERROR: falta el parámetro path."

    from .config import ENV_PATH

    protected = path == ENV_PATH or any(
        str(path) == prefix or str(path).startswith(prefix + os.sep)
        for prefix in ("/etc", "/boot", "/usr", "/bin", "/sbin", "/lib")
    )
    if protected:
        approved = ctx.ask(f"Vas a escribir en una ruta protegida:\n\n  {path}\n\n¿Continuar?")
        if not approved:
            return "El usuario RECHAZÓ escribir en esa ruta protegida."

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    except Exception as exc:
        return f"ERROR escribiendo {path}: {type(exc).__name__}: {exc}"
    return f"OK: escribí {len(content)} caracteres en {path}"


def _list_dir(args: dict, ctx: ToolContext) -> str:
    raw = str(args.get("path", "") or ".").strip()
    path = _resolve(raw) if raw else Path.cwd()
    if not path.exists():
        return f"ERROR: no existe: {path}"
    if not path.is_dir():
        return f"ERROR: no es un directorio: {path}"
    show_hidden = bool(args.get("show_hidden", False))

    entries: list[tuple[str, str]] = []
    try:
        for entry in path.iterdir():
            if not show_hidden and entry.name.startswith("."):
                continue
            try:
                if entry.is_symlink():
                    target = os.readlink(entry)
                    entries.append((entry.name, f"enlace -> {target}"))
                elif entry.is_dir():
                    entries.append((entry.name + "/", "dir"))
                else:
                    size = entry.stat().st_size
                    entries.append((entry.name, _human_size(size)))
            except OSError:
                entries.append((entry.name, "?"))
    except PermissionError:
        return f"ERROR: sin permisos para listar {path}"

    entries.sort(key=lambda e: (not e[1].startswith("dir") and not e[1].startswith("enlace"), e[0].lower()))
    lines = [f"{name}  ({meta})" for name, meta in entries[:300]]
    extra = "" if len(entries) <= 300 else f"\n… y {len(entries) - 300} entradas más"
    return f"{path}  ({len(entries)} entradas)\n" + "\n".join(lines) + extra


def _find_files(args: dict, ctx: ToolContext) -> str:
    pattern = str(args.get("pattern", "")).strip() or "*"
    base = _resolve(str(args.get("path", "") or "."))
    content = str(args.get("content", "") or "").strip()
    if not base.exists():
        return f"ERROR: no existe: {base}"

    if content:
        cmd = [
            "grep", "-rIn", "--binary-files=without-match",
            "--exclude-dir=.git", "--exclude-dir=node_modules",
            "--exclude-dir=__pycache__", "--exclude-dir=.venv",
            "--exclude-dir=venv", "-E", "--", content, str(base),
        ]
        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=30, errors="replace",
                env=security.child_env(),
            )
        except Exception as exc:
            return f"ERROR buscando contenido: {type(exc).__name__}: {exc}"
        if proc.returncode == 1:
            return "Sin coincidencias de contenido."
        out = proc.stdout.strip()
        if not out:
            return f"ERROR de grep: {proc.stderr.strip() or 'sin resultados'}"
        lines = out.splitlines()
        return _truncate("\n".join(lines[:150]) + (f"\n… y {len(lines) - 150} líneas más" if len(lines) > 150 else ""))

    skip = {".git", "node_modules", "__pycache__", ".venv", "venv", ".cache", "venv"}
    found: list[str] = []
    try:
        for item in base.rglob(pattern):
            if any(part in skip for part in item.parts):
                continue
            found.append(str(item.relative_to(base)))
            if len(found) >= 200:
                break
    except Exception as exc:
        return f"ERROR buscando archivos: {type(exc).__name__}: {exc}"
    if not found:
        return f"Sin archivos que coincidan con {pattern!r} en {base}"
    extra = "" if len(found) < 200 else "\n… (límite de 200 alcanzado)"
    return f"{len(found)} coincidencias en {base}:\n" + "\n".join(found) + extra


# --------------------------------------------------------------------------- #
# Web
# --------------------------------------------------------------------------- #

class _HTMLText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "noscript", "svg", "template"):
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        if tag in ("p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "section", "article"):
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript", "svg", "template"):
            self._skip = max(0, self._skip - 1)
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)


def _html_to_text(raw: str) -> tuple[str, str]:
    parser = _HTMLText()
    try:
        parser.feed(raw)
        parser.close()
    except Exception:
        pass
    text = "".join(parser.parts)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return " ".join(parser.title.split()), text.strip()


def _clean_html(fragment: str) -> str:
    text = re.sub(r"<[^>]+>", "", fragment)
    return " ".join(html.unescape(text).split())


def _decode_ddg_url(url: str) -> str:
    if url.startswith("//"):
        url = "https:" + url
    try:
        from urllib.parse import parse_qs, urlparse

        qs = parse_qs(urlparse(url).query)
        if "uddg" in qs and qs["uddg"]:
            return qs["uddg"][0]
    except Exception:
        pass
    return url


_SEARCH_CACHE: dict[str, tuple[float, str, list[tuple[str, str, str]]]] = {}
_LAST_YAHOO_CALL = 0.0


def _looks_spanish(query: str) -> bool:
    if re.search(r"[áéíóúüñ¿¡]", query, re.IGNORECASE):
        return True
    words = set(re.findall(r"[a-záéíóúüñ]+", query.lower()))
    common = {
        "el", "la", "los", "las", "de", "del", "en", "que", "qué", "como", "cómo",
        "mejor", "mejores", "hoy", "precio", "noticias", "cerca", "donde", "dónde",
        "por", "para", "con", "una", "un", "mi", "tu", "su", "es", "son", "está",
        "esta", "nuevo", "nuevas", "guía", "tutorial", "opiniones", "comprar",
    }
    return bool(words & common)


def _yahoo_search(query: str, limit: int, headers: dict) -> list[tuple[str, str, str]]:
    global _LAST_YAHOO_CALL
    wait = 1.2 - (time.time() - _LAST_YAHOO_CALL)
    if wait > 0:
        time.sleep(wait)
    resp = requests.get(
        "https://search.yahoo.com/search",
        params={"p": query},
        headers=headers,
        timeout=15,
    )
    _LAST_YAHOO_CALL = time.time()
    resp.raise_for_status()

    results: list[tuple[str, str, str]] = []
    blocks = re.split(r'<div class="dd [^"]*algo', resp.text)[1:]
    for block in blocks:
        anchor = re.search(r'<a[^>]+href="([^"]+)"', block)
        h3 = re.search(r"<h3[^>]*>(.*?)</h3>", block, re.DOTALL)
        if not anchor or not h3:
            continue
        url = html.unescape(anchor.group(1))
        ru = re.search(r"[?&/]RU=([^/&]+)", url)
        if ru:
            from urllib.parse import unquote

            url = unquote(ru.group(1))
        title = _clean_html(h3.group(1))
        snippet_match = re.search(r"<p[^>]*>(.*?)</p>", block, re.DOTALL)
        snippet = _clean_html(snippet_match.group(1)) if snippet_match else ""
        if title and url.startswith("http"):
            results.append((title, url, snippet))
        if len(results) >= limit:
            break
    return results


def _bing_rss(query: str, limit: int, headers: dict, market: str) -> list[tuple[str, str, str]]:
    resp = requests.get(
        "https://www.bing.com/search",
        params={"q": query, "format": "rss", "mkt": market, "count": max(limit, 10)},
        headers=headers,
        timeout=15,
    )
    resp.raise_for_status()
    results: list[tuple[str, str, str]] = []
    for item in re.findall(r"<item>(.*?)</item>", resp.text, re.DOTALL):
        title_match = re.search(r"<title>(.*?)</title>", item, re.DOTALL)
        link_match = re.search(r"<link>(.*?)</link>", item, re.DOTALL)
        desc_match = re.search(r"<description>(.*?)</description>", item, re.DOTALL)
        if not title_match or not link_match:
            continue
        title = _clean_html(html.unescape(title_match.group(1)))
        url = html.unescape(link_match.group(1)).strip()
        snippet = _clean_html(html.unescape(desc_match.group(1))) if desc_match else ""
        if title and url.startswith("http"):
            results.append((title, url, snippet))
        if len(results) >= limit:
            break
    return results


def _ddg_search(query: str, limit: int, headers: dict) -> list[tuple[str, str, str]]:
    results: list[tuple[str, str, str]] = []
    resp = requests.get(
        "https://html.duckduckgo.com/html/",
        params={"q": query, "kl": "es-es"},
        headers=headers,
        timeout=15,
    )
    if resp.status_code == 200:
        html_text = resp.text
        anchors = []
        for match in re.finditer(
            r'<a([^>]*class="[^"]*result__a[^"]*"[^>]*)>(.*?)</a>',
            html_text,
            re.DOTALL,
        ):
            attrs = match.group(1)
            href_match = re.search(r'href="([^"]+)"', attrs)
            if href_match:
                anchors.append(
                    (_decode_ddg_url(html.unescape(href_match.group(1))), _clean_html(match.group(2)))
                )
        snippets = [
            _clean_html(m.group(1))
            for m in re.finditer(
                r'<a[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</a>',
                html_text,
                re.DOTALL,
            )
        ]
        for i, (url, title) in enumerate(anchors):
            snippet = snippets[i] if i < len(snippets) else ""
            if title:
                results.append((title, url, snippet))
            if len(results) >= limit:
                break
    return results


def _web_search(args: dict, ctx: ToolContext) -> str:
    query = str(args.get("query", "")).strip()
    if not query:
        return "ERROR: falta la consulta."
    limit = _as_int(args.get("limit"), 6, 1, 10)
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "es-ES,es;q=0.9,en;q=0.8"}

    cache_key = query.lower()
    cached = _SEARCH_CACHE.get(cache_key)
    if cached and time.time() - cached[0] < 600:
        source, results = cached[1], cached[2]
    else:
        results, source = [], "Yahoo"
        try:
            results = _yahoo_search(query, limit, headers)
        except requests.RequestException:
            results = []

        if not results:
            source = "Bing"
            markets = ("es-ES", "en-US") if _looks_spanish(query) else ("en-US", "es-ES")
            for market in markets:
                try:
                    results = _bing_rss(query, limit, headers, market)
                except requests.RequestException:
                    results = []
                if results:
                    break

        if not results:
            source = "DuckDuckGo"
            try:
                results = _ddg_search(query, limit, headers)
            except requests.RequestException:
                results = []

        if results:
            _SEARCH_CACHE[cache_key] = (time.time(), source, results)
            if len(_SEARCH_CACHE) > 60:
                oldest = sorted(_SEARCH_CACHE.items(), key=lambda kv: kv[1][0])[:20]
                for key, _ in oldest:
                    _SEARCH_CACHE.pop(key, None)

    if not results:
        return (
            "ERROR: no obtuve resultados de búsqueda (Yahoo, Bing y DuckDuckGo fallaron). "
            "Alternativa: usa fetch_url con una URL concreta o busca desde el navegador con open_path."
        )

    lines = [f"Resultados para: {query}  (fuente: {source})"]
    for i, (title, url, snippet) in enumerate(results[:limit], 1):
        lines.append(f"{i}. {title}\n   {url}\n   {snippet[:400]}")
    return _truncate("\n".join(lines))


def _public_request(
    url: str,
    *,
    headers: dict,
    timeout: int,
    stream: bool = False,
):
    """GET solo a destinos públicos, validando cada salto de redirección."""
    current = url
    for _ in range(4):
        ok, reason = security.validate_public_url(current)
        if not ok:
            raise ValueError(reason)
        resp = requests.get(
            current,
            headers=headers,
            timeout=timeout,
            allow_redirects=False,
            stream=stream,
        )
        if resp.status_code in (301, 302, 303, 307, 308):
            location = resp.headers.get("Location")
            resp.close()
            if not location:
                raise ValueError("redirección sin destino")
            current = urljoin(current, location)
            continue
        return resp, current
    raise ValueError("demasiadas redirecciones")


def _read_limited(resp, limit: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    for chunk in resp.iter_content(chunk_size=65536):
        if not chunk:
            continue
        total += len(chunk)
        if total > limit:
            raise ValueError("respuesta demasiado grande")
        chunks.append(chunk)
    return b"".join(chunks)


def _fetch_url(args: dict, ctx: ToolContext) -> str:
    url = str(args.get("url", "")).strip()
    max_chars = _as_int(args.get("max_chars"), 15000, 500, 50000)
    if not re.match(r"^https?://", url, re.IGNORECASE):
        return "ERROR: la URL debe empezar con http:// o https://"
    try:
        resp, final_url = _public_request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "es-ES,es;q=0.9,en;q=0.8"},
            timeout=25,
            stream=True,
        )
    except ValueError as exc:
        return f"ERROR: URL no permitida: {security.redact(str(exc))}"
    except requests.RequestException as exc:
        return f"ERROR descargando {security.redact(url)}: {type(exc).__name__}: {security.redact(exc)}"
    try:
        if resp.status_code >= 400:
            return f"ERROR: HTTP {resp.status_code} al pedir {security.redact(final_url)}"
        content_type = resp.headers.get("content-type", "").lower()
        try:
            raw = _read_limited(resp, 2 * 1024 * 1024)
        except ValueError:
            return "ERROR: la respuesta supera el límite de 2 MB."
    finally:
        resp.close()
    if "html" in content_type or "xml" in content_type:
        title, text = _html_to_text(raw.decode("utf-8", "replace"))
        body = f"{title}\n\n{text}" if title else text
    elif any(k in content_type for k in ("text", "json", "javascript")):
        body = raw.decode("utf-8", "replace")
    else:
        return (
            f"ERROR: contenido no textual ({content_type or 'desconocido'}, "
            f"{len(raw)} bytes). Usa download_file si quieres guardarlo."
        )
    return _truncate(f"URL: {security.redact(final_url)}\n\n{body}", max_chars)


def _download_file(args: dict, ctx: ToolContext) -> str:
    url = str(args.get("url", "")).strip()
    if not re.match(r"^https?://", url, re.IGNORECASE):
        return "ERROR: la URL debe empezar con http:// o https://"
    path = _resolve(str(args.get("path", "")))
    if not str(args.get("path", "")).strip():
        return "ERROR: falta el parámetro path."
    if path.exists():
        approved = ctx.ask(f"El archivo ya existe y se sobrescribirá:\n\n  {path}\n\n¿Continuar?")
        if not approved:
            return "El usuario RECHAZÓ sobrescribir el archivo."
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".part")
    max_bytes = 64 * 1024 * 1024
    try:
        resp, final_url = _public_request(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=60,
            stream=True,
        )
        with resp:
            if resp.status_code >= 400:
                return f"ERROR: HTTP {resp.status_code} al descargar {security.redact(final_url)}"
            declared = resp.headers.get("Content-Length")
            if declared and declared.isdigit() and int(declared) > max_bytes:
                return "ERROR: el archivo supera el límite de 64 MB."
            total = 0
            with open(tmp_path, "wb") as handle:
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError("el archivo supera el límite de 64 MB")
                    handle.write(chunk)
        os.replace(tmp_path, path)
    except ValueError as exc:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass
        return f"ERROR: URL no permitida: {security.redact(str(exc))}"
    except Exception as exc:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass
        return f"ERROR descargando {security.redact(url)}: {type(exc).__name__}: {security.redact(exc)}"
    size = path.stat().st_size if path.exists() else 0
    return f"OK: descargué {_human_size(size)} en {path}"


# --------------------------------------------------------------------------- #
# Sistema
# --------------------------------------------------------------------------- #

def _read_first(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except Exception:
        return ""


def _info_system(args: dict, ctx: ToolContext) -> str:
    import platform

    lines = [
        f"fecha: {datetime.now().astimezone().strftime('%A %d/%m/%Y %H:%M:%S %Z')}",
        f"usuario: {os.environ.get('USER', '?')}",
        f"hostname: {socket.gethostname()}",
        f"sistema: {platform.platform()}",
        f"distro: {_read_first('/etc/os-release').splitlines()[0] if _read_first('/etc/os-release') else '?'}",
        f"python: {sys.version.split()[0]}",
        f"cwd: {Path.cwd()}",
        f"shell: {os.environ.get('SHELL', '?')}",
        f"display: {os.environ.get('WAYLAND_DISPLAY') or os.environ.get('DISPLAY') or 'sin GUI'}",
        f"dir home: {Path.home()}",
    ]
    try:
        lines.append(f"cpu: {os.cpu_count()} núcleos, carga {os.getloadavg()}")
    except Exception:
        pass
    try:
        meminfo = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, rest = line.partition(":")
            meminfo[key] = int(rest.strip().split()[0])
        total = meminfo.get("MemTotal", 0)
        available = meminfo.get("MemAvailable", 0)
        lines.append(f"ram: {_human_size((total - available) * 1024)} usada de {_human_size(total * 1024)}")
    except Exception:
        pass
    try:
        usage = shutil.disk_usage(str(Path.home()))
        lines.append(
            f"disco home: {_human_size(usage.used)} usados de {_human_size(usage.total)} "
            f"({_human_size(usage.free)} libres)"
        )
    except Exception:
        pass
    try:
        uptime_seconds = float(Path("/proc/uptime").read_text().split()[0])
        lines.append(f"uptime: {uptime_seconds / 3600:.1f} horas")
    except Exception:
        pass
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Memoria y tareas
# --------------------------------------------------------------------------- #

def _remember(args: dict, ctx: ToolContext) -> str:
    key = str(args.get("key", "")).strip()
    value = str(args.get("value", "")).strip()
    if not key or not value:
        return "ERROR: necesito key y value."
    ctx.memory.remember(key, value)
    return f"OK: recordado '{key}'."


def _recall(args: dict, ctx: ToolContext) -> str:
    query = str(args.get("query", "") or "").strip()
    rows = ctx.memory.recall(query)
    if not rows:
        return f"No encontré recuerdos para {query!r}." if query else "No hay recuerdos guardados."
    lines = [f"- {r['key']}: {r['value']}" for r in rows[:60]]
    return _truncate("\n".join(lines), 8000)


def _forget(args: dict, ctx: ToolContext) -> str:
    key = str(args.get("key", "")).strip()
    if not key:
        return "ERROR: falta la clave."
    return f"OK: olvidé '{key}'." if ctx.memory.forget(key) else f"No existe la clave {key!r}."


def _task_add(args: dict, ctx: ToolContext) -> str:
    title = str(args.get("title", "")).strip()
    if not title:
        return "ERROR: falta el título."
    task_id = ctx.memory.task_add(title)
    return f"OK: tarea #{task_id} creada: {title}"


def _task_list(args: dict, ctx: ToolContext) -> str:
    include_done = bool(args.get("include_done", True))
    rows = ctx.memory.task_list(include_done=include_done)
    if not rows:
        return "No hay tareas."
    lines = []
    for row in rows:
        mark = "x" if row["done"] else " "
        lines.append(f"[{mark}] #{row['id']} {row['title']}  ({row['created_at']})")
    return _truncate("\n".join(lines), 8000)


def _task_done(args: dict, ctx: ToolContext) -> str:
    task_id = _as_int(args.get("id"), 0, 0, 10**9)
    if not task_id:
        return "ERROR: falta el id."
    return f"OK: tarea #{task_id} completada." if ctx.memory.task_done(task_id) else f"No existe la tarea #{task_id}."


def _task_delete(args: dict, ctx: ToolContext) -> str:
    task_id = _as_int(args.get("id"), 0, 0, 10**9)
    if not task_id:
        return "ERROR: falta el id."
    return f"OK: tarea #{task_id} eliminada." if ctx.memory.task_delete(task_id) else f"No existe la tarea #{task_id}."


# --------------------------------------------------------------------------- #
# Voz, notificaciones, portapapeles, abrir cosas
# --------------------------------------------------------------------------- #

def _speak(args: dict, ctx: ToolContext) -> str:
    text = str(args.get("text", "")).strip()
    if not text:
        return "ERROR: falta el texto."
    if not voice.available():
        return "ERROR: no hay espeak-ng/espeak instalado."
    lang = getattr(ctx.config, "language", None)
    return "OK: reproduciendo por voz." if voice.speak(text, language=lang) else "ERROR: no pude reproducir el audio."


def _notify(args: dict, ctx: ToolContext) -> str:
    title = str(args.get("title", "Ava")).strip() or "Ava"
    message = str(args.get("message", "")).strip()
    if not message:
        return "ERROR: falta el mensaje."
    if not shutil.which("notify-send"):
        return "ERROR: notify-send no está instalado."
    try:
        proc = subprocess.run(
            ["notify-send", "-a", "Ava", title, message],
            capture_output=True,
            text=True,
            timeout=10,
            env=security.child_env(),
        )
    except Exception as exc:
        return f"ERROR: {type(exc).__name__}: {exc}"
    if proc.returncode != 0:
        return f"ERROR: notify-send falló: {proc.stderr.strip() or proc.returncode}"
    return "OK: notificación enviada."


def _clipboard_get(args: dict, ctx: ToolContext) -> str:
    if not shutil.which("xclip"):
        return "ERROR: xclip no está instalado."
    try:
        proc = subprocess.run(
            ["xclip", "-selection", "clipboard", "-o"],
            capture_output=True,
            text=True,
            timeout=5,
            env=security.child_env(),
        )
    except Exception as exc:
        return f"ERROR: {type(exc).__name__}: {exc}"
    if proc.returncode != 0:
        return f"ERROR: xclip falló: {proc.stderr.strip() or proc.returncode}"
    return _truncate(proc.stdout, 10000)


def _clipboard_set(args: dict, ctx: ToolContext) -> str:
    text = str(args.get("text", ""))
    if not text:
        return "ERROR: falta el texto."
    if not shutil.which("xclip"):
        return "ERROR: xclip no está instalado."
    try:
        proc = subprocess.run(
            ["xclip", "-selection", "clipboard"],
            input=text,
            text=True,
            timeout=5,
            capture_output=True,
            env=security.child_env(),
        )
    except Exception as exc:
        return f"ERROR: {type(exc).__name__}: {exc}"
    if proc.returncode != 0:
        return f"ERROR: xclip falló: {proc.stderr.strip() or proc.returncode}"
    return f"OK: copié {len(text)} caracteres al portapapeles."


def _open_path(args: dict, ctx: ToolContext) -> str:
    target = str(args.get("target", "")).strip()
    if not target:
        return "ERROR: falta target (ruta o URL)."
    if re.match(r"^https?://", target, re.IGNORECASE):
        resolved = target
    else:
        path = _resolve(target)
        if not path.exists():
            return f"ERROR: no existe: {path}"
        resolved = str(path)
    if not shutil.which("xdg-open"):
        return "ERROR: xdg-open no está instalado."
    try:
        subprocess.Popen(
            ["xdg-open", resolved],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=security.child_env(),
            start_new_session=True,
        )
    except Exception as exc:
        return f"ERROR: {type(exc).__name__}: {exc}"
    return f"OK: abriendo {resolved}"


# --------------------------------------------------------------------------- #
# Registro de herramientas
# --------------------------------------------------------------------------- #

def build_tools() -> list[Tool]:
    return [
        Tool(
            "run_shell",
            "Ejecuta un comando en bash en esta máquina Linux. Úsala para casi cualquier tarea de sistema, "
            "instalar paquetes, gestionar archivos, git, procesos, etc. Devuelve exit_code, stdout y stderr. "
            "Los comandos destructivos requieren confirmación del usuario.",
            _obj(
                command=_str("Comando bash a ejecutar."),
                timeout=_int("Timeout en segundos (1-600).", 60, minimum=1, maximum=600),
                cwd=_str("Directorio de trabajo opcional."),
                _required=["command"],
            ),
            _run_shell,
        ),
        Tool(
            "read_file",
            "Lee un archivo de texto y lo devuelve con números de línea. Útil para inspeccionar código o documentos.",
            _obj(
                path=_str("Ruta del archivo (absoluta o relativa al cwd)."),
                start_line=_int("Primera línea a mostrar (1-based).", 1, minimum=1),
                max_lines=_int("Máximo de líneas a devolver.", 400, minimum=1, maximum=2000),
                _required=["path"],
            ),
            _read_file,
        ),
        Tool(
            "write_file",
            "Crea o sobrescribe un archivo de texto, creando los directorios necesarios. "
            "Úsala para generar código, informes, notas, scripts, etc.",
            _obj(
                path=_str("Ruta del archivo."),
                content=_str("Contenido completo del archivo."),
                _required=["path", "content"],
            ),
            _write_file,
        ),
        Tool(
            "list_dir",
            "Lista el contenido de un directorio con tipos y tamaños.",
            _obj(
                path=_str("Ruta del directorio.", default="."),
                show_hidden=_bool("Incluir archivos ocultos.", False),
            ),
            _list_dir,
        ),
        Tool(
            "find_files",
            "Busca archivos por patrón glob (ej. *.py) y, opcionalmente, busca texto/regex dentro de ellos.",
            _obj(
                pattern=_str("Patrón glob de nombres, ej. '*.md'.", default="*"),
                path=_str("Directorio base donde buscar.", default="."),
                content=_str("Regex opcional para buscar dentro del contenido."),
            ),
            _find_files,
        ),
        Tool(
            "web_search",
            "Busca en internet (DuckDuckGo) y devuelve títulos, URLs y fragmentos. "
            "Úsala para información actual, noticias, precios, documentación, etc.",
            _obj(
                query=_str("Consulta de búsqueda."),
                limit=_int("Número de resultados (1-10).", 6, minimum=1, maximum=10),
                _required=["query"],
            ),
            _web_search,
        ),
        Tool(
            "fetch_url",
            "Descarga una URL y devuelve su texto limpio (HTML convertido a texto, JSON o texto plano). "
            "Úsala para leer una página concreta, documentación o APIs.",
            _obj(
                url=_str("URL http(s) a leer."),
                max_chars=_int("Máximo de caracteres a devolver.", 15000, minimum=500, maximum=50000),
                _required=["url"],
            ),
            _fetch_url,
        ),
        Tool(
            "download_file",
            "Descarga un archivo de internet y lo guarda en disco.",
            _obj(
                url=_str("URL http(s) del archivo."),
                path=_str("Ruta local de destino."),
                _required=["url", "path"],
            ),
            _download_file,
        ),
        Tool(
            "info_system",
            "Devuelve información del sistema: fecha, usuario, OS, CPU, RAM, disco, uptime, display.",
            _obj(),
            _info_system,
        ),
        Tool(
            "run_python",
            "Ejecuta código Python 3 en un proceso aparte y devuelve la salida. "
            "Ideal para cálculos, procesar datos o probar snippets.",
            _obj(
                code=_str("Código Python a ejecutar."),
                timeout=_int("Timeout en segundos (1-600).", 60, minimum=1, maximum=600),
                _required=["code"],
            ),
            _run_python,
        ),
        Tool(
            "remember",
            "Guarda un dato en la memoria permanente (sobrevive entre sesiones). "
            "Úsala para preferencias, datos personales, decisiones o hechos útiles.",
            _obj(
                key=_str("Clave corta y única, ej. 'ciudad' o 'proyecto_actual'."),
                value=_str("Valor a recordar."),
                _required=["key", "value"],
            ),
            _remember,
        ),
        Tool(
            "recall",
            "Busca en la memoria permanente por clave o contenido. Sin consulta, lista todos los recuerdos.",
            _obj(query=_str("Texto a buscar (opcional).")),
            _recall,
        ),
        Tool(
            "forget",
            "Elimina un recuerdo permanente por su clave exacta.",
            _obj(key=_str("Clave del recuerdo a borrar."), _required=["key"]),
            _forget,
        ),
        Tool(
            "task_add",
            "Añade una tarea a la lista de pendientes.",
            _obj(title=_str("Descripción de la tarea."), _required=["title"]),
            _task_add,
        ),
        Tool(
            "task_list",
            "Lista las tareas y su estado.",
            _obj(include_done=_bool("Incluir tareas completadas.", True)),
            _task_list,
        ),
        Tool(
            "task_done",
            "Marca una tarea como completada.",
            _obj(id=_int("ID de la tarea."), _required=["id"]),
            _task_done,
        ),
        Tool(
            "task_delete",
            "Elimina una tarea por su ID.",
            _obj(id=_int("ID de la tarea."), _required=["id"]),
            _task_delete,
        ),
        Tool(
            "speak",
            "Hace que Ava hable en voz alta usando el sintetizador del sistema.",
            _obj(text=_str("Texto a decir."), _required=["text"]),
            _speak,
        ),
        Tool(
            "notify",
            "Muestra una notificación de escritorio.",
            _obj(
                title=_str("Título de la notificación."),
                message=_str("Cuerpo del mensaje."),
                _required=["message"],
            ),
            _notify,
        ),
        Tool(
            "clipboard_get",
            "Lee el contenido actual del portapapeles.",
            _obj(),
            _clipboard_get,
        ),
        Tool(
            "clipboard_set",
            "Copia texto al portapapeles del sistema.",
            _obj(text=_str("Texto a copiar."), _required=["text"]),
            _clipboard_set,
        ),
        Tool(
            "open_path",
            "Abre una URL, archivo o carpeta con la aplicación predeterminada del escritorio.",
            _obj(target=_str("Ruta local o URL a abrir."), _required=["target"]),
            _open_path,
        ),
    ]
