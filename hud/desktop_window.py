"""The single native JARVIS island window.

The visual island is 390x76 logical pixels. A transparent host surrounds it so
the expanded conversation view has room without creating a second window.
Monitor selection is based on real monitor work areas, never the combined
virtual desktop width.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import os
import threading
from pathlib import Path
from typing import Callable

import webview

from config.settings import get_assistant_display_name


PROJECT_ROOT = Path(__file__).resolve().parent.parent
UI_FILE = PROJECT_ROOT / "ui" / "index.html"
WINDOW_TITLE = f"{get_assistant_display_name()} AI Assistant"

# The native host follows the visible island. Expansion resizes this same
# window; no second WebView or background surface is created.
ISLAND_WIDTH = 390
ISLAND_HEIGHT = 76
EXPANDED_WIDTH = 480
# The complete response/input/control stack needs 240px including the island's
# vertical padding, borders, and the input/control row spacing.
EXPANDED_HEIGHT = 320
WINDOW_WIDTH = ISLAND_WIDTH
WINDOW_HEIGHT = ISLAND_HEIGHT
WINDOW_TOP_MARGIN = 24

_native_window: webview.Window | None = None
_shutdown_callback: Callable[[], None] | None = None
_hotkey_stop = threading.Event()
_hotkey_thread: threading.Thread | None = None
_hotkey_thread_id: int | None = None
_resize_lock = threading.Lock()
_position_lock = threading.Lock()
_window_position: tuple[int, int] | None = None


class _RECT(ctypes.Structure):
    _fields_ = (
        ("left", ctypes.wintypes.LONG),
        ("top", ctypes.wintypes.LONG),
        ("right", ctypes.wintypes.LONG),
        ("bottom", ctypes.wintypes.LONG),
    )


class _MONITORINFOEXW(ctypes.Structure):
    _fields_ = (
        ("cbSize", ctypes.wintypes.DWORD),
        ("rcMonitor", _RECT),
        ("rcWork", _RECT),
        ("dwFlags", ctypes.wintypes.DWORD),
        ("szDevice", ctypes.wintypes.WCHAR * 32),
    )


def _enable_dpi_awareness() -> None:
    """Enable per-monitor DPI before any monitor or window coordinates are read."""

    if os.name != "nt":
        return
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except (AttributeError, OSError):
                pass


def _monitor_dpi_scale(handle) -> float:
    if os.name != "nt":
        return 1.0
    try:
        dpi_x = ctypes.wintypes.UINT()
        dpi_y = ctypes.wintypes.UINT()
        # MDT_EFFECTIVE_DPI = 0.
        result = ctypes.windll.shcore.GetDpiForMonitor(handle, 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y))
        if result == 0 and dpi_x.value:
            return max(0.75, min(3.0, dpi_x.value / 96.0))
    except (AttributeError, OSError):
        pass
    return 1.0


def enumerate_monitors() -> list[dict[str, object]]:
    """Return every connected monitor with physical work-area coordinates."""

    if os.name != "nt":
        return [{
            "id": "primary",
            "device": "primary",
            "primary": True,
            "monitor": (0, 0, 1920, 1080),
            "work": (0, 0, 1920, 1080),
            "dpi_scale": 1.0,
        }]

    user32 = ctypes.windll.user32
    monitors: list[dict[str, object]] = []
    callback_type = ctypes.WINFUNCTYPE(
        ctypes.wintypes.BOOL,
        ctypes.wintypes.HMONITOR,
        ctypes.wintypes.HDC,
        ctypes.POINTER(_RECT),
        ctypes.wintypes.LPARAM,
    )

    def callback(handle, _dc, _clip, _data):
        info = _MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(info)
        if not user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            return True
        monitor = info.rcMonitor
        work = info.rcWork
        device = str(info.szDevice).strip() or f"DISPLAY{len(monitors) + 1}"
        monitors.append({
            "id": device.casefold(),
            "device": device,
            "primary": bool(info.dwFlags & 1),
            "monitor": (monitor.left, monitor.top, monitor.right, monitor.bottom),
            "work": (work.left, work.top, work.right, work.bottom),
            "dpi_scale": _monitor_dpi_scale(handle),
        })
        return True

    user32.EnumDisplayMonitors(None, None, callback_type(callback), 0)
    return monitors


def _select_monitor(monitors: list[dict[str, object]] | None = None) -> dict[str, object]:
    """Select the laptop's primary monitor for the single-monitor build."""

    monitors = monitors or enumerate_monitors()
    if not monitors:
        return enumerate_monitors()[0]
    return next((item for item in monitors if item.get("primary")), monitors[0])


def selected_monitor() -> dict[str, object]:
    """Return the monitor selected by settings, safely falling back to primary."""

    return _select_monitor(enumerate_monitors())


def _primary_position() -> tuple[int | None, int | None]:
    """Return a top-centred host position inside the selected monitor work area."""

    monitor = selected_monitor()
    left, top, right, bottom = monitor["work"]  # type: ignore[misc]
    work_width = int(right) - int(left)
    work_height = int(bottom) - int(top)
    x = int(left) if work_width < WINDOW_WIDTH else int(left) + (work_width - WINDOW_WIDTH) // 2
    y = int(top) if work_height < WINDOW_HEIGHT else int(top) + WINDOW_TOP_MARGIN
    print(
        f"[WINDOW] Monitor={monitor['device']} primary={monitor['primary']} "
        f"work=({left},{top},{right},{bottom}) dpi={monitor['dpi_scale']:.2f} "
        f"host=({x},{y},{WINDOW_WIDTH},{WINDOW_HEIGHT})"
    )
    return x, y


def _move_to_selected_monitor(window: webview.Window) -> None:
    """Place the window at its saved position, or centered on the primary display."""

    global _window_position
    with _position_lock:
        if _window_position is None:
            _window_position = _primary_position()
        x, y = _window_position
    if x is not None and y is not None:
        window.move(x, y)


def _move_window_by(window: webview.Window, delta_x: int, delta_y: int) -> bool:
    """Move the existing window by a screen-coordinate delta."""

    global _window_position
    with _position_lock:
        if _window_position is None:
            _window_position = _primary_position()
        x, y = _window_position
        x += int(delta_x)
        y += int(delta_y)
        window.move(x, y)
        _window_position = (x, y)
    return True


def _remember_window_position(
    window: webview.Window | None = None,
    x: int | None = None,
    y: int | None = None,
    *_args: object,
    **_kwargs: object,
) -> None:
    """Remember positions moved by pywebview's native drag-region handler."""

    del window
    global _window_position
    if x is not None and y is not None:
        with _position_lock:
            _window_position = (int(x), int(y))


def _apply_native_webview_transparency(window: webview.Window | None = None) -> bool:
    """Reapply pywebview's supported transparent WebView2 background on load."""

    target = window or _native_window
    native = getattr(target, "native", None)
    if native is None or os.name != "nt":
        return False
    try:
        from System import Action
        from System.Drawing import Color

        def apply() -> None:
            browser = getattr(native, "browser", None)
            webview_control = getattr(browser, "webview", None)
            if webview_control is not None:
                webview_control.DefaultBackgroundColor = Color.Transparent
                controller = getattr(webview_control, "CoreWebView2Controller", None)
                if controller is not None:
                    controller.DefaultBackgroundColor = Color.Transparent
            native.BackColor = Color.Transparent

        if getattr(native, "InvokeRequired", False):
            native.Invoke(Action(apply))
        else:
            apply()
        return True
    except Exception as error:
        print(f"[WINDOW] WebView2 transparency setup skipped: {error}")
        return False


class WindowApi:
    """Small, explicit JS API backed by the existing JARVIS runtime."""

    def send_text(self, text: str) -> dict[str, object]:
        from voice.agent import send_agent_text

        accepted = bool(send_agent_text(str(text or "").strip()))
        return {"ok": accepted, "error": "Live session is not connected." if not accepted else ""}

    def interrupt(self) -> dict[str, object]:
        from voice.agent import interrupt_live_response

        return {"ok": bool(interrupt_live_response())}

    def microphone(self) -> dict[str, object]:
        from voice.agent import toggle_microphone

        return toggle_microphone()

    def hide(self) -> bool:
        window = _native_window
        if window is None:
            return False
        window.hide()
        return True

    def show(self) -> bool:
        window = _native_window
        if window is None:
            return False
        _move_to_selected_monitor(window)
        window.show()
        window.restore()
        return True

    def set_expanded(self, expanded: bool) -> bool:
        window = _native_window
        if window is None:
            return False
        width, height = (
            (EXPANDED_WIDTH, EXPANDED_HEIGHT)
            if bool(expanded)
            else (ISLAND_WIDTH, ISLAND_HEIGHT)
        )
        with _resize_lock:
            try:
                # pywebview 6.1 exposes the resize event after the native
                # WinForms SetWindowPos completes. Wait briefly so the next
                # WebView layout pass sees the complete viewport.
                window.events.resized.clear()
                # WinForms' EdgeChromium backend receives logical dimensions
                # at creation time, but its later SetWindowPos resize path
                # takes device pixels. Convert here so the CSS viewport is
                # still the requested size at 125%/150% scaling.
                scale = float(getattr(getattr(window, "native", None), "scale_factor", 1.0) or 1.0)
                native_width = max(1, round(width * scale))
                native_height = max(1, round(height * scale))
                window.resize(native_width, native_height)
                window.events.resized.wait(timeout=0.75)
                return True
            except Exception as error:
                print(f"[WINDOW] Resize to {width}x{height} failed: {error}")
                return False

    def shutdown(self) -> bool:
        callback = _shutdown_callback
        if callback is not None:
            threading.Thread(target=callback, name="jarvis-ui-shutdown", daemon=True).start()
            return True
        return False

    def state(self) -> dict[str, object]:
        from voice.agent import agent_state

        return agent_state()

    def monitor(self) -> dict[str, object]:
        current = selected_monitor()
        return {"selected": current, "monitors": enumerate_monitors()}

    def move_by(self, delta_x: int, delta_y: int) -> bool:
        window = _native_window
        if window is None:
            return False
        try:
            return _move_window_by(window, delta_x, delta_y)
        except Exception as error:
            print(f"[WINDOW] Drag move failed: {error}")
            return False


def _run_restore_hotkey() -> None:
    """Keep Ctrl+Alt+J available while the island is hidden."""

    global _hotkey_thread_id
    if os.name != "nt":
        return
    try:
        user32 = ctypes.windll.user32
        _hotkey_thread_id = int(threading.get_native_id())
        if not user32.RegisterHotKey(None, 0x4A52, 0x0002 | 0x0001, ord("J")):
            return
        msg = ctypes.wintypes.MSG()
        while not _hotkey_stop.is_set():
            result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if result <= 0:
                break
            if msg.message == 0x0312 and msg.wParam == 0x4A52:
                window = _native_window
                if window is not None:
                    _move_to_selected_monitor(window)
                    window.show()
                    window.restore()
        user32.UnregisterHotKey(None, 0x4A52)
    except (AttributeError, OSError):
        pass
    finally:
        _hotkey_thread_id = None


def set_shutdown_callback(callback: Callable[[], None] | None) -> None:
    global _shutdown_callback
    _shutdown_callback = callback


def close_native_window() -> None:
    window = _native_window
    if window is not None:
        try:
            window.destroy()
        except Exception:
            pass


def run() -> int:
    """Run the one native window on pywebview's required main thread."""

    global _native_window, _hotkey_thread, _window_position
    _enable_dpi_awareness()
    if not UI_FILE.is_file():
        raise FileNotFoundError(f"JARVIS UI is missing: {UI_FILE}")

    x, y = _primary_position()
    _window_position = (x, y)
    _native_window = webview.create_window(
        WINDOW_TITLE,
        url=UI_FILE.as_uri(),
        js_api=WindowApi(),
        width=WINDOW_WIDTH,
        height=WINDOW_HEIGHT,
        x=x,
        y=y,
        min_size=(WINDOW_WIDTH, WINDOW_HEIGHT),
        resizable=False,
        frameless=True,
        easy_drag=False,
        on_top=True,
        shadow=False,
        background_color="#000000",
        transparent=True,
        text_select=False,
        zoomable=False,
    )
    _native_window.events.moved += _remember_window_position
    _native_window.events.loaded += _apply_native_webview_transparency

    def _closed() -> None:
        callback = _shutdown_callback
        if callback is not None:
            callback()

    _native_window.events.closed += _closed
    _hotkey_stop.clear()
    _hotkey_thread = threading.Thread(target=_run_restore_hotkey, name="jarvis-restore-hotkey", daemon=True)
    _hotkey_thread.start()
    try:
        webview.start(debug=False, private_mode=True)
    finally:
        _hotkey_stop.set()
        if os.name == "nt" and _hotkey_thread_id is not None:
            try:
                ctypes.windll.user32.PostThreadMessageW(_hotkey_thread_id, 0x0012, 0, 0)
            except (AttributeError, OSError):
                pass
        _native_window = None
    return 0


if __name__ == "__main__":
    run()
