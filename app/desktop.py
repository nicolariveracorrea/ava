#!/usr/bin/env python3
"""Ventana nativa de Ava con Qt WebEngine."""

from __future__ import annotations

import argparse
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ICON = ROOT / "app" / "static" / "icon-512.png"
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QShortcut
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox

QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8777


def is_up(host: str, port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/api/health", timeout=1.0) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


class AvaPage(QWebEnginePage):
    """Mantiene la app dentro de localhost y abre enlaces externos en el navegador."""

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:  # noqa: N802
        if is_main_frame and url.scheme() in ("http", "https"):
            if url.host() not in ("127.0.0.1", "localhost", ""):
                QDesktopServices.openUrl(url)
                return False
        return True

    def createWindow(self, _window_type):  # noqa: N802
        return None


class AvaWindow(QMainWindow):
    def __init__(self, url: str, httpd=None):
        super().__init__()
        self.httpd = httpd
        self.setWindowTitle("Ava — Real-English Studio")
        self.setWindowIcon(QIcon(str(ICON)))
        self.resize(1280, 860)
        self.setMinimumSize(900, 620)

        self.view = QWebEngineView(self)
        self.page = AvaPage(self.view)
        self.page.setBackgroundColor(QColor("#04070d"))
        self.view.setPage(self.page)
        self.page.newWindowRequested.connect(self._open_new_window)
        self.setCentralWidget(self.view)

        self.view.setUrl(QUrl(url))
        self._center_on_screen()

        self._shortcuts = []
        for key, callback in (
            ("F11", self._toggle_fullscreen),
            ("Ctrl+R", self.view.reload),
            ("Ctrl+Q", self.close),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(callback)
            self._shortcuts.append(shortcut)

    def _open_new_window(self, request) -> None:
        QDesktopServices.openUrl(request.requestedUrl())

    def _center_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geometry = screen.availableGeometry()
        frame = self.frameGeometry()
        frame.moveCenter(geometry.center())
        self.move(frame.topLeft())

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.httpd is not None:
            threading.Thread(target=self.httpd.shutdown, daemon=True).start()
        event.accept()


def ensure_server(host: str, port: int):
    if is_up(host, port):
        return None, f"http://{host}:{port}"

    from app.server import create_server

    httpd = create_server(host, port)
    threading.Thread(target=httpd.serve_forever, daemon=True, name="ava-http").start()
    for _ in range(120):
        if is_up(host, port):
            return httpd, f"http://{host}:{port}"
        time.sleep(0.1)
    httpd.shutdown()
    raise RuntimeError("El servidor local no respondió al arrancar.")


def _fatal(message: str) -> int:
    QApplication(sys.argv[:1])
    QMessageBox.critical(None, "Ava English Coach", message)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Ava Real-English Studio app de escritorio")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--smoke", action="store_true", help="Abrir, comprobar y salir (para pruebas).")
    args = parser.parse_args()

    try:
        httpd, url = ensure_server(args.host, args.port)
    except OSError as exc:
        return _fatal(
            f"No pude abrir el puerto {args.port}.\n\n{exc}\n\n"
            "Puede que ya haya otra instancia usando ese puerto."
        )
    except (Exception, SystemExit) as exc:
        return _fatal(f"No pude iniciar el núcleo de Ava.\n\n{exc}")

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Ava")
    app.setApplicationDisplayName("Ava English Coach")
    app.setOrganizationName("Ava")
    app.setDesktopFileName("ava")
    app.setWindowIcon(QIcon(str(ICON)))

    window = AvaWindow(url, httpd=httpd)
    window.show()

    if args.smoke:
        def finish() -> None:
            print("SMOKE OK:", url)
            window.close()

        QTimer.singleShot(4500, finish)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
