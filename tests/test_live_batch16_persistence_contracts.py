"""Safe Live-boundary tests for email and WhatsApp persistence results."""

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


def test_email_contact_results_are_structured_and_failures_are_truthful(monkeypatch):
    from skills.communication import email

    monkeypatch.setattr(email, "add_email_contact", lambda alias, address: True)
    monkeypatch.setattr(email, "remove_email_contact", lambda alias: True)
    monkeypatch.setattr(email, "speak", lambda _message: None)

    saved = _live_call(monkeypatch, "remember_email_contact", email.remember_email_contact, {"alias": "work", "email": "work@example.test"})
    removed = _live_call(monkeypatch, "forget_email_contact", email.forget_email_contact, {"alias": "work"})

    assert saved["ok"] is True
    assert saved["email"] == "work@example.test"
    assert removed["ok"] is True
    assert removed["alias"] == "work"

    monkeypatch.setattr(email, "remove_email_contact", lambda _alias: False)
    missing = _live_call(monkeypatch, "forget_email_contact", email.forget_email_contact, {"alias": "missing"})
    assert missing["ok"] is False
    assert missing["status"] == "failed"


def test_email_contact_schemas_reject_missing_fields():
    for action, payload in (("remember_email_contact", {"alias": "work"}), ("forget_email_contact", {})):
        valid, error = live_agent._validate_structured_parameters(action, payload)
        assert valid is None
        assert error["status"] == "invalid_arguments"


def test_whatsapp_schedule_returns_persisted_item_without_sending(monkeypatch):
    from skills.communication import whatsapp

    now = datetime(2030, 1, 1, 10, 0, 0)
    target = now + timedelta(hours=2)
    stored = []
    monkeypatch.setattr(whatsapp, "local_now", lambda: now)
    monkeypatch.setattr(whatsapp, "parse_whatsapp_datetime", lambda _value: target)
    monkeypatch.setattr(whatsapp, "_load_scheduled_whatsapp", lambda: [])
    monkeypatch.setattr(whatsapp, "_save_scheduled_whatsapp", lambda values: stored.extend(values) or True)
    monkeypatch.setattr(whatsapp, "speak", lambda _message: None)
    monkeypatch.setattr(whatsapp, "is_live_execution", lambda: True)

    result = _live_call(monkeypatch, "schedule_whatsapp_message", whatsapp.schedule_whatsapp_message, {"contact": "friend", "message": "hello", "send_at": "later"})

    assert result["ok"] is True
    assert result["item"]["id"] == 1
    assert stored[0]["message"] == "hello"


def test_whatsapp_schedule_and_reschedule_fail_before_persistence_on_bad_input(monkeypatch):
    from skills.communication import whatsapp

    monkeypatch.setattr(whatsapp, "speak", lambda _message: None)
    monkeypatch.setattr(whatsapp, "is_live_execution", lambda: True)
    saved = []
    monkeypatch.setattr(whatsapp, "_save_scheduled_whatsapp", lambda _values: saved.append(True) or True)

    invalid_schedule = _live_call(monkeypatch, "schedule_whatsapp_message", whatsapp.schedule_whatsapp_message, {"contact": "friend", "message": "hello", "send_at": ""})
    invalid_reschedule = _live_call(monkeypatch, "reschedule_scheduled_whatsapp", whatsapp.reschedule_scheduled_whatsapp, {"id": "bad", "send_at": "later"})

    assert invalid_schedule["ok"] is False
    assert invalid_reschedule["ok"] is False
    assert saved == []


def test_youtube_search_live_boundary_preserves_actual_results(monkeypatch):
    from skills.browser import youtube

    videos = [{"title": "First", "url": "https://youtube.test/1", "video_id": "v1", "channel": "A"}]
    monkeypatch.setattr(youtube, "is_live_execution", lambda: True)
    monkeypatch.setattr(youtube.browser, "search_youtube", lambda _query: True)
    monkeypatch.setattr(youtube, "get_video_list", lambda _query, _limit: videos)
    monkeypatch.setattr(youtube.browser_context, "set_search", lambda **kwargs: None)
    monkeypatch.setattr(youtube.browser_context, "set_youtube_queue", lambda **kwargs: None)
    monkeypatch.setattr(youtube.browser_context, "search_snapshot", lambda: {"results": [{"title": "First", "video_id": "v1"}]})

    result = _live_call(monkeypatch, "youtube_search", youtube.ai_youtube, {"query": "test"})

    assert result["ok"] is True
    assert result["result_count"] == 1
    assert result["results"][0]["video_id"] == "v1"
