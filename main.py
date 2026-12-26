"""JARVIS application entry point.

There is one process, one Gemini Live session, one voice engine and one
frameless floating window. The former Next.js dashboard and remote dashboard
server are deliberately not started here.
"""

from __future__ import annotations

import sys
import threading
import os

import config  # noqa: F401 - load local environment before runtime imports
from config.settings import get_assistant_display_name
from core.diagnostics import debug_print
from core.core_state import mark_core_ready, wait_for_core
from core.services import start_all, stop_all
from ai.memory import init_memory
from hud.integration import HUDIntegration
from hud.web_bridge import hud_web
from skills.loader import load_all


_voice_thread: threading.Thread | None = None
_core_thread: threading.Thread | None = None
_shutdown_event = threading.Event()
_shutdown_lock = threading.Lock()
_shutdown_started = False


def run_voice_engine() -> None:
    try:
        wait_for_core()
        if _shutdown_event.is_set():
            return
        from voice.agent import start_agent

        debug_print(f"[MAIN] Gemini Live {get_assistant_display_name()} voice engine starting.")
        start_agent()
        _shutdown_event.wait()
    except Exception as error:
        print(f"[MAIN] Voice engine stopped: {error}")
        if not _shutdown_event.is_set():
            request_jarvis_shutdown()


def start_voice_engine() -> None:
    global _voice_thread
    _voice_thread = threading.Thread(
        target=run_voice_engine,
        name="jarvis-voice-engine",
        daemon=True,
    )
    _voice_thread.start()


def request_jarvis_shutdown() -> None:
    """Stop the Live agent, microphone and one native window exactly once."""

    global _shutdown_started
    with _shutdown_lock:
        if _shutdown_started:
            return
        _shutdown_started = True

    _shutdown_event.set()
    try:
        from core.listener import request_shutdown
        request_shutdown()
    except Exception as error:
        print(f"[MAIN] Listener shutdown error: {error}")
    try:
        from voice.agent import stop_agent
        stop_agent()
    except Exception as error:
        print(f"[MAIN] Gemini Live shutdown error: {error}")
    try:
        from hud.desktop_window import close_native_window
        close_native_window()
    except Exception as error:
        print(f"[MAIN] Native window shutdown error: {error}")


def configure_shutdown() -> None:
    hud_web.set_shutdown_callback(request_jarvis_shutdown)
    from hud.desktop_window import set_shutdown_callback
    set_shutdown_callback(request_jarvis_shutdown)
    from skills.system.system import set_application_shutdown_callback
    set_application_shutdown_callback(request_jarvis_shutdown)


def use_windhawk_ui() -> bool:
    """Choose the native Windhawk island without removing the legacy pywebview UI.

    Explicit command-line and UI-mode choices win over OLD_ISLAND.  An unknown
    OLD_ISLAND value keeps the historical visible-window behavior.
    """

    if any(
        argument in {"--no-window", "--headless", "--windhawk"}
        for argument in sys.argv[1:]
    ):
        return True

    mode = os.environ.get("JARVIS_UI_MODE", "").strip().lower()
    if mode in {"windhawk", "headless", "no-window"}:
        return True
    if mode in {"pywebview", "webview", "desktop", "window"}:
        return False

    old_island = os.environ.get("OLD_ISLAND", "show").strip().lower()
    if old_island in {"hide", "false", "0", "off", "no"}:
        return True
    if old_island in {"show", "true", "1", "on", "yes"}:
        return False
    return False


def initialize_core_background() -> None:
    try:
        if _shutdown_event.is_set():
            return
        info = load_all()
        print(f"[BOOT] Skills        : {info.get('loaded_count', 0)} loaded")
        if _shutdown_event.is_set():
            return
        init_memory()
        if _shutdown_event.is_set():
            return
        start_all()
        if _shutdown_event.is_set():
            # A startup failure can race service initialization. Stop the
            # partially-started services before this worker exits.
            stop_all()
            return
        print("[BOOT] Services      : READY")
        mark_core_ready()
        print("[BOOT] Core          : READY")
    except Exception as error:
        print(f"[CORE] Background initialization failed: {error}")
        if not _shutdown_event.is_set():
            request_jarvis_shutdown()


def main() -> int:
    global _core_thread
    try:
        print(f"\n{get_assistant_display_name()} AI Assistant")
        print("[BOOT] Interface     : FLOATING ISLAND")
        print("[BOOT] Voice          : GEMINI LIVE")
        HUDIntegration.voice_mode("online")

        _core_thread = threading.Thread(
            target=initialize_core_background,
            name="jarvis-core-init",
            daemon=True,
        )
        _core_thread.start()

        if not hud_web.start():
            print("[HUD] Event bridge failed to start.")
        configure_shutdown()
        start_voice_engine()

        if use_windhawk_ui():
            print("[BOOT] UI             : WINDHAWK NATIVE ISLAND (pywebview disabled)")
            _shutdown_event.wait()
            return 0

        from hud.desktop_window import run
        return int(run() or 0)
    except KeyboardInterrupt:
        request_jarvis_shutdown()
        return 0
    except Exception as error:
        print(f"[MAIN] Startup failed: {error}")
        request_jarvis_shutdown()
        return 1
    finally:
        request_jarvis_shutdown()
        if _core_thread is not None and _core_thread.is_alive():
            _core_thread.join(timeout=5.0)
        try:
            stop_all()
        except Exception:
            pass
        try:
            hud_web.stop()
        except Exception:
            pass
        print(f"[MAIN] {get_assistant_display_name()} shutdown complete.")


if __name__ == "__main__":
    sys.exit(main())
