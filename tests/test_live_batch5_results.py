"""Result propagation regressions for Batch 5 non-Android list actions."""

from core import live_agent


def test_batch5_handlers_return_truthful_structured_results(monkeypatch, tmp_path):
    from skills.files import recent
    from skills.memory import reminders
    from skills.communication import whatsapp

    spoken = []
    monkeypatch.setattr(recent, "speak", spoken.append)
    monkeypatch.setattr(recent.Path, "home", staticmethod(lambda: tmp_path))
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    first = downloads / "first.txt"
    first.write_text("first", encoding="utf-8")
    recent_result = recent.recent({})
    assert recent_result["ok"] is True
    assert recent_result["count"] == 1
    assert str(first) in recent_result["items"]

    monkeypatch.setattr(reminders, "_load_reminders", lambda: [
        {"id": 4, "text": "test", "completed": False},
        {"id": 5, "text": "done", "completed": True},
    ])
    monkeypatch.setattr(reminders, "speak", spoken.append)
    reminder_result = reminders.list_reminders({})
    assert reminder_result == {
        "ok": True,
        "status": "reported_success",
        "action": "list_reminders",
        "items": [{"id": 4, "text": "test", "completed": False}],
        "count": 1,
    }

    monkeypatch.setattr(whatsapp, "_load_scheduled_whatsapp", lambda: [
        {"id": 8, "contact": "test", "message": "hello", "send_at": "2099-01-01T00:00:00", "completed": False},
    ])
    monkeypatch.setattr(whatsapp, "speak", spoken.append)
    whatsapp_result = whatsapp.list_scheduled_whatsapp({})
    assert whatsapp_result["ok"] is True
    assert whatsapp_result["count"] == 1
    assert whatsapp_result["items"][0]["id"] == 8


def test_batch5_recent_files_reports_unavailable_without_claiming_success(monkeypatch, tmp_path):
    from skills.files import recent

    monkeypatch.setattr(recent.Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.setattr(recent, "speak", lambda _text: None)
    result = recent.recent({})
    assert result["ok"] is False
    assert result["status"] == "unavailable"


def test_batch5_live_declarations_preserve_result_payloads(monkeypatch):
    actions = {"recent_files", "list_reminders", "list_scheduled_whatsapp"}

    class Registry:
        def has_skill(self, action):
            return action in actions

        def list_skills(self):
            return sorted(actions)

        def get_skill_category(self, _action):
            return "test"

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    calls = []
    for action in sorted(actions):
        result = live_agent.execute_live_capability(
            action,
            {},
            executor=lambda name, values: calls.append((name, dict(values)))
            or {"ok": True, "status": "reported_success", "items": [1], "count": 1},
        )
        assert result["ok"] is True
        assert result["items"] == [1]
        assert result["count"] == 1
    assert [name for name, _ in calls] == sorted(actions)
