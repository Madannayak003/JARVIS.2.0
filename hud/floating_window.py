"""Native compact floating presentation window for JARVIS ULTRA."""

from __future__ import annotations

import os
import webview

from .floating_api import FLOATING_PATH
from .window_controller import WindowController


FLOATING_URL = f"http://127.0.0.1:3000{FLOATING_PATH}"
FLOATING_WIDTH = 440
FLOATING_HEIGHT = 174


def _primary_position() -> tuple[int | None, int | None]:
    """Place the compact surface near the top-center on Windows."""
    if os.name != "nt":
        return None, None
    try:
        import ctypes
        width = int(ctypes.windll.user32.GetSystemMetrics(0))
        return max(0, (width - FLOATING_WIDTH) // 2), 42
    except Exception:
        return None, None


def create_floating_window() -> webview.Window:
    """Create the hidden window before the single pywebview event loop starts."""

    x, y = _primary_position()
    window = webview.create_window(
        "JARVIS ULTRA — Floating Assistant",
        url=FLOATING_URL,
        width=FLOATING_WIDTH,
        height=FLOATING_HEIGHT,
        x=x,
        y=y,
        min_size=(FLOATING_WIDTH, FLOATING_HEIGHT),
        resizable=False,
        hidden=True,
        frameless=True,
        easy_drag=True,
        shadow=True,
        focus=False,
        on_top=True,
        transparent=False,
        background_color="#071018",
        text_select=False,
        zoomable=False,
    )
    return window


def attach_floating_lifecycle(window: webview.Window, controller: WindowController) -> None:
    def on_loaded() -> None:
        controller.mark_floating_ready()

    window.events.loaded += on_loaded
    window.events.closed += controller.floating_closed
