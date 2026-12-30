from unittest.mock import Mock

from core import confirmation
from core import live_agent
from skills.system import system


def setup_function():
    confirmation.clear()
    system.set_application_shutdown_callback(None)


def teardown_function():
    confirmation.clear()
    system.set_application_shutdown_callback(None)


def test_lock_calls_lock_handler_without_shutdown(monkeypatch):
    lock = Mock(return_value=True)
    shutdown = Mock(return_value=True)
    monkeypatch.setattr(system, "_is_windows", lambda: True)
    monkeypatch.setattr(system, "_lock", lock)
    monkeypatch.setattr(system, "_shutdown", shutdown)

    result = system.system_action({"action": "lock"})

    assert result is True
    lock.assert_called_once_with()
    shutdown.assert_not_called()


def test_windows_shutdown_requires_confirmation_before_handler(monkeypatch):
    shutdown = Mock(return_value=True)
    monkeypatch.setattr(system, "_is_windows", lambda: True)
    monkeypatch.setattr(system, "_shutdown", shutdown)
    monkeypatch.setattr(system, "speak", lambda _message: None)

    first = system.system_action({"action": "pc_shutdown"})
    assert first["status"] == "confirmation_required"
    shutdown.assert_not_called()

    confirmation.clear()
    without_pending = system.system_action({"action": "pc_shutdown", "confirmed": True})
    assert without_pending["status"] == "confirmation_required"
    shutdown.assert_not_called()

    system.system_action({"action": "pc_shutdown"})
    confirmed = system.system_action({"action": "pc_shutdown", "confirmed": True})
    assert confirmed is True
    shutdown.assert_called_once_with()


def test_jarvis_shutdown_uses_application_callback_not_windows_shutdown(monkeypatch):
    application_shutdown = Mock()
    windows_shutdown = Mock(return_value=True)
    system.set_application_shutdown_callback(application_shutdown)
    monkeypatch.setattr(system, "_shutdown", windows_shutdown)

    result = system.system_action({"action": "terminate_jarvis"})

    assert result is True
    application_shutdown.assert_called_once_with()
    windows_shutdown.assert_not_called()


def test_live_boundary_dispatches_each_system_operation_to_registered_handler(monkeypatch):
    calls = []

    class Registry:
        def has_skill(self, action):
            return action in {"lock", "shutdown", "pc_shutdown", "terminate_jarvis"}

        def execute(self, action, parameters):
            calls.append((action, dict(parameters)))
            if action == "pc_shutdown" and not parameters.get("confirmed"):
                return {"ok": False, "status": "confirmation_required", "action": action}
            return {"ok": True, "status": "reported_success", "action": action}

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    lock = live_agent.execute_live_capability("lock", {})
    shutdown = live_agent.execute_live_capability("shutdown", {})
    terminate = live_agent.execute_live_capability("terminate_jarvis", {})

    assert lock["ok"] is True
    assert shutdown["status"] == "reported_success"
    assert terminate["ok"] is True
    assert calls == [
        ("lock", {"action": "lock"}),
        ("shutdown", {"action": "shutdown"}),
        ("terminate_jarvis", {"action": "terminate_jarvis"}),
    ]
