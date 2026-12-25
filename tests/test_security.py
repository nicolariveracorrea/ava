"""Pruebas del escudo de seguridad de Ava (sin red externa ni secretos reales)."""

from __future__ import annotations

import os
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import config, security  # noqa: E402


class RedactionTests(unittest.TestCase):
    def test_registered_secret_is_hidden(self) -> None:
        secret = "valor-super-privado-123456"
        security.register_secret(secret)
        self.assertNotIn(secret, security.redact(f"fallo con {secret} dentro"))
        self.assertIn(security.REDACTED, security.redact(secret))

    def test_known_credential_patterns_are_hidden(self) -> None:
        samples = [
            "NVIDIA_API_KEY=nvapi-abcdefghijklmnop1234",
            "Authorization: Bearer abcdefghijklmnop.qrstuvwx",
            "https://ejemplo.test/api?token=abc123def456&x=1",
            "clave sk-1234567890abcdefghijklm",
        ]
        for sample in samples:
            redacted = security.redact(sample)
            self.assertNotEqual(sample, redacted, sample)
            self.assertNotIn("nvapi-", redacted)
            self.assertNotIn("abc123def456", redacted)
            self.assertNotIn("sk-1234567890", redacted)

    def test_plain_text_is_untouched(self) -> None:
        self.assertEqual(security.redact("Hola, practica tu inglés."), "Hola, practica tu inglés.")


class EnvironmentTests(unittest.TestCase):
    def test_child_env_removes_secrets_and_keeps_normal_vars(self) -> None:
        base = {
            "PATH": "/usr/bin",
            "HOME": "/home/ava",
            "LANG": "es_ES.UTF-8",
            "NVIDIA_API_KEY": "nvapi-secreto",
            "AVA_ALLOW_REMOTE": "1",
            "MY_TOKEN": "secreto",
            "DB_PASSWORD": "secreto",
            "AUTHORIZATION": "Bearer x",
            "SESSION_COOKIE": "sid",
            "SECRET": "x",
        }
        clean = security.child_env(base)
        self.assertEqual(clean["PATH"], "/usr/bin")
        self.assertEqual(clean["HOME"], "/home/ava")
        self.assertEqual(clean["AVA_ALLOW_REMOTE"], "1")
        for key in ("NVIDIA_API_KEY", "MY_TOKEN", "DB_PASSWORD", "AUTHORIZATION", "SESSION_COOKIE", "SECRET"):
            self.assertNotIn(key, clean)

    def test_env_allowlist_rejects_dangerous_keys(self) -> None:
        self.assertTrue(config._env_key_allowed("NVIDIA_API_KEY"))
        self.assertTrue(config._env_key_allowed("NVIDIA_BASE_URL"))
        self.assertTrue(config._env_key_allowed("AVA_MODEL"))
        self.assertTrue(config._env_key_allowed("NO_COLOR"))
        self.assertFalse(config._env_key_allowed("LD_PRELOAD"))
        self.assertFalse(config._env_key_allowed("PYTHONPATH"))
        self.assertFalse(config._env_key_allowed("RANDOM_SECRET"))


class PermissionTests(unittest.TestCase):
    def test_files_and_dirs_become_private(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file_path = root / "secreto.txt"
            file_path.write_text("x", encoding="utf-8")
            os.chmod(file_path, 0o644)
            self.assertTrue(security.secure_private_file(file_path))
            self.assertEqual(stat.S_IMODE(file_path.stat().st_mode), 0o600)

            dir_path = root / "privado"
            dir_path.mkdir()
            os.chmod(dir_path, 0o755)
            self.assertTrue(security.secure_private_dir(dir_path))
            self.assertEqual(stat.S_IMODE(dir_path.stat().st_mode), 0o700)

    def test_symlinks_are_not_followed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "objetivo.txt"
            target.write_text("x", encoding="utf-8")
            os.chmod(target, 0o644)
            link = root / "enlace.txt"
            link.symlink_to(target)
            self.assertFalse(security.secure_private_file(link))
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o644)

            dir_target = root / "dir-objetivo"
            dir_target.mkdir()
            dir_link = root / "dir-enlace"
            dir_link.symlink_to(dir_target)
            self.assertFalse(security.secure_private_dir(dir_link))

    def test_harden_runtime_locks_sensitive_paths(self) -> None:
        old_umask = os.umask(0o022)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                data = root / "data"
                data.mkdir()
                os.chmod(data, 0o755)
                db = data / "ava.db"
                db.write_text("db", encoding="utf-8")
                os.chmod(db, 0o644)
                env = root / ".env"
                env.write_text("AVA_MODEL=test\n", encoding="utf-8")
                os.chmod(env, 0o644)
                settings = data / "app_settings.json"
                settings.write_text("{}", encoding="utf-8")
                os.chmod(settings, 0o644)
                uploads = data / "uploads"
                uploads.mkdir()
                os.chmod(uploads, 0o755)
                upload = uploads / "archivo.txt"
                upload.write_text("hola", encoding="utf-8")
                os.chmod(upload, 0o644)

                warnings = security.harden_runtime(
                    data_dir=data,
                    env_path=env,
                    db_path=db,
                    settings_path=settings,
                    upload_dir=uploads,
                )

                self.assertEqual(warnings, [])
                self.assertEqual(stat.S_IMODE(env.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(data.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(db.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(settings.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(uploads.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(upload.stat().st_mode), 0o600)
        finally:
            os.umask(old_umask)


class NetworkGuardTests(unittest.TestCase):
    def test_host_allowed_blocks_dns_rebinding_and_non_loopback_by_default(self) -> None:
        self.assertTrue(security.host_allowed("127.0.0.1:8777"))
        self.assertTrue(security.host_allowed("localhost:8777"))
        self.assertTrue(security.host_allowed("[::1]:8777"))
        self.assertFalse(security.host_allowed("evil.example"))
        self.assertFalse(security.host_allowed("127.0.0.1.evil.example"))
        self.assertFalse(security.host_allowed("0.0.0.0:8777"))
        self.assertFalse(security.host_allowed("224.0.0.1"))
        self.assertFalse(security.host_allowed("169.254.169.254"))
        self.assertFalse(security.host_allowed("192.168.1.20:8777", bind_host="127.0.0.1"))
        self.assertFalse(security.host_allowed("8.8.8.8", bind_host="127.0.0.1"))
        self.assertFalse(security.host_allowed("mal/host"))
        self.assertTrue(security.host_allowed("192.168.1.20:8777", bind_host="0.0.0.0"))

    def test_configured_allowed_hosts(self) -> None:
        with mock.patch.dict(os.environ, {"AVA_ALLOWED_HOSTS": "ava.mi-casa.lan, proxy.ejemplo.com"}):
            self.assertTrue(security.host_allowed("proxy.ejemplo.com:443"))
            self.assertFalse(security.host_allowed("otro.ejemplo.com:443"))

    def test_same_origin(self) -> None:
        self.assertTrue(security.same_origin("", "127.0.0.1:8777"))
        self.assertTrue(security.same_origin("http://127.0.0.1:8777", "127.0.0.1:8777"))
        self.assertTrue(security.same_origin("http://localhost:8777", "localhost:8777"))
        self.assertFalse(security.same_origin("http://evil.example", "127.0.0.1:8777"))
        self.assertFalse(security.same_origin("http://127.0.0.1:8788", "127.0.0.1:8777"))
        self.assertFalse(security.same_origin("file:///tmp/a", "127.0.0.1:8777"))
        self.assertFalse(security.same_origin("http://user:pass@127.0.0.1:8777", "127.0.0.1:8777"))

    def test_support_origins(self) -> None:
        self.assertTrue(security.support_origin_allowed("https://nicolariveracorrea.github.io"))
        self.assertTrue(security.support_origin_allowed("http://127.0.0.1:8777"))
        self.assertTrue(security.support_origin_allowed("http://localhost"))
        self.assertFalse(security.support_origin_allowed("http://127.0.0.1.evil.example"))
        self.assertFalse(security.support_origin_allowed("https://evil.example"))
        self.assertFalse(security.support_origin_allowed("null"))
        self.assertFalse(security.support_origin_allowed(""))

    def test_validate_public_url(self) -> None:
        blocked = [
            "file:///etc/passwd",
            "ftp://8.8.8.8/archivo",
            "http://127.0.0.1:8080/",
            "http://localhost/",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.5/",
            "http://192.168.0.1/",
            "http://[::1]/",
            "https://user:password@8.8.8.8/",
            "https://8.8.8.8/" + "a" * 2050,
            "http://8.8.8.8/\r\nInjected: 1",
        ]
        for url in blocked:
            ok, reason = security.validate_public_url(url)
            self.assertFalse(ok, url)
            self.assertTrue(reason)
        self.assertTrue(security.validate_public_url("https://8.8.8.8/v1")[0])
        self.assertTrue(security.validate_public_url("http://1.1.1.1/consulta?x=1")[0])


class RateLimitTests(unittest.TestCase):
    def test_rate_limiter_blocks_and_recovers(self) -> None:
        limiter = security.RateLimiter()
        self.assertTrue(limiter.allow("ip", 2, 0.03)[0])
        self.assertTrue(limiter.allow("ip", 2, 0.03)[0])
        ok, retry = limiter.allow("ip", 2, 0.03)
        self.assertFalse(ok)
        self.assertGreaterEqual(retry, 1)
        self.assertTrue(limiter.allow("otra-ip", 2, 0.03)[0])
        time.sleep(0.04)
        self.assertTrue(limiter.allow("ip", 2, 0.03)[0])
        limiter.reset()
        self.assertTrue(limiter.allow("ip", 2, 0.03)[0])


class HeaderTests(unittest.TestCase):
    def test_csp_and_security_headers(self) -> None:
        nonce = security.new_nonce()
        self.assertGreaterEqual(len(nonce), 20)
        policy = security.csp_policy(nonce)
        self.assertIn(f"'nonce-{nonce}'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn("object-src 'none'", policy)
        headers = dict(
            security.response_headers(nonce=nonce, include_csp=True, cross_origin=True)
        )
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Cross-Origin-Resource-Policy"], "cross-origin")
        self.assertIn("Content-Security-Policy", headers)
        without_csp = dict(security.response_headers(include_csp=False))
        self.assertNotIn("Content-Security-Policy", without_csp)
        self.assertEqual(without_csp["Cross-Origin-Resource-Policy"], "same-origin")


class AuditTests(unittest.TestCase):
    def _make_project(self, root: Path) -> tuple[Path, Path, Path, Path, Path]:
        (root / ".gitignore").write_text(".env\ndata/\n", encoding="utf-8")
        env = root / ".env"
        env.write_text("AVA_MODEL=test\n", encoding="utf-8")
        os.chmod(env, 0o600)
        data = root / "data"
        data.mkdir()
        os.chmod(data, 0o700)
        db = data / "ava.db"
        db.write_text("db", encoding="utf-8")
        os.chmod(db, 0o600)
        uploads = data / "uploads"
        uploads.mkdir()
        os.chmod(uploads, 0o700)
        return root, data, db, env, uploads

    def test_audit_ok_and_detects_open_permissions(self) -> None:
        old_umask = os.umask(0o022)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                project, data, db, env, _uploads = self._make_project(Path(tmp))
                report = security.audit(
                    project_dir=project,
                    data_dir=data,
                    db_path=db,
                    env_path=env,
                    bind_host="127.0.0.1",
                    base_url="https://integrate.api.nvidia.com/v1",
                )
                self.assertTrue(report["ok"])
                self.assertEqual(report["shield"], "activo")
                self.assertTrue(all(item["ok"] for item in report["checks"]))
                text = str(report)
                self.assertNotIn("AVA_MODEL", text)
                self.assertNotIn(str(project), text)

                os.chmod(db, 0o644)
                report = security.audit(
                    project_dir=project,
                    data_dir=data,
                    db_path=db,
                    env_path=env,
                    bind_host="127.0.0.1",
                    base_url="http://ejemplo-inseguro.test/v1",
                )
                self.assertFalse(report["ok"])
                self.assertEqual(report["shield"], "revisar")
                failed = {item["id"] for item in report["checks"] if not item["ok"]}
                self.assertEqual(failed, {"database", "https_api"})
                self.assertTrue(report["warnings"])
        finally:
            os.umask(old_umask)


class SourceHardeningTests(unittest.TestCase):
    def _read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8", errors="replace")

    def test_app_always_sends_token_and_has_nonce_placeholder(self) -> None:
        app_js = self._read("app/static/app.js")
        self.assertIn('headers["X-Ava-Token"] = TOKEN', app_js)
        self.assertNotIn('method !== "GET"', app_js)
        index = self._read("app/static/index.html")
        self.assertIn('nonce="__AVA_CSP_NONCE__"', index)
        self.assertIn("__AVA_TOKEN__", index)
        self.assertIn("security-checks", index)
        server = self._read("app/server.py")
        self.assertIn('replace("__AVA_CSP_NONCE__", nonce)', server)
        self.assertIn("security.host_allowed", server)
        self.assertIn("security.same_origin", server)

    def test_landing_hardening(self) -> None:
        index = self._read("docs/index.html")
        self.assertIn('http-equiv="Content-Security-Policy"', index)
        site = self._read("docs/site.js")
        self.assertIn("sessionStorage.getItem(AUTH_SESSION_KEY)", site)
        self.assertIn("sessionStorage.setItem(AUTH_SESSION_KEY", site)
        self.assertNotIn("localStorage.setItem(AUTH_SESSION_KEY", site)
        self.assertIn("recordLoginFailure", site)
        self.assertIn("LOGIN_MAX_FAILS", site)

    def test_launchers_and_containers_hardening(self) -> None:
        web = self._read("web.sh")
        self.assertIn("AVA_ALLOW_REMOTE", web)
        dockerfile = self._read("Dockerfile")
        self.assertIn("AVA_ALLOW_REMOTE=1", dockerfile)
        self.assertIn("PYTHONSAFEPATH=1", dockerfile)
        compose = self._read("docker-compose.yml")
        self.assertIn("read_only: true", compose)
        self.assertIn("no-new-privileges:true", compose)
        self.assertIn("cap_drop:", compose)
        self.assertIn("${AVA_BIND:-127.0.0.1}", compose)
        readme = self._read("README.md")
        self.assertIn("Escudo activo", readme)
        self.assertIn("AVA_ALLOW_REMOTE=1", readme)


if __name__ == "__main__":
    unittest.main()
