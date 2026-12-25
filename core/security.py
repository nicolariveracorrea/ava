"""Escudo de seguridad de Ava contra robo de credenciales y abuso local.

Reúne utilidades sin dependencias externas: redacción de secretos, permisos
privados, limpieza de entorno para subprocesos, validación de Host/Origin,
protección SSRF, cabeceras de seguridad, rate limiting y auditoría.
"""

from __future__ import annotations

import ipaddress
import os
import re
import secrets
import socket
import stat
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit

REDACTED = "••••••••"

_SECRET_VALUES: set[str] = set()
_SECRET_LOCK = threading.Lock()

_PATTERNS = (
    (re.compile(r"(?i)\b(nvapi-[A-Za-z0-9_-]{8,})\b"), False),
    (re.compile(r"(?i)\b(sk-[A-Za-z0-9_-]{16,})\b"), False),
    (re.compile(r"(?i)\b(Bearer\s+)([A-Za-z0-9._~+/=-]{8,})"), True),
    (
        re.compile(
            r"(?im)^(\s*[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)"
            r"[A-Z0-9_]*\s*=\s*)(.+)$"
        ),
        True,
    ),
    (
        re.compile(
            r"(?i)([?&](?:api[_-]?key|access[_-]?token|token|key|secret|password)=)([^&\s#]+)"
        ),
        True,
    ),
)

_SECRET_ENV_NAME = re.compile(
    r"(?i)(?:^|_)(?:API_?KEY|KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIALS?|AUTHORIZATION|COOKIES?)(?:_|$)"
)

SUPPORT_ORIGINS = {"https://nicolariveracorrea.github.io"}
SUPPORT_LOCAL_ORIGIN = re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$")

_TRUE_VALUES = {"1", "true", "yes", "on", "sí", "si"}


# ------------------------------------------------------------------ secretos


def register_secret(value: str | None) -> None:
    """Registra un secreto para que sea redactado en logs y respuestas."""
    if not value:
        return
    secret = str(value)
    if len(secret) < 6:
        return
    with _SECRET_LOCK:
        _SECRET_VALUES.add(secret)


def _registered_secrets() -> list[str]:
    with _SECRET_LOCK:
        return sorted(_SECRET_VALUES, key=len, reverse=True)


def redact(text) -> str:
    """Reemplaza secretos conocidos y patrones de credenciales por un marcador."""
    value = str(text)
    for secret in _registered_secrets():
        if secret in value:
            value = value.replace(secret, REDACTED)
    for pattern, has_prefix in _PATTERNS:
        if has_prefix:
            value = pattern.sub(lambda match: match.group(1) + REDACTED, value)
        else:
            value = pattern.sub(REDACTED, value)
    return value


def child_env(base: dict[str, str] | None = None) -> dict[str, str]:
    """Entorno seguro para subprocesos: elimina variables con credenciales."""
    source = os.environ if base is None else base
    clean: dict[str, str] = {}
    for key, value in source.items():
        if _SECRET_ENV_NAME.search(key):
            continue
        clean[key] = value
    return clean


# ------------------------------------------------------------------ permisos


def secure_private_file(path: Path, mode: int = 0o600) -> bool:
    """Aplica permisos privados a un archivo regular; nunca sigue symlinks."""
    try:
        info = path.lstat()
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        return False
    if stat.S_IMODE(info.st_mode) == mode:
        return True
    try:
        os.chmod(path, mode)
        return True
    except OSError:
        return False


def secure_private_dir(path: Path, mode: int = 0o700) -> bool:
    """Crea/ajusta un directorio privado; nunca sigue symlinks."""
    try:
        if path.is_symlink():
            return False
        path.mkdir(mode=mode, parents=True, exist_ok=True)
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode):
            return False
        if stat.S_IMODE(info.st_mode) == mode:
            return True
        os.chmod(path, mode)
        return True
    except OSError:
        return False


def harden_runtime(
    *,
    data_dir: Path,
    env_path: Path | None = None,
    db_path: Path | None = None,
    settings_path: Path | None = None,
    upload_dir: Path | None = None,
) -> list[str]:
    """Endurece permisos del proceso y de los archivos sensibles al arrancar."""
    warnings: list[str] = []
    try:
        os.umask(0o077)
    except OSError:
        warnings.append("No pude ajustar el umask del proceso.")
    if env_path is not None and env_path.exists():
        if env_path.is_symlink():
            warnings.append(".env es un enlace simbólico; no se modificaron sus permisos.")
        elif not secure_private_file(env_path, 0o600):
            warnings.append("No pude restringir los permisos de .env a 600.")
    if not secure_private_dir(data_dir, 0o700):
        warnings.append(f"No pude restringir los permisos de {data_dir} a 700.")
    candidates: list[Path] = []
    if db_path is not None:
        candidates.extend(
            [
                db_path,
                db_path.with_name(db_path.name + "-wal"),
                db_path.with_name(db_path.name + "-shm"),
            ]
        )
    if settings_path is not None:
        candidates.append(settings_path)
    for candidate in candidates:
        if candidate.exists() and not secure_private_file(candidate, 0o600):
            warnings.append(f"No pude restringir los permisos de {candidate.name} a 600.")
    for extra_dir, limit in ((upload_dir, 1000), (data_dir / "voice_cache", 2000)):
        if extra_dir is None or not extra_dir.exists():
            continue
        if not secure_private_dir(extra_dir, 0o700):
            warnings.append(f"No pude restringir el directorio {extra_dir.name}.")
            continue
        try:
            entries = list(extra_dir.iterdir())
        except OSError:
            continue
        for entry in entries[:limit]:
            if entry.is_file() and not entry.is_symlink():
                secure_private_file(entry, 0o600)
    return warnings


# ------------------------------------------------------------------ red / origen


def _parse_host_header(value: str) -> tuple[str, int | None] | None:
    raw = (value or "").strip().lower()
    if not raw or len(raw) > 255:
        return None
    if raw.startswith("["):
        end = raw.find("]")
        if end < 0:
            return None
        host = raw[1:end]
        rest = raw[end + 1 :]
        port_text = ""
        if rest:
            if not rest.startswith(":"):
                return None
            port_text = rest[1:]
    else:
        if raw.count(":") > 1:
            return None
        if ":" in raw:
            host, port_text = raw.rsplit(":", 1)
        else:
            host, port_text = raw, ""
    if not host or any(ch in host for ch in "/\\@ \t\r\n"):
        return None
    port: int | None = None
    if port_text:
        if not port_text.isdigit():
            return None
        port = int(port_text)
        if not (1 <= port <= 65535):
            return None
    return host.rstrip("."), port


def is_loopback_host(host: str) -> bool:
    value = (host or "").strip().strip("[]").lower()
    if not value:
        return False
    if value in ("localhost", "localhost.localdomain"):
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def remote_access_allowed() -> bool:
    return (os.environ.get("AVA_ALLOW_REMOTE") or "").strip().lower() in _TRUE_VALUES


def configured_hosts() -> set[str]:
    raw = os.environ.get("AVA_ALLOWED_HOSTS", "")
    return {item.strip().lower().rstrip(".") for item in raw.split(",") if item.strip()}


def host_allowed(host_header: str, bind_host: str = "127.0.0.1") -> bool:
    """Verifica Host contra DNS rebinding y accesos no autorizados."""
    parsed = _parse_host_header(host_header)
    if parsed is None:
        return False
    host, _port = parsed
    if host in ("localhost", "localhost.localdomain"):
        return True
    machine = socket.gethostname().lower().rstrip(".") or ""
    allowed_names = configured_hosts()
    if machine:
        allowed_names.update({machine, machine + ".local"})
    if host in allowed_names:
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    if ip.is_loopback:
        return True
    if ip.is_unspecified or ip.is_multicast:
        return False
    if not ip.is_global:
        # IP privada/LAN: solo tiene sentido si el servidor escucha fuera de loopback.
        return not is_loopback_host(bind_host)
    try:
        bind_ip = ipaddress.ip_address((bind_host or "").strip("[]"))
        if ip == bind_ip:
            return True
    except ValueError:
        pass
    return False


def same_origin(origin: str, host_header: str) -> bool:
    """Permite peticiones sin Origin (CLI/token) o con Origin del mismo servidor."""
    if not origin:
        return True
    parsed_origin = urlsplit(origin)
    if parsed_origin.scheme not in ("http", "https"):
        return False
    if not parsed_origin.hostname or parsed_origin.username or parsed_origin.password:
        return False
    parsed_host = _parse_host_header(host_header)
    if parsed_host is None:
        return False
    host, host_port = parsed_host
    if parsed_origin.hostname.lower().rstrip(".") != host:
        return False
    default_port = 443 if parsed_origin.scheme == "https" else 80
    origin_port = parsed_origin.port or default_port
    target_port = host_port if host_port is not None else default_port
    return origin_port == target_port


def support_origin_allowed(origin: str) -> bool:
    value = (origin or "").strip()
    if not value:
        return False
    return value in SUPPORT_ORIGINS or bool(SUPPORT_LOCAL_ORIGIN.match(value))


# ------------------------------------------------------------------ SSRF


def validate_public_url(url: str) -> tuple[bool, str]:
    """Solo permite http(s) con destino público; bloquea loopback/LAN/metadata."""
    if not isinstance(url, str):
        return False, "URL inválida."
    raw = url.strip()
    if not raw or len(raw) > 2048 or any(ord(ch) < 32 or ch in "\r\n\t" for ch in raw):
        return False, "URL inválida."
    try:
        parsed = urlsplit(raw)
    except ValueError:
        return False, "URL inválida."
    if parsed.scheme.lower() not in ("http", "https"):
        return False, "Solo se permiten URLs http/https."
    if parsed.username or parsed.password:
        return False, "La URL no puede incluir credenciales."
    host = (parsed.hostname or "").strip()
    if not host:
        return False, "La URL no tiene host."
    try:
        port = parsed.port
    except ValueError:
        return False, "Puerto inválido."
    effective_port = port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, effective_port, type=socket.SOCK_STREAM)
    except OSError:
        return False, "No pude resolver el dominio."
    if not infos:
        return False, "No pude resolver el dominio."
    for info in infos:
        address = str(info[4][0]).split("%")[0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False, "Dirección resuelta inválida."
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        if ip.is_multicast or not ip.is_global:
            return False, "La URL apunta a una dirección no pública."
    return True, ""


# ------------------------------------------------------------------ cabeceras


def new_nonce() -> str:
    return secrets.token_urlsafe(18)


def csp_policy(nonce: str | None = None) -> str:
    script = "'self' 'nonce-" + nonce + "'" if nonce else "'self'"
    return (
        f"default-src 'self'; script-src {script}; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; "
        "media-src 'self' blob:; worker-src 'self'; manifest-src 'self'; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    )


def response_headers(
    *, nonce: str | None = None, include_csp: bool = False, cross_origin: bool = False
) -> list[tuple[str, str]]:
    headers: list[tuple[str, str]] = [
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "DENY"),
        ("Referrer-Policy", "no-referrer"),
        (
            "Permissions-Policy",
            "accelerometer=(), autoplay=(self), camera=(), geolocation=(), gyroscope=(), "
            "magnetometer=(), microphone=(self), payment=(), usb=()",
        ),
        ("Cross-Origin-Opener-Policy", "same-origin"),
        ("X-Permitted-Cross-Domain-Policies", "none"),
        (
            "Cross-Origin-Resource-Policy",
            "cross-origin" if cross_origin else "same-origin",
        ),
    ]
    if include_csp:
        headers.append(("Content-Security-Policy", csp_policy(nonce)))
    return headers


# ------------------------------------------------------------------ rate limit


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window: float) -> tuple[bool, int]:
        now = time.monotonic()
        with self._lock:
            hits = self._hits.get(key)
            if hits is None:
                hits = deque()
                self._hits[key] = hits
            cutoff = now - window
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= limit:
                retry = max(1, int(window - (now - hits[0])) + 1)
                return False, retry
            hits.append(now)
            if len(self._hits) > 4096:
                stale = [k for k, v in self._hits.items() if not v]
                for stale_key in stale[:512]:
                    self._hits.pop(stale_key, None)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


RATE_LIMITER = RateLimiter()


def rate_limit(key: str, limit: int, window: float) -> tuple[bool, int]:
    return RATE_LIMITER.allow(key, limit, window)


# ------------------------------------------------------------------ auditoría


def _check(check_id: str, label: str, ok: bool, detail: str) -> dict:
    return {"id": check_id, "label": label, "ok": bool(ok), "detail": detail}


def _mode_private(info: os.stat_result, mask: int = 0o077) -> bool:
    return (stat.S_IMODE(info.st_mode) & mask) == 0


def audit(
    *,
    project_dir: Path,
    data_dir: Path,
    db_path: Path,
    env_path: Path,
    bind_host: str,
    base_url: str,
    token_required: bool = True,
    host_guard: bool = True,
    origin_guard: bool = True,
    csp_enabled: bool = True,
    rate_limits: bool = True,
    ssrf_guard: bool = True,
) -> dict:
    """Audita el estado real del escudo sin exponer secretos ni valores."""
    warnings: list[str] = []
    checks: list[dict] = []

    env_ok = True
    if env_path.is_symlink():
        env_ok = False
        detail = "es un enlace simbólico"
    elif env_path.exists():
        try:
            info = env_path.lstat()
            env_ok = stat.S_ISREG(info.st_mode) and _mode_private(info)
            detail = "permisos 600" if env_ok else "permisos demasiado abiertos"
        except OSError:
            env_ok = False
            detail = "no se pudo leer el estado"
    else:
        detail = "sin archivo .env local (se usa el entorno)"
    checks.append(_check("env_file", "Archivo .env privado", env_ok, detail))

    ignore_ok = False
    try:
        lines = (project_dir / ".gitignore").read_text(encoding="utf-8").splitlines()
        ignore_ok = any(line.strip() in (".env", "/.env") for line in lines)
    except OSError:
        pass
    checks.append(
        _check(
            "env_gitignore",
            ".env fuera de Git",
            ignore_ok,
            "ignorado en .gitignore" if ignore_ok else "falta .env en .gitignore",
        )
    )

    data_ok = False
    data_detail = "no existe"
    if data_dir.exists() and not data_dir.is_symlink():
        try:
            data_ok = _mode_private(data_dir.lstat())
            data_detail = "permisos 700" if data_ok else "permisos demasiado abiertos"
        except OSError:
            pass
    checks.append(_check("data_dir", "Directorio de datos privado", data_ok, data_detail))
    if not data_ok:
        warnings.append("Revisa los permisos de data/: deben ser 700.")

    db_ok = False
    if db_path.exists() and not db_path.is_symlink():
        try:
            db_ok = _mode_private(db_path.lstat())
        except OSError:
            pass
    checks.append(
        _check(
            "database",
            "Base de datos privada",
            db_ok,
            "permisos 600" if db_ok else "permisos demasiado abiertos",
        )
    )
    if not db_ok:
        warnings.append("Revisa los permisos de data/ava.db: deben ser 600.")

    upload_dir = data_dir / "uploads"
    upload_ok = True
    upload_detail = "sin archivos subidos"
    if upload_dir.exists() and not upload_dir.is_symlink():
        try:
            upload_ok = _mode_private(upload_dir.lstat())
            upload_detail = "permisos 700" if upload_ok else "permisos demasiado abiertos"
        except OSError:
            upload_ok = False
    checks.append(_check("uploads", "Subidas privadas", upload_ok, upload_detail))

    loopback = is_loopback_host(bind_host)
    remote = remote_access_allowed()
    if loopback:
        network_ok = True
        network_detail = "escucha solo en loopback"
    elif remote:
        network_ok = True
        network_detail = "expuesto en red con AVA_ALLOW_REMOTE=1"
        warnings.append("Ava está escuchando fuera de loopback; el acceso LAN está autorizado.")
    else:
        network_ok = False
        network_detail = "fuera de loopback sin autorización"
    checks.append(_check("network", "Acceso de red restringido", network_ok, network_detail))

    parsed_base = urlsplit(base_url or "")
    api_ok = parsed_base.scheme == "https" or (
        parsed_base.scheme == "http" and is_loopback_host(parsed_base.hostname or "")
    )
    checks.append(
        _check(
            "https_api",
            "API de IA por HTTPS",
            api_ok,
            "HTTPS" if parsed_base.scheme == "https" else ("HTTP local" if api_ok else "HTTP sin cifrar"),
        )
    )
    if not api_ok:
        warnings.append("La URL de la API de IA no usa HTTPS.")

    checks.extend(
        [
            _check(
                "token_api",
                "Token obligatorio en la API",
                bool(token_required),
                "todas las rutas /api salvo salud y soporte" if token_required else "desactivado",
            ),
            _check(
                "host_guard",
                "Protección anti DNS rebinding",
                bool(host_guard),
                "cabecera Host validada" if host_guard else "desactivada",
            ),
            _check(
                "origin_guard",
                "Protección CSRF por Origin",
                bool(origin_guard),
                "origen mismo servidor" if origin_guard else "desactivada",
            ),
            _check(
                "secret_redaction",
                "Secretos redactados",
                True,
                "claves y tokens ocultos en errores y logs",
            ),
            _check(
                "csp",
                "Cabeceras y CSP estrictas",
                bool(csp_enabled),
                "sin scripts inline ni recursos externos" if csp_enabled else "desactivadas",
            ),
            _check(
                "ssrf",
                "Bloqueo SSRF en herramientas web",
                bool(ssrf_guard),
                "solo destinos públicos" if ssrf_guard else "desactivado",
            ),
            _check(
                "rate_limit",
                "Límite de peticiones",
                bool(rate_limits),
                "activo por IP y tipo de ruta" if rate_limits else "desactivado",
            ),
            _check(
                "child_env",
                "Entorno limpio en subprocesos",
                True,
                "sin claves ni tokens heredados",
            ),
        ]
    )

    shield_ok = all(item["ok"] for item in checks)
    shield = "activo" if shield_ok else "revisar"
    if shield_ok and not loopback:
        shield = "activo (red autorizada)"
    return {
        "ok": shield_ok,
        "shield": shield,
        "checks": checks,
        "warnings": warnings,
    }
