from __future__ import annotations

import sys
import threading
import types
from unittest.mock import Mock

import pytest


def _module(name: str, **attributes):
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    return module


@pytest.fixture
def main_module(monkeypatch):
    """Load main.py with startup-only dependencies isolated from the test."""

    hud_web = types.SimpleNamespace()
    hud_runtime = types.SimpleNamespace()
    hud_integration = types.SimpleNamespace(
        voice_mode=staticmethod(lambda *_args, **_kwargs: None),
    )
    dashboard_server = type("DashboardServer", (), {})

    dependencies = {
        "skills.loader": _module("skills.loader", load_all=lambda: {}),
        "ai.memory": _module("ai.memory", init_memory=lambda: None),
        "core.services": _module(
            "core.services",
            start_all=lambda: None,
            stop_all=lambda: None,
        ),
        "core.core_state": _module(
            "core.core_state",
            mark_core_ready=lambda: None,
            wait_for_core=lambda: None,
        ),
        "hud.integration": _module("hud.integration", HUDIntegration=hud_integration),
        "hud.runtime": _module("hud.runtime", hud_runtime=hud_runtime),
        "hud.web_bridge": _module("hud.web_bridge", hud_web=hud_web),
        "dashboard.server": _module("dashboard.server", DashboardServer=dashboard_server),
    }

    for name, module in dependencies.items():
        monkeypatch.setitem(sys.modules, name, module)

    monkeypatch.setitem(
        sys.modules,
        "config.settings",
        _module(
            "config.settings",
            get_assistant_display_name=lambda: "JARVIS",
        ),
    )
    sys.modules.pop("main", None)

    import main

    yield main
    sys.modules.pop("main", None)


def test_successful_background_agent_start_does_not_request_shutdown(main_module, monkeypatch):
    started = threading.Event()
    fake_agent = _module(
        "voice.agent",
        start_agent=lambda: started.set(),
    )
    monkeypatch.setitem(sys.modules, "voice.agent", fake_agent)
    monkeypatch.setattr(main_module, "wait_for_core", lambda: None)
    monkeypatch.setattr(main_module, "debug_print", lambda *_args, **_kwargs: None)
    request_shutdown = Mock()
    monkeypatch.setattr(main_module, "request_jarvis_shutdown", request_shutdown)

    main_module._shutdown_event.clear()
    thread = threading.Thread(target=main_module.run_voice_engine)
    thread.start()

    assert started.wait(timeout=1)
    assert thread.is_alive()
    request_shutdown.assert_not_called()

    main_module._shutdown_event.set()
    thread.join(timeout=1)

    assert not thread.is_alive()
    request_shutdown.assert_not_called()


def test_agent_start_failure_reports_error_and_requests_shutdown(main_module, monkeypatch, capsys):
    def fail_start():
        raise RuntimeError("Live unavailable")

    fake_agent = _module(
        "voice.agent",
        start_agent=fail_start,
    )
    monkeypatch.setitem(sys.modules, "voice.agent", fake_agent)
    monkeypatch.setattr(main_module, "wait_for_core", lambda: None)
    monkeypatch.setattr(main_module, "debug_print", lambda *_args, **_kwargs: None)
    request_shutdown = Mock()
    monkeypatch.setattr(main_module, "request_jarvis_shutdown", request_shutdown)

    main_module._shutdown_event.clear()
    main_module.run_voice_engine()

    assert "Live unavailable" in capsys.readouterr().out
    request_shutdown.assert_called_once_with()
