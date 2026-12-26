"""Safe, side-effect-free Live capability coverage.

These tests verify the model-facing declaration and the complete local
validation/dispatch/result boundary with a fake registry. They do not claim
real browser, hardware, Android, network, messaging, or OS verification.
"""

from types import SimpleNamespace

from core import live_agent


def _registry(actions):
    return SimpleNamespace(
        list_skills=lambda: list(actions),
        has_skill=lambda action: action in actions,
        get_skill_category=lambda _action: "test",
    )


def test_all_reviewed_structured_actions_have_unique_live_declarations(monkeypatch):
    actions = set(live_agent.LIVE_CAPABILITY_SCHEMAS)
    monkeypatch.setattr(live_agent, "_registry", lambda: _registry(actions))

    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    names = [item["name"] for item in declarations]
    structured = {
        name.removeprefix("jarvis_capability__")
        for name in names
        if name.startswith("jarvis_capability__")
    }

    assert len(names) == len(set(names))
    assert structured == actions
    assert all(item["parameters"]["type"] == "object" for item in declarations)


def test_high_impact_capabilities_dispatch_real_payload_shape_without_side_effects(monkeypatch):
    actions = {
        "file_info",
        "open_file",
        "volume",
        "brightness",
        "wifi_status",
        "android_check_device",
        "whatsapp_send_message",
    }
    calls = []

    class Registry:
        def has_skill(self, action):
            return action in actions

        def execute(self, action, parameters):
            calls.append((action, dict(parameters)))
            return {"ok": True, "status": "reported_success", "message": "mock verified"}

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    cases = [
        ("file_info", {"path": "notes.txt"}),
        ("open_file", {"path": "notes.txt"}),
        ("volume", {"direction": "status"}),
        ("brightness", {"direction": "status"}),
        ("wifi_status", {}),
        ("android_check_device", {}),
        ("whatsapp_send_message", {"contact": "self", "message": "test"}),
    ]

    for action, parameters in cases:
        result = live_agent.execute_live_capability(action, parameters)
        assert result["ok"] is True
        assert result["status"] == "reported_success"

    assert [action for action, _ in calls] == [action for action, _ in cases]


def test_invalid_and_failed_live_calls_never_become_success(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action in {"open_file", "whatsapp_send_message"}

        def execute(self, _action, _parameters):
            return False

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    invalid = live_agent.execute_live_capability("open_file", {})
    failed = live_agent.execute_live_capability(
        "whatsapp_send_message",
        {"contact": "self", "message": "test"},
    )

    assert invalid["status"] == "invalid_arguments"
    assert invalid["ok"] is False
    assert failed["status"] == "failed"
    assert failed["ok"] is False


def test_unreviewed_registered_action_is_not_exposed_as_structured_live_tool(monkeypatch):
    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: _registry({"open_file", "legacy_action"}),
    )

    declaration = live_agent.build_live_capability_tool()["function_declarations"][0]
    assert "legacy_action" not in declaration["description"]
    result = live_agent.execute_live_capability("legacy_action", {})
    assert result["status"] == "unsupported"
