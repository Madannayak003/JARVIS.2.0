"""Safe result and schema tests for Batch 8 read-only list actions."""

from core import live_agent


def test_readonly_list_handlers_return_structured_results(monkeypatch):
    from skills.communication import contact, email
    from services import personal_link_service

    monkeypatch.setattr(contact, "list_contacts", lambda: {"alice": "Alice"})
    monkeypatch.setattr(contact, "speak", lambda _text: None)
    contact_result = contact.show_contacts({})
    assert contact_result == {
        "ok": True, "status": "reported_success", "action": "show_contacts",
        "items": {"alice": "Alice"}, "count": 1,
    }

    monkeypatch.setattr(email, "list_email_contacts", lambda: {"work": "work@example.test"})
    monkeypatch.setattr(email, "speak", lambda _text: None)
    email_result = email.show_email_contacts({})
    assert email_result["ok"] is True
    assert email_result["items"] == {"work": "work@example.test"}
    assert email_result["count"] == 1

    monkeypatch.setattr(personal_link_service, "configured_links", lambda: {"docs": "https://example.test"})
    monkeypatch.setattr(personal_link_service.HUDIntegration, "personal_links", lambda _entries: None)
    assert personal_link_service.show_personal_links() == "Found 1 configured personal websites."


def test_readonly_list_live_declarations_validate_and_dispatch(monkeypatch):
    actions = {"show_contacts", "show_email_contacts", "show_personal_links"}

    class Registry:
        def has_skill(self, action):
            return action in actions

        def list_skills(self):
            return sorted(actions)

        def get_skill_category(self, _action):
            return "test"

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    names = {item["name"] for item in declarations}
    assert {f"jarvis_capability__{action}" for action in actions} <= names

    calls = []
    for action in sorted(actions):
        result = live_agent.execute_live_capability(
            action, {}, executor=lambda name, values: calls.append((name, dict(values)))
            or {"ok": True, "status": "mocked_success", "action": name},
        )
        assert result["ok"] is True
    assert [name for name, _ in calls] == sorted(actions)
