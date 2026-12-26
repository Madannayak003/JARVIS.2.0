"""Safe mocked Live-boundary coverage for Batch 20 follow-up state."""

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


def test_batch20_whatsapp_followup_reports_needs_input_and_validates_contact(monkeypatch):
    from skills.communication import whatsapp

    monkeypatch.setattr(whatsapp, "is_live_execution", lambda: True)
    monkeypatch.setattr(whatsapp, "set_contact", lambda _contact: None)
    monkeypatch.setattr(whatsapp, "speak", lambda _message: None)

    invalid = live_agent.execute_live_capability("whatsapp_wait_message", {})
    assert invalid["status"] == "invalid_arguments"

    result = _live_call(monkeypatch, "whatsapp_wait_message", whatsapp.whatsapp_wait_message, {"contact": "friend"})
    assert result["ok"] is True
    assert result["status"] == "needs_input"
    assert result["contact"] == "friend"
