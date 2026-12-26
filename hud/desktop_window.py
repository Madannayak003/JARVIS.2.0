"""The single native JARVIS island window.

Collapsed pill: 310x54 logical pixels (full semicircle pill).
Expanded card:  420x228 logical pixels (22px rounded corners).
Clips both the WinForms Form.Region and WebView2's nested child HWNDs so no
rectangular corner artifacts appear on Windows 11.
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
WINDOW_BG = "#0b1220"

ISLAND_WIDTH = 310
ISLAND_HEIGHT = 54
COLLAPSED_RADIUS = 27

EXPANDED_WIDTH = 420
EXPANDED_HEIGHT = 228
EXPANDED_RADIUS = 22

WINDOW_WIDTH = ISLAND_WIDTH
WINDOW_HEIGHT = ISLAND_HEIGHT
WINDOW_TOP_MARGIN = 22

_native_window: webview.Window | None = None
_shutdown_callback: Callable[[], None] | None = None
_hotkey_stop = threading.Event()
_hotkey_thread: threading.Thread | None = None
_hotkey_thread_id: int | None = None
_resize_lock = threading.Lock()
_position_lock = threading.Lock()
_window_position: tuple[int, int] | None = None
_is_expanded = False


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


if os.name == "nt":
    _user32 = ctypes.windll.user32
    _gdi32 = ctypes.windll.gdi32
    _dwmapi = ctypes.windll.dwmapi

    _ENUM_CHILD_PROC = ctypes.WINFUNCTYPE(
        ctypes.wintypes.BOOL,
        ctypes.wintypes.HWND,
        ctypes.wintypes.LPARAM,
    )

    _user32.GetAncestor.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.UINT]
    _user32.GetAncestor.restype = ctypes.wintypes.HWND

    _user32.GetWindowRect.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(_RECT)]
    _user32.GetWindowRect.restype = ctypes.wintypes.BOOL

    _user32.EnumChildWindows.argtypes = [
        ctypes.wintypes.HWND,
        _ENUM_CHILD_PROC,
        ctypes.wintypes.LPARAM,
    ]
    _user32.EnumChildWindows.restype = ctypes.wintypes.BOOL

    _gdi32.CreateRoundRectRgn.argtypes = [
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
    ]
    _gdi32.CreateRoundRectRgn.restype = ctypes.wintypes.HRGN

    _gdi32.DeleteObject.argtypes = [ctypes.wintypes.HGDIOBJ]
    _gdi32.DeleteObject.restype = ctypes.wintypes.BOOL

    _user32.SetWindowRgn.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.wintypes.HRGN,
        ctypes.wintypes.BOOL,
    ]
    _user32.SetWindowRgn.restype = ctypes.c_int

    _dwmapi.DwmSetWindowAttribute.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.wintypes.DWORD,
        ctypes.c_void_p,
        ctypes.wintypes.DWORD,
    ]
    _dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long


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
    monitors = monitors or enumerate_monitors()
    if not monitors:
        return enumerate_monitors()[0]
    return next((item for item in monitors if item.get("primary")), monitors[0])


def selected_monitor() -> dict[str, object]:
    return _select_monitor(enumerate_monitors())


def _primary_position() -> tuple[int | None, int | None]:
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
    global _window_position
    with _position_lock:
        if _window_position is None:
            _window_position = _primary_position()
        x, y = _window_position
    if x is not None and y is not None:
        window.move(x, y)


def _move_window_by(window: webview.Window, delta_x: int, delta_y: int) -> bool:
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
    del window
    global _window_position
    if x is not None and y is not None:
        with _position_lock:
            _window_position = (int(x), int(y))


def _window_scale_factor(window: webview.Window | None) -> float:
    native = getattr(window, "native", None)
    try:
        scale = float(getattr(native, "scale_factor", 0.0) or 0.0)
        if scale > 0:
            return scale
    except (TypeError, ValueError):
        pass
    try:
        return float(selected_monitor().get("dpi_scale", 1.0) or 1.0)
    except Exception:
        return 1.0


def _clip_child_hwnds(top_hwnd: int, top_rect: _RECT, phys_w: int, phys_h: int, diameter: int) -> int:
    """Clip WebView2's nested child HWNDs to the exact same rounded pill."""
    child_hwnds: list[int] = []

    def _collect(child_hwnd, _lparam):
        if child_hwnd:
            child_hwnds.append(int(child_hwnd))
        return True

    _user32.EnumChildWindows(top_hwnd, _ENUM_CHILD_PROC(_collect), 0)

    clipped = 0
    for child_hwnd in child_hwnds:
        c_rect = _RECT()
        if not _user32.GetWindowRect(child_hwnd, ctypes.byref(c_rect)):
            continue
        if (c_rect.right - c_rect.left) <= 0 or (c_rect.bottom - c_rect.top) <= 0:
            continue
        ox = top_rect.left - c_rect.left
        oy = top_rect.top - c_rect.top
        rgn = _gdi32.CreateRoundRectRgn(ox, oy, ox + phys_w, oy + phys_h, diameter, diameter)
        if rgn:
            if _user32.SetWindowRgn(child_hwnd, rgn, True):
                clipped += 1
            else:
                _gdi32.DeleteObject(rgn)
    return clipped


def _apply_rounded_region(window: webview.Window | None = None, expanded: bool | None = None) -> bool:
    """Clip WinForms Form.Region and all WebView2 child HWNDs to exact rounded corners."""
    target = window or _native_window
    native = getattr(target, "native", None)
    if native is None or os.name != "nt":
        return False

    use_expanded = _is_expanded if expanded is None else bool(expanded)

    try:
        from System import Action, Int64, IntPtr  # type: ignore[import-not-found]
        from System.Drawing import Region  # type: ignore[import-not-found]

        def apply() -> None:
            if getattr(native, "IsDisposed", False) or not getattr(native, "IsHandleCreated", True):
                return

            raw_hwnd = int(native.Handle.ToInt64())
            hwnd = int(_user32.GetAncestor(raw_hwnd, 2) or raw_hwnd)  # GA_ROOT = 2

            # Disable Windows 11 DWM auto-rounding and default outer border.
            no_round = ctypes.c_int(1)  # DWMWCP_DONOTROUND
            _dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(no_round), ctypes.sizeof(no_round))
            no_border = ctypes.c_uint(0xFFFFFFFE)  # DWMWA_COLOR_NONE
            _dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(no_border), ctypes.sizeof(no_border))

            rect = _RECT()
            if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return
            phys_w = max(1, rect.right - rect.left)
            phys_h = max(1, rect.bottom - rect.top)
            scale = _window_scale_factor(target)

            # Collapsed: exact full semicircle pill (diameter == height).
            # Expanded: matches CSS border-radius (22px * 2 * scale).
            diameter = max(2, round(EXPANDED_RADIUS * 2 * scale)) if use_expanded else phys_h
            diameter = min(diameter, phys_w, phys_h)

            # 1. Assign WinForms Form.Region so WinForms owns the clip and won't reset it.
            hrgn = _gdi32.CreateRoundRectRgn(0, 0, phys_w, phys_h, diameter, diameter)
            if hrgn:
                new_region = Region.FromHrgn(IntPtr(Int64(int(hrgn))))
                _gdi32.DeleteObject(hrgn)
                old_region = getattr(native, "Region", None)
                native.Region = new_region
                if old_region is not None:
                    try:
                        old_region.Dispose()
                    except Exception:
                        pass

            # 2. Also clip WebView2's nested child HWNDs (Chrome_WidgetWin / D3D surface).
            child_count = _clip_child_hwnds(hwnd, rect, phys_w, phys_h, diameter)
            print(
                f"[WINDOW] Rounded region applied: {phys_w}x{phys_h} "
                f"d={diameter} expanded={use_expanded} children={child_count}"
            )

        if getattr(native, "InvokeRequired", False):
            native.Invoke(Action(apply))
        else:
            apply()
        return True
    except Exception as error:
        print(f"[WINDOW] Rounded region setup skipped: {error}")
        return False


def _sync_region_after_load(window: webview.Window | None = None, *_args: object, **_kwargs: object) -> None:
    target = window or _native_window
    _apply_rounded_region(target)
    # Re-apply after WebView2 finishes spawning its child Chromium HWNDs.
    threading.Timer(0.15, lambda: _apply_rounded_region(target)).start()
    threading.Timer(0.60, lambda: _apply_rounded_region(target)).start()


def _restore_window_in_place(window: webview.Window) -> None:
    """Bring the island back at its exact current position without moving it."""
    window.show()
    window.restore()
    _apply_rounded_region(window)
    threading.Timer(0.10, lambda: _apply_rounded_region(window)).start()


def _on_resized(
    window: webview.Window | None = None,
    _width: int | None = None,
    _height: int | None = None,
    *_args: object,
    **_kwargs: object,
) -> None:
    target = window or _native_window
    _apply_rounded_region(target)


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
        _restore_window_in_place(window)
        return True

    def set_expanded(self, expanded: bool) -> bool:
        global _is_expanded
        window = _native_window
        if window is None:
            return False
        target_expanded = bool(expanded)
        width, height = (
            (EXPANDED_WIDTH, EXPANDED_HEIGHT)
            if target_expanded
            else (ISLAND_WIDTH, ISLAND_HEIGHT)
        )
        with _resize_lock:
            try:
                _is_expanded = target_expanded
                window.events.resized.clear()
                scale = _window_scale_factor(window)
                native_width = max(1, round(width * scale))
                native_height = max(1, round(height * scale))
                window.resize(native_width, native_height)
                window.events.resized.wait(timeout=0.75)
                _apply_rounded_region(window, expanded=target_expanded)
                threading.Timer(0.08, lambda: _apply_rounded_region(window, expanded=target_expanded)).start()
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
                    _restore_window_in_place(window)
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
    global _native_window, _hotkey_thread, _window_position, _is_expanded
    _enable_dpi_awareness()
    if not UI_FILE.is_file():
        raise FileNotFoundError(f"JARVIS UI is missing: {UI_FILE}")

    _is_expanded = False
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
        min_size=(ISLAND_WIDTH, ISLAND_HEIGHT),
        resizable=False,
        frameless=True,
        easy_drag=False,
        on_top=True,
        shadow=False,
        background_color=WINDOW_BG,
        transparent=False,
        text_select=False,
        zoomable=False,
    )
    _native_window.events.moved += _remember_window_position
    _native_window.events.resized += _on_resized
    _native_window.events.shown += _sync_region_after_load
    _native_window.events.loaded += _sync_region_after_load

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
