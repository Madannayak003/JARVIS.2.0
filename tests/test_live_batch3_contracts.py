"""Safe structured Live contract coverage for the third repair batch.

These tests stop at the existing executor boundary. They do not open browsers,
use cameras, send messages, persist reminders/schedules, or call GitHub.
"""

from core import live_agent


BATCH3 = {
    "battery": {},
    "browser_open_result": {"url": "https://example.invalid/result"},
    "browser_read_page": {"max_chars": 2000},
    "cancel_reminder": {"id": 1},
    "cancel_schedule": {"id": 1},
    "cancel_scheduled_whatsapp": {"id": 1},
    "capture": {},
    "create_reminder": {"text": "test reminder", "remind_at": "2099-01-01T00:00:00"},
    "create_schedule": {"command": "time", "run_at": "2099-01-01T00:00:00"},
    "github_search": {"query": "jarvis"},
}


def test_batch3_structured_actions_validate_and_propagate(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action in BATCH3

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    calls = []

    for action, payload in BATCH3.items():
        result = live_agent.execute_live_capability(
            action,
            payload,
            invocation_id="batch3-test" if action == "create_reminder" else None,
            executor=lambda name, values: calls.append((name, dict(values)))
            or {"ok": True, "status": "mocked_success", "action": name},
        )
        assert result["ok"] is True
        assert result["status"] == "mocked_success"
        assert result["action"] == action

    assert [name for name, _ in calls] == list(BATCH3)
    reminder_payload = dict(calls[7][1])
    assert reminder_payload["_invocation_id"] == "batch3-test"


def test_batch3_required_arguments_are_rejected_before_executor(monkeypatch):
    class Registry:
        def has_skill(self, _action):
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    called = []
    for action in ("cancel_reminder", "cancel_schedule", "github_search"):
        result = live_agent.execute_live_capability(
            action, {}, executor=lambda *args: called.append(args)
        )
        assert result["status"] == "invalid_arguments"
    assert called == []
