"""Safe mocked Live-boundary coverage for Batch 17 capability repairs."""

from datetime import datetime, timedelta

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


def test_batch17_new_schemas_validate_and_dispatch(monkeypatch):
    from skills.browser_control import browser_controls
    from skills.media import image_generation
    from skills.communication import email

    monkeypatch.setattr(browser_controls.browser, "close", lambda: {"closed": True})
    monkeypatch.setattr(image_generation, "speak", lambda _message: None)
    monkeypatch.setattr(email, "speak", lambda _message: None)
    monkeypatch.setattr(email, "start_email_draft", lambda recipient: {"draft": recipient})

    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    names = {item["name"] for item in declarations}
    assert {"jarvis_capability__close", "jarvis_capability__create_image", "jarvis_capability__send_email"} <= names

    for action, payload in (("create_image", {}), ("send_email", {})):
        result = live_agent.execute_live_capability(action, payload)
        assert result["status"] == "invalid_arguments"

    closed = _live_call(monkeypatch, "close", lambda data: browser_controls.browser.close(), {})
    assert closed["ok"] is True
    draft = _live_call(monkeypatch, "send_email", email.send_email, {"recipient": "alias"})
    assert draft["ok"] is True
    assert draft["draft"] == "alias"


def test_batch17_image_generation_preserves_success_and_failure(monkeypatch, tmp_path):
    from skills.media import image_generation

    class Response:
        status_code = 200
        headers = {"content-type": "image/png"}
        content = b"png-bytes"

        def raise_for_status(self):
            return None

    monkeypatch.setattr(image_generation, "IMAGE_OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(image_generation.requests, "get", lambda *_args, **_kwargs: Response())
    monkeypatch.setattr(image_generation, "speak", lambda _message: None)

    result = _live_call(monkeypatch, "create_image", image_generation.create_image, {"prompt": "test"})
    assert result["ok"] is True
    assert "Image created successfully" in result["message"]
    assert list(tmp_path.iterdir())

    monkeypatch.setattr(image_generation.requests, "get", lambda *_args, **_kwargs: (_ for _ in ()).throw(TimeoutError()))
    failed = _live_call(monkeypatch, "create_image", image_generation.create_image, {"prompt": "test"})
    assert failed["ok"] is False
    assert failed["status"] == "failed"


def test_batch17_reminder_live_result_keeps_persisted_item_and_legacy_bool(monkeypatch):
    from skills.memory import reminders

    now = datetime(2030, 1, 1, 10, 0, 0)
    target = now + timedelta(hours=1)
    stored = []
    monkeypatch.setattr(reminders, "local_now", lambda: now)
    monkeypatch.setattr(reminders, "resolve_reminder_time", lambda _value, now: target)
    monkeypatch.setattr(reminders, "_load_reminders", lambda: [])
    monkeypatch.setattr(reminders, "_save_reminders", lambda values: stored.extend(values) or True)
    monkeypatch.setattr(reminders, "speak", lambda _message: None)
    monkeypatch.setattr(reminders, "is_live_execution", lambda: True)

    result = _live_call(monkeypatch, "create_reminder", reminders.create_reminder, {"text": "test", "remind_at": "later"})
    assert result["ok"] is True
    assert result["item"]["id"] == 1
    assert stored[0]["text"] == "test"

    monkeypatch.setattr(reminders, "is_live_execution", lambda: False)
    assert reminders.create_reminder({"text": "test", "remind_at": "later"}) is True


def test_batch17_screen_vision_live_boundary_reports_image_or_capture_failure(monkeypatch):
    from skills.screen import screen_vision_skill as vision

    class Image:
        def save(self, buffer, format):
            buffer.write(b"png")

    monkeypatch.setattr(vision, "is_live_execution", lambda: True)
    monkeypatch.setattr(vision.screen_vision, "capture", lambda: Image())
    result = _live_call(monkeypatch, "screen_vision_analyze", vision.screen_vision_analyze, {})
    assert result["ok"] is True
    assert result["_live_image_bytes"] == b"png"

    monkeypatch.setattr(vision.screen_vision, "capture", lambda: None)
    failed = _live_call(monkeypatch, "screen_vision_analyze", vision.screen_vision_analyze, {})
    assert failed["ok"] is False
    assert failed["status"] == "failed"
