"""Safe mocked Live-boundary coverage for Batch 18 repairs."""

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


def test_batch18_schemas_validate_screenshot_and_home_automation(monkeypatch, tmp_path):
    from skills.screen import screenshot_ai
    from skills.automation import home_automation

    monkeypatch.setattr(screenshot_ai, "is_live_execution", lambda: True)
    screenshot_path = tmp_path / "shot.png"
    screenshot_path.write_bytes(b"mock")
    monkeypatch.setattr(screenshot_ai, "SCREENSHOTS", tmp_path)
    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    names = {item["name"] for item in declarations}
    assert "jarvis_capability__screenshot_ai" in names
    assert "jarvis_capability__home_automation" in names

    invalid = live_agent.execute_live_capability("home_automation", {})
    assert invalid["status"] == "invalid_arguments"

    unsupported = _live_call(monkeypatch, "screenshot_ai", screenshot_ai.screenshot_ai, {})
    assert unsupported["ok"] is False
    assert unsupported["status"] == "unsupported"

    monkeypatch.setattr(home_automation, "control_device", lambda device, state: True)
    result = _live_call(monkeypatch, "home_automation", home_automation.home_automation, {"command": "turn_on", "device": "light"})
    assert result["ok"] is True
    assert "turned on" in result["message"]


def test_batch18_whatsapp_send_reports_needs_input_and_send_failure(monkeypatch):
    from skills.communication import whatsapp

    monkeypatch.setattr(whatsapp, "is_live_execution", lambda: True)
    monkeypatch.setattr(whatsapp, "speak", lambda _message: None)
    monkeypatch.setattr(whatsapp, "set_pending_message", lambda _message: None)
    monkeypatch.setattr(whatsapp, "set_contact", lambda _contact: None)

    missing_contact = _live_call(monkeypatch, "whatsapp_send_message", whatsapp.whatsapp_send_message, {"contact": "", "message": "hello"})
    assert missing_contact["ok"] is False
    assert missing_contact["status"] == "invalid_arguments"

    monkeypatch.setattr(whatsapp, "resolve_contact", lambda _contact: "friend")
    missing_message = _live_call(monkeypatch, "whatsapp_send_message", whatsapp.whatsapp_send_message, {"contact": "friend", "message": ""})
    assert missing_message["ok"] is False
    assert missing_message["status"] == "invalid_arguments"

    monkeypatch.setattr(whatsapp, "resolve_contact", lambda _contact: None)
    needs_contact = whatsapp.whatsapp_send_message({"contact": "", "message": "hello"})
    assert needs_contact["status"] == "needs_input"

    monkeypatch.setattr(whatsapp, "resolve_contact", lambda _contact: "friend")
    monkeypatch.setattr(whatsapp, "send_message", lambda _contact, _message: False)
    failed = _live_call(monkeypatch, "whatsapp_send_message", whatsapp.whatsapp_send_message, {"contact": "friend", "message": "hello"})
    assert failed["ok"] is False
    assert failed["status"] == "failed"

    monkeypatch.setattr(whatsapp, "send_message", lambda _contact, _message: True)
    sent = _live_call(monkeypatch, "whatsapp_send_message", whatsapp.whatsapp_send_message, {"contact": "friend", "message": "hello"})
    assert sent["ok"] is True
    assert sent["status"] == "reported_success"


def test_batch18_whatsapp_open_close_preserve_truthful_boundary(monkeypatch):
    from skills.communication import whatsapp

    monkeypatch.setattr(whatsapp, "speak", lambda _message: None)
    monkeypatch.setattr(whatsapp, "open_whatsapp", lambda: True)
    opened = _live_call(monkeypatch, "whatsapp_open", whatsapp.whatsapp_open, {})
    assert opened["ok"] is True

    monkeypatch.setattr(whatsapp, "open_whatsapp", lambda: False)
    failed_open = _live_call(monkeypatch, "whatsapp_open", whatsapp.whatsapp_open, {})
    assert failed_open["ok"] is False
    assert failed_open["status"] == "failed"

    closed = []
    monkeypatch.setattr(whatsapp, "close_whatsapp", lambda: closed.append(True) or True)
    result = _live_call(monkeypatch, "whatsapp_close", whatsapp.whatsapp_close, {})
    assert result["ok"] is True
    assert closed == [True]
