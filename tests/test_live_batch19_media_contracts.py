"""Safe mocked Live-boundary coverage for Batch 19 WhatsApp media results."""

from pathlib import Path

from core import live_agent


def _live_call(monkeypatch, action, handler, payload):
    class Registry:
        def has_skill(self, name):
            return name == action

        def execute(self, name, values):
            return handler(values)

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])
    return live_agent.execute_live_capability(action, payload)


def test_batch19_whatsapp_media_reports_missing_assets_and_send_failures(monkeypatch, tmp_path):
    from skills.communication import whatsapp

    monkeypatch.setattr(whatsapp, "is_live_execution", lambda: True)
    monkeypatch.setattr(whatsapp, "resolve_contact", lambda _value: "friend")
    monkeypatch.setattr(whatsapp, "speak", lambda _message: None)
    monkeypatch.setattr(whatsapp, "latest_photo", lambda: None)
    monkeypatch.setattr(whatsapp, "latest_screenshot", lambda: None)

    no_photo = _live_call(monkeypatch, "whatsapp_send_latest_photo", whatsapp.whatsapp_send_latest_photo, {"contact": "friend"})
    no_screenshot = _live_call(monkeypatch, "whatsapp_send_latest_screenshot", whatsapp.whatsapp_send_latest_screenshot, {"contact": "friend"})
    assert no_photo["status"] == "unavailable"
    assert no_screenshot["status"] == "unavailable"

    file_path = tmp_path / "report.txt"
    file_path.write_text("mock", encoding="utf-8")
    monkeypatch.setattr(whatsapp, "find_file", lambda _value: [file_path])
    monkeypatch.setattr(whatsapp, "send_file", lambda _contact, _path: False)
    failed = _live_call(monkeypatch, "whatsapp_send_file", whatsapp.whatsapp_send_file, {"contact": "friend", "filename": "report"})
    assert failed["ok"] is False
    assert failed["status"] == "failed"


def test_batch19_whatsapp_file_selection_reports_state_and_success(monkeypatch, tmp_path):
    from skills.communication import whatsapp

    monkeypatch.setattr(whatsapp, "is_live_execution", lambda: True)
    monkeypatch.setattr(whatsapp, "speak", lambda _message: None)
    monkeypatch.setattr(whatsapp, "get_files", lambda: None)
    missing = _live_call(monkeypatch, "whatsapp_send_selected_file", whatsapp.whatsapp_send_selected_file, {"index": 0})
    assert missing["status"] == "invalid_state"

    file_path = tmp_path / "report.txt"
    file_path.write_text("mock", encoding="utf-8")
    monkeypatch.setattr(whatsapp, "get_files", lambda: {"contact": "friend", "files": [file_path]})
    monkeypatch.setattr(whatsapp, "send_file", lambda _contact, _path: True)
    monkeypatch.setattr(whatsapp, "clear_files", lambda: None)
    sent = _live_call(monkeypatch, "whatsapp_send_selected_file", whatsapp.whatsapp_send_selected_file, {"index": 0})
    assert sent["ok"] is True
    assert sent["status"] == "reported_success"
