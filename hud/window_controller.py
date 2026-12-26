"""Compatibility facade for the former window controller.

JARVIS now has one floating window and no dashboard/floating transition. The
facade keeps old imports harmless while exposing only the valid single-window
lifecycle.
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class WindowState(str, Enum):
    # Deprecated compatibility states. The production entry point never
    # constructs this controller; it owns one floating window directly.
    DASHBOARD_VISIBLE = "DASHBOARD_VISIBLE"
    FLOATING_TRANSITION = "FLOATING_TRANSITION"
    FLOATING_VISIBLE = "FLOATING_VISIBLE"
    DASHBOARD_RESTORATION = "DASHBOARD_RESTORATION"
    APPLICATION_SHUTDOWN = "APPLICATION_SHUTDOWN"


class WindowController:
    def __init__(self, window: Any, floating: Any | None = None) -> None:
        self.window = window
        self.floating = floating
        self._state = WindowState.DASHBOARD_VISIBLE if floating is not None else WindowState.FLOATING_VISIBLE
        self._shutdown = False
        import threading
        self._floating_ready = threading.Event()

    @property
    def state(self) -> WindowState:
        return self._state

    def mark_floating_ready(self) -> None:
        self._floating_ready.set()

    def enter_floating(self) -> dict[str, object]:
        if self._shutdown:
            return {"ok": False, "state": self._state.value, "error": "Application is shutting down."}
        if self.floating is None:
            return {"ok": True, "state": self._state.value}
        if not self._floating_ready.wait(timeout=8.0):
            return {"ok": False, "state": self._state.value, "error": "Floating window did not become ready."}
        self.floating.show()
        self.floating.on_top = True
        self.window.hide()
        self._state = WindowState.FLOATING_VISIBLE
        return {"ok": True, "state": self._state.value}

    def restore_dashboard(self) -> dict[str, object]:
        if self.floating is None or self._shutdown:
            return {"ok": False, "state": self._state.value, "error": "JARVIS has no dashboard mode."}
        self.window.show()
        self.window.restore()
        self.floating.hide()
        self._state = WindowState.DASHBOARD_VISIBLE
        return {"ok": True, "state": self._state.value}

    def floating_closed(self) -> None:
        if not self._shutdown and self.floating is not None:
            self.window.show()
            self.window.restore()
            self._state = WindowState.DASHBOARD_VISIBLE

    def shutdown(self) -> None:
        self._shutdown = True
        self._state = WindowState.APPLICATION_SHUTDOWN
        if self.floating is not None:
            self.floating.destroy()

    def status_payload(self) -> dict[str, object]:
        return {"ok": True, "state": self._state.value, "floating_ready": self._floating_ready.is_set()}
