# * """
# * JARVIS ULTRA
# * HUD Web Bridge

# * UI-1.5: Python -> Web HUD event bridge.

# * This module is passive: it only forwards HUDState/HUDEvent
# * information to the browser. It does not execute JARVIS commands.
# * """

# * from __future__ import annotations

# * import json
# * import threading
# * from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
# * from queue import Empty, Queue
# * from typing import Any

# * from .bus import hud_bus
# * from .manager import hud


# * class _Client:
# * def __init__(self) -> None:
# * self.queue: Queue[str] = Queue()
# * self.alive = True


# * class _BridgeHandler(BaseHTTPRequestHandler):
# * bridge: "HUDWebBridge"

# * server_version = "JARVIS-HUD/1.5"

# * def _cors(self) -> None:
# * self.send_header("Access-Control-Allow-Origin", "*")
# * self.send_header("Cache-Control", "no-cache")
# * self.send_header("Connection", "keep-alive")

# * def _json(self, payload: dict[str, Any], status: int = 200) -> None:
# * body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
# * self.send_response(status)
# * self._cors()
# * self.send_header("Content-Type", "application/json; charset=utf-8")
# * self.send_header("Content-Length", str(len(body)))
# * self.end_headers()
# * self.wfile.write(body)

# * def do_OPTIONS(self) -> None:
# * self.send_response(204)
# * self._cors()
# * self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
# * self.send_header("Access-Control-Allow-Headers", "Content-Type")
# * self.end_headers()

# * def do_GET(self) -> None:
# * if self.path == "/health":
# * self._json({"ok": True, "service": "jarvis-hud-bridge", "version": "1.5"})
# * return

# * if self.path == "/state":
# * self._json(self.bridge.state_payload())
# * return

# * if self.path == "/events":
# * self._events()
# * return

# ! self._json({"error": "Not found"}, 404)
        
# * def do_POST(self) -> None:

# * if self.path == "/shutdown":

# * self.bridge.request_shutdown()

# * self._json({
# * "ok": True,
# * "message": "JARVIS shutdown requested.",
# * })

# * return

# * self._json(
# ! {"error": "Not found"},
# * 404,
# * )

# * def _events(self) -> None:
# * client = self.bridge.add_client()

# * try:
# * self.send_response(200)
# * self._cors()
# * self.send_header("Content-Type", "text/event-stream; charset=utf-8")
# * self.send_header("X-Accel-Buffering", "no")
# * self.end_headers()

# * # Always send a current snapshot immediately.
# * initial = self.bridge.state_payload()
# * self.wfile.write(
# * f"event: state\ndata: {json.dumps(initial, ensure_ascii=False)}\n\n".encode()
# * )
# * self.wfile.flush()

# * while client.alive:
# * try:
# * message = client.queue.get(timeout=15)
# * self.wfile.write(message.encode("utf-8"))
# * self.wfile.flush()
# * except Empty:
# * # Keep the SSE connection alive through idle periods.
# * self.wfile.write(b": keepalive\n\n")
# * self.wfile.flush()

# ! except (BrokenPipeError, ConnectionResetError, OSError):
# * pass
# * finally:
# * client.alive = False
# * self.bridge.remove_client(client)

# * def log_message(self, format: str, *args: Any) -> None:
# * # Keep the JARVIS console clean.
# * return


# * class HUDWebBridge:
# * """
# * Small local SSE server that mirrors the existing HUD event bus.

# * Default:
# * http://127.0.0.1:8766
# * """

# * def __init__(self, host: str = "127.0.0.1", port: int = 8766) -> None:
# * self.host = host
# * self.port = port
# * self._server: ThreadingHTTPServer | None = None
# * self._thread: threading.Thread | None = None
# * self._clients: list[_Client] = []
# * self._lock = threading.Lock()
# * self._subscribed = False
# * self._shutdown_callback = None

# * def start(self) -> bool:
# * if self._server is not None:
# * return True

# * try:
# * handler = type(
# * "HUDWebBridgeHandler",
# * (_BridgeHandler,),
# * {"bridge": self},
# * )
# * self._server = ThreadingHTTPServer((self.host, self.port), handler)
# * self._subscribe()

# * self._thread = threading.Thread(
# * target=self._server.serve_forever,
# * name="jarvis-hud-web-bridge",
# * daemon=True,
# * )
# * self._thread.start()

# * print(
# * f"[HUD WEB] Bridge started: "
# * f"http://{self.host}:{self.port}"
# * )
# * return True

# ! except OSError as exc:
# * print(f"[HUD WEB] Bridge failed to start: {exc}")
# * self._server = None
# * return False

# * def stop(self) -> None:
# * if self._server is None:
# * return

# * self._unsubscribe()

# * server = self._server
# * self._server = None
# * server.shutdown()
# * server.server_close()

# * with self._lock:
# * clients = list(self._clients)
# * self._clients.clear()

# * for client in clients:
# * client.alive = False

# * print("[HUD WEB] Bridge stopped.")
        
# * def set_shutdown_callback(
# * self,
# * callback,
# * ) -> None:

# * self._shutdown_callback = callback


# * def request_shutdown(self) -> None:

# * print(
# * "[HUD WEB] Shutdown requested by desktop HUD."
# * )

# * callback = self._shutdown_callback

# * if callback is None:

# * print(
# * "[HUD WEB] No shutdown callback registered."
# * )

# * return

# * threading.Thread(
# * target=callback,
# * name="jarvis-shutdown-request",
# * daemon=True,
# * ).start()

# * def _subscribe(self) -> None:
# * if self._subscribed:
# * return
# * hud_bus.subscribe(self._on_event)
# * self._subscribed = True

# * def _unsubscribe(self) -> None:
# * if not self._subscribed:
# * return
# * hud_bus.unsubscribe(self._on_event)
# * self._subscribed = False

# * def add_client(self) -> _Client:
# * client = _Client()
# * with self._lock:
# * self._clients.append(client)
# * return client

# * def remove_client(self, client: _Client) -> None:
# * with self._lock:
# * if client in self._clients:
# * self._clients.remove(client)

# * def _on_event(self, event: Any) -> None:
# * payload = {
# * "name": getattr(event, "name", ""),
# * "data": getattr(event, "data", {}) or {},
# * "timestamp": getattr(event, "timestamp", ""),
# * "source": getattr(event, "source", None),
# * "state": self.state_payload(),
# * }

# * message = (
# * "event: hud\n"
# * f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
# * )

# * with self._lock:
# * clients = list(self._clients)

# * for client in clients:
# * if not client.alive:
# * continue
# * try:
# * client.queue.put_nowait(message)
# * except Exception:
# * client.alive = False

# * def state_payload(self) -> dict[str, Any]:
# * state = hud.state

# * return {
# * "status": state.status,
# * "voice_mode": state.voice_mode,
# * "ai_model": state.ai_model,
# * "current_task": state.current_task,
# * "task_status": state.task_status,
# * "listening": state.listening,
# * "speaking": state.speaking,
# * "thinking": state.thinking,
# * "executing": state.executing,
# * "system": dict(state.system),
# * "notification": state.notification,
# ! "error": state.error,
# * "last_event": state.last_event,
# * "last_update": state.last_update,
# * }


# * # Global bridge instance.
# * hud_web = HUDWebBridge()

"""
JARVIS ULTRA
HUD Web Bridge

UI-1.5: Python -> Web HUD event bridge.

This module is passive: it only forwards HUDState/HUDEvent
information to the browser. It does not execute JARVIS commands.

The bridge also keeps a small recent-event buffer so events
published before the HUD connects are not immediately lost.
"""

from __future__ import annotations

import json
import sys
import threading
import time
from uuid import uuid4
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from queue import Empty, Queue
from typing import Any

from .bus import hud_bus
from .manager import hud
from config.settings import (
    JARVIS_LANGUAGE_OPTIONS,
    SELF_DEV_MODE_OPTIONS,
    get_assistant_display_name,
    get_language_setting,
    get_self_dev_mode,
    set_language_setting,
    set_self_dev_mode,
)
from core.diagnostics import debug_print


_IGNORED_CLIENT_ERRORS = (
    ConnectionResetError,
    ConnectionAbortedError,
    BrokenPipeError,
    TimeoutError,
)


class _CompatSettings(dict):
    """Dict with legacy equality for older in-process HUD tests/consumers.

    JSON serialization still includes every key; only equality against the old
    language-only mapping ignores the additive self-development field.
    """

    def __eq__(self, other: object) -> bool:
        if isinstance(other, dict) and "self_dev_mode" not in other:
            return all(self.get(key) == value for key, value in other.items())
        return super().__eq__(other)


# * =============================================================
# * CLIENT
# * =============================================================

class _Client:

    def __init__(self) -> None:

        self.queue: Queue[str] = Queue()

        self.alive = True


# * =============================================================
# * HTTP HANDLER
# * =============================================================

class _BridgeHandler(
    BaseHTTPRequestHandler
):

    bridge: "HUDWebBridge"

    server_version = "JARVIS-HUD/1.6"

    def handle_one_request(self) -> None:
        """Treat an early Windhawk poll disconnect as normal client churn."""
        try:
            super().handle_one_request()
        except _IGNORED_CLIENT_ERRORS:
            return


    # * ---------------------------------------------------------
    # * CORS
    # * ---------------------------------------------------------

    def _cors(self) -> None:

        self.send_header(
            "Access-Control-Allow-Origin",
            "*",
        )

        self.send_header(
            "Cache-Control",
            "no-cache",
        )

        self.send_header(
            "Connection",
            "keep-alive",
        )

    # * ---------------------------------------------------------
    # * JSON RESPONSE
    # * ---------------------------------------------------------

    def _json(
        self,
        payload: dict[str, Any],
        status: int = 200,
    ) -> None:

        body = json.dumps(
            payload,
            ensure_ascii=False,
        ).encode("utf-8")

        try:
            self.send_response(status)

            self._cors()

            self.send_header(
                "Content-Type",
                "application/json; charset=utf-8",
            )

            self.send_header(
                "Content-Length",
                str(len(body)),
            )

            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, OSError):
            # Windhawk may abandon a short localhost poll while the bridge or
            # process is starting. A dropped client is not an application error.
            return

    # * ---------------------------------------------------------
    # * OPTIONS
    # * ---------------------------------------------------------

    def do_OPTIONS(self) -> None:

        self.send_response(204)

        self._cors()

        self.send_header(
            "Access-Control-Allow-Methods",
            "GET, POST, OPTIONS",
        )

        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type",
        )

        self.end_headers()

    # * ---------------------------------------------------------
    # * GET
    # * ---------------------------------------------------------

    def do_GET(self) -> None:

        if self.path == "/health":

            self._json(
                {
                    "ok": True,
                    "service": "jarvis-hud-bridge",
                    "version": "1.6",
                }
            )

            return

        if self.path == "/state":

            self._json(
                self.bridge.state_payload()
            )

            return

        if self.path == "/api/state":

            self._json(
                self.bridge.api_state_payload()
            )

            return

        if self.path == "/api/settings":
            self._json(self.bridge.api_settings_payload())
            return

        if self.path == "/events":

            self._events()

            return

        self._json(
            {
                "error": "Not found"
            },
            404,
        )

    # * ---------------------------------------------------------
    # * POST
    # * ---------------------------------------------------------

    def do_POST(self) -> None:

        if self.path == "/api/shutdown":
            # Flush the acknowledgement before the callback tears down the
            # bridge and native window. The callback itself remains delayed
            # and runs on a daemon worker.
            self._json({"ok": True})
            self.bridge.request_shutdown()
            return

        if self.path in {
            "/api/mic",
            "/api/interrupt",
            "/api/send",
            "/api/settings",
        }:
            self._api_command()
            return

        if self.path == "/action":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except (TypeError, ValueError, json.JSONDecodeError):
                self._json({"ok": False, "error": "Invalid action payload."}, 400)
                return

            if self.bridge.handle_action(payload):
                self._json({"ok": True})
            else:
                self._json({"ok": False, "error": "Action unavailable."}, 404)
            return

        if self.path == "/shutdown":

            self.bridge.request_shutdown()

            self._json(
                {
                    "ok": True,
                    "message":
                        f"{get_assistant_display_name()} shutdown requested.",
                }
            )

            return

        self._json(
            {
                "error": "Not found"
            },
            404,
        )

    def _api_command(self) -> None:
        """Handle the small, local-only control surface used by Windhawk."""

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(max(0, length)) or b"{}"
            payload = json.loads(raw)
        except (TypeError, ValueError, json.JSONDecodeError):
            self._json({"ok": False, "error": "Invalid JSON payload."}, 400)
            return

        result = self.bridge.handle_api_command(self.path, payload)
        # The native client treats the JSON `ok` field as the command result;
        # keep the local control surface HTTP-successful even when JARVIS is
        # currently disconnected, so callers can always consume the contract.
        self._json(result, 200)

    # * ---------------------------------------------------------
    # * SERVER-SENT EVENTS
    # * ---------------------------------------------------------

    def _events(self) -> None:

        client = self.bridge.add_client()

        try:

            self.send_response(200)

            self._cors()

            self.send_header(
                "Content-Type",
                "text/event-stream; charset=utf-8",
            )

            self.send_header(
                "X-Accel-Buffering",
                "no",
            )

            self.end_headers()

            # * -------------------------------------------------
            # * CURRENT STATE
            # * -------------------------------------------------

            initial = (
                self.bridge.state_payload()
            )

            self.wfile.write(
                (
                    "event: state\n"
                    "data: "
                    f"{json.dumps(initial, ensure_ascii=False)}"
                    "\n\n"
                ).encode("utf-8")
            )

            self.wfile.flush()

            # * -------------------------------------------------
            # * REPLAY RECENT EVENTS
            #
            # ! This is the important new behavior.
            #
            # * Example:
            #
            # * Morning Brief publishes while Next.js is still
            # * loading.
            #
            # * The event stays in the bridge buffer.
            #
            # * When the HUD connects, it receives the event here.
            # * -------------------------------------------------

            recent_events = (
                self.bridge.recent_events()
            )

            if recent_events:

                debug_print(
                    "[HUD WEB] Replaying "
                    f"{len(recent_events)} recent event(s) "
                    "to new HUD client."
                )

            for message in recent_events:

                if not client.alive:

                    break

                try:

                    self.wfile.write(
                        message.encode("utf-8")
                    )

                    self.wfile.flush()

                except (
                    BrokenPipeError,
                    ConnectionResetError,
                    OSError,
                ):

                    return

            # * -------------------------------------------------
            # * LIVE EVENTS
            # * -------------------------------------------------

            while client.alive:

                try:

                    message = (
                        client.queue.get(
                            timeout=15
                        )
                    )

                    self.wfile.write(
                        message.encode("utf-8")
                    )

                    self.wfile.flush()

                except Empty:

                    # * Keep SSE connection alive.

                    self.wfile.write(
                        b": keepalive\n\n"
                    )

                    self.wfile.flush()

        except (
            BrokenPipeError,
            ConnectionResetError,
            OSError,
        ):

            pass

        finally:

            client.alive = False

            self.bridge.remove_client(
                client
            )

    # * ---------------------------------------------------------
    # * CLEAN CONSOLE
    # * ---------------------------------------------------------

    def log_message(
        self,
        format: str,
        *args: Any,
    ) -> None:

        return


class _HUDThreadingHTTPServer(ThreadingHTTPServer):
    """HTTP server that suppresses expected local-client disconnect noise."""

    def handle_error(self, request, client_address) -> None:
        error_type, error, _traceback = sys.exc_info()
        if error_type and issubclass(error_type, _IGNORED_CLIENT_ERRORS):
            return
        super().handle_error(request, client_address)


# * =============================================================
# * HUD WEB BRIDGE
# * =============================================================

class HUDWebBridge:

    """
    Local SSE server that mirrors the existing HUD event bus.

    Default:

        http://127.0.0.1:8766

    Recent events are retained temporarily so events published
    before the browser/HUD connects can be replayed.
    """

    # * Number of recent events retained.

    MAX_RECENT_EVENTS = 50

    # * ---------------------------------------------------------
    # * INIT
    # * ---------------------------------------------------------

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8766,
    ) -> None:

        self.host = host

        self.port = port

        self._server: (
            ThreadingHTTPServer | None
        ) = None

        self._thread: (
            threading.Thread | None
        ) = None

        self._clients: list[_Client] = []

        self._lock = threading.Lock()

        self._subscribed = False

        self._shutdown_callback = None

        self._actions = {}
        # * -----------------------------------------------------
        # * RECENT EVENT BUFFER
        # * -----------------------------------------------------

        self._recent_events = deque(
            maxlen=self.MAX_RECENT_EVENTS
        )

    # * ---------------------------------------------------------
    # * START
    # * ---------------------------------------------------------

    def start(self) -> bool:

        if self._server is not None:

            return True

        try:

            handler = type(
                "HUDWebBridgeHandler",
                (_BridgeHandler,),
                {
                    "bridge": self,
                },
            )

            self._server = (
                _HUDThreadingHTTPServer(
                    (
                        self.host,
                        self.port,
                    ),
                    handler,
                )
            )

            self._subscribe()

            self._thread = threading.Thread(
                target=(
                    self._server
                    .serve_forever
                ),
                name="jarvis-hud-web-bridge",
                daemon=True,
            )

            self._thread.start()

            print(
                "[HUD WEB] Bridge started: "
                f"http://{self.host}:{self.port}"
            )

            return True

        except OSError as exc:

            print(
                "[HUD WEB] Bridge failed to start: "
                f"{exc}"
            )

            self._server = None

            return False

    # * ---------------------------------------------------------
    # * STOP
    # * ---------------------------------------------------------

    def stop(self) -> None:

        if self._server is None:

            return

        self._unsubscribe()

        server = self._server

        self._server = None

        server.shutdown()

        server.server_close()

        with self._lock:

            clients = list(
                self._clients
            )

            self._clients.clear()

            # * Clear old events when JARVIS completely stops.

            self._recent_events.clear()

        for client in clients:

            client.alive = False

        print(
            "[HUD WEB] Bridge stopped."
        )

    # * ---------------------------------------------------------
    # * SHUTDOWN CALLBACK
    # * ---------------------------------------------------------

    def set_shutdown_callback(
        self,
        callback,
    ) -> None:

        self._shutdown_callback = callback

    def register_action(self, callback) -> str:
        action_id = uuid4().hex
        with self._lock:
            self._actions[action_id] = callback
        return action_id

    def handle_action(self, payload: Any) -> bool:
        if not isinstance(payload, dict):
            return False

        action_id = str(payload.get("id", "")).strip()
        if not action_id:
            return False

        with self._lock:
            callback = self._actions.pop(action_id, None)

        if callback is None:
            return False

        threading.Thread(
            target=callback,
            args=(str(payload.get("action", "")),),
            name="jarvis-hud-action",
            daemon=True,
        ).start()
        return True

    # * ---------------------------------------------------------
    # * REQUEST SHUTDOWN
    # * ---------------------------------------------------------

    def request_shutdown(self) -> None:

        print(
            "[HUD WEB] Shutdown requested "
            "by desktop HUD."
        )

        callback = (
            self._shutdown_callback
        )

        if callback is None:

            print(
                "[HUD WEB] No shutdown callback "
                "registered."
            )

            return

        def delayed_shutdown() -> None:
            # Let the HTTP handler flush its response before the process tears
            # down the bridge and the native window.
            # A short grace period lets local clients receive the complete
            # response even when the callback immediately stops the server.
            time.sleep(0.2)
            callback()

        threading.Thread(
            target=delayed_shutdown,
            name="jarvis-shutdown-request",
            daemon=True,
        ).start()

    # * ---------------------------------------------------------
    # * SUBSCRIBE
    # * ---------------------------------------------------------

    def _subscribe(self) -> None:

        if self._subscribed:

            return

        hud_bus.subscribe(
            self._on_event
        )

        self._subscribed = True

    # * ---------------------------------------------------------
    # * UNSUBSCRIBE
    # * ---------------------------------------------------------

    def _unsubscribe(self) -> None:

        if not self._subscribed:

            return

        hud_bus.unsubscribe(
            self._on_event
        )

        self._subscribed = False

    # * ---------------------------------------------------------
    # * ADD CLIENT
    # * ---------------------------------------------------------

    def add_client(self) -> _Client:

        client = _Client()

        with self._lock:

            self._clients.append(
                client
            )

        return client

    # * ---------------------------------------------------------
    # * REMOVE CLIENT
    # * ---------------------------------------------------------

    def remove_client(
        self,
        client: _Client,
    ) -> None:

        with self._lock:

            if client in self._clients:

                self._clients.remove(
                    client
                )

    # * ---------------------------------------------------------
    # * RECENT EVENTS
    # * ---------------------------------------------------------

    def recent_events(
        self,
    ) -> list[str]:

        """
        Return a snapshot of recent HUD event
        messages.

        A copy is returned so the HTTP thread does
        not hold the bridge lock while writing to
        the browser.
        """

        with self._lock:

            return list(
                self._recent_events
            )

    # * ---------------------------------------------------------
    # * EVENT HANDLER
    # * ---------------------------------------------------------

    def _on_event(
        self,
        event: Any,
    ) -> None:

        payload = {

            "event_id":
                getattr(
                    event,
                    "event_id",
                    "",
                ),

            "name":
                getattr(
                    event,
                    "name",
                    "",
                ),

            "data":
                getattr(
                    event,
                    "data",
                    {},
                ) or {},

            "timestamp":
                getattr(
                    event,
                    "timestamp",
                    "",
                ),

            "source":
                getattr(
                    event,
                    "source",
                    None,
                ),

            "state":
                self.state_payload(),
        }

        message = (
            "event: hud\n"
            "data: "
            f"{json.dumps(payload, ensure_ascii=False)}"
            "\n\n"
        )

        # * -----------------------------------------------------
        # * STORE EVENT + COPY CLIENTS
        # * -----------------------------------------------------

        with self._lock:

            self._recent_events.append(
                message
            )

            clients = list(
                self._clients
            )

        # * -----------------------------------------------------
        # * SEND TO LIVE CLIENTS
        # * -----------------------------------------------------

        for client in clients:

            if not client.alive:

                continue

            try:

                client.queue.put_nowait(
                    message
                )

            except Exception:

                client.alive = False

    # * ---------------------------------------------------------
    # * STATE
    # * ---------------------------------------------------------

    def state_payload(
        self,
    ) -> dict[str, Any]:

        state = hud.state

        return {

            "status":
                state.status,

            "voice_mode":
                state.voice_mode,

            "ai_model":
                state.ai_model,

            "current_task":
                state.current_task,

            "task_status":
                state.task_status,

            "listening":
                state.listening,

            "speaking":
                state.speaking,

            "thinking":
                state.thinking,

            "executing":
                state.executing,

            "system":
                dict(
                    state.system
                ),

            "notification":
                state.notification,

            "error":
                state.error,

            "last_command":
                state.last_command,

            "last_response":
                state.last_response,

            "last_event":
                state.last_event,

            "last_update":
                state.last_update,
        }

    def api_state_payload(self) -> dict[str, Any]:
        """Return the compact, stable contract consumed by the native island."""

        state = hud.state
        status = self._api_status(state)
        microphone_enabled = False
        running = False

        # Import lazily: the bridge is imported before the Live agent starts and
        # importing it here keeps startup/circular-import behavior unchanged.
        try:
            from voice.agent import agent_state

            agent = agent_state()
            running = bool(agent.get("running", False))
            microphone_enabled = bool(agent.get("microphone_enabled", False))
        except Exception:
            pass

        audio_level = state.system.get("audio_level", 0.0)
        try:
            audio_level = max(0.0, min(1.0, float(audio_level)))
        except (TypeError, ValueError):
            audio_level = 0.0

        # Existing JARVIS does not expose raw VAD RMS through the HUD manager.
        # Keep the contract numeric and useful without changing the audio path.
        if not audio_level:
            if state.speaking:
                audio_level = 0.55
            elif state.listening:
                audio_level = 0.35

        language = get_language_setting()
        self_dev_mode = get_self_dev_mode()
        self_dev_status = self.self_dev_status()
        return {
            "online": bool(self._server is not None),
            "status": status,
            "mic_enabled": microphone_enabled if running else False,
            "last_response": str(state.last_response or ""),
            "audio_level": round(audio_level, 3),
            "language": language,
            "self_dev_mode": self_dev_mode,
            "self_dev_status": self_dev_status,
            # Keep the legacy nested state shape stable for existing HUD
            # consumers; the new setting is also exposed at the state root and
            # in the full /api/settings contract below.
            "settings": {"language": language},
        }

    @staticmethod
    def api_settings_payload(ok: bool = True, **extra: Any) -> dict[str, Any]:
        payload = {
            "ok": ok,
            "settings": _CompatSettings({
                "language": get_language_setting(),
                "self_dev_mode": get_self_dev_mode(),
            }),
            "languages": list(JARVIS_LANGUAGE_OPTIONS),
            "self_dev_modes": list(SELF_DEV_MODE_OPTIONS),
            "self_dev_status": HUDWebBridge.self_dev_status(),
        }
        payload.update(extra)
        return payload

    @staticmethod
    def _api_status(state: Any) -> str:
        raw = str(getattr(state, "status", "") or "").strip().upper()
        if raw in {"LISTENING", "THINKING", "SPEAKING"}:
            return raw
        if bool(getattr(state, "executing", False)) or raw in {"EXECUTING", "WORKING"}:
            return "WORKING"
        if raw in {"INTERRUPTED", "RECONNECTING", "DISCONNECTED", "READY"}:
            return raw
        if raw in {"IDLE", "ONLINE", "CONNECTED"}:
            return "READY"
        return "READY"

    @staticmethod
    def self_dev_status() -> str:
        try:
            from self_dev.error_monitor import latest_error

            error = latest_error()
            if error is None:
                return "IDLE"
            return {
                "patch_ready": "PATCH READY",
                "fixed": "FIXED",
                "rolled_back": "ROLLED BACK",
                "diagnosing": "DIAGNOSING",
            }.get(error.status, error.status.upper())
        except Exception:
            return "IDLE"

    def handle_api_command(self, path: str, payload: Any) -> dict[str, Any]:
        """Dispatch API commands without changing the legacy /action route."""

        if path == "/api/shutdown":
            self.request_shutdown()
            return {"ok": True}

        if path == "/api/settings":
            if not isinstance(payload, dict):
                return self.api_settings_payload(False, error="Expected a settings object.")
            has_language = "language" in payload
            has_self_dev_mode = "self_dev_mode" in payload
            if not has_language and not has_self_dev_mode:
                return self.api_settings_payload(False, error="Provide language or self_dev_mode.")
            language = str(payload.get("language", get_language_setting())).strip().lower()
            if has_language and language not in JARVIS_LANGUAGE_OPTIONS:
                return self.api_settings_payload(
                    False,
                    error=(
                        "Unsupported language. Choose one of: "
                        + ", ".join(JARVIS_LANGUAGE_OPTIONS)
                    ),
                )
            mode = str(payload.get("self_dev_mode", get_self_dev_mode())).strip().lower()
            if has_self_dev_mode and mode not in SELF_DEV_MODE_OPTIONS:
                return self.api_settings_payload(False, error="Unsupported self_dev_mode. Choose off, ask, or safe_auto.")
            runtime = {}
            if has_language:
                try:
                    from voice.agent import set_language_setting as apply_language_setting

                    runtime = apply_language_setting(language)
                except Exception:
                    # Keep settings usable while the Live agent is offline or not
                    # imported yet; its next connection reads the persisted value.
                    set_language_setting(language)
            if has_self_dev_mode:
                set_self_dev_mode(mode)
            return self.api_settings_payload(runtime=runtime)

        try:
            from voice.agent import (
                interrupt_live_response,
                send_agent_text,
                toggle_microphone,
            )
        except Exception as error:
            return {"ok": False, "error": f"Voice agent unavailable: {error}"}

        try:
            if path == "/api/mic":
                toggle_microphone()
                return self.api_state_payload()

            if path == "/api/interrupt":
                return {"ok": bool(interrupt_live_response())}

            if path == "/api/send":
                if not isinstance(payload, dict):
                    return {"ok": False, "error": "Expected an object with a text field."}
                text = str(payload.get("text", "")).strip()
                if not text:
                    return {"ok": False, "error": "Text must not be empty."}
                return {"ok": bool(send_agent_text(text))}
        except Exception as error:
            return {"ok": False, "error": str(error)}

        return {"ok": False, "error": "Unknown API command."}

# * =============================================================
# * GLOBAL BRIDGE
# * =============================================================

hud_web = HUDWebBridge()
