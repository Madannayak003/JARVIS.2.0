"""Static/validation boundary coverage for non-Android Live capabilities.

This test deliberately uses a fake registry and executor. It verifies the
model-facing contract for every in-scope structured action without invoking
Android, ADB, hardware, browser, messaging, or destructive handlers.
"""

from tools.live_capability_audit import build_inventory
from core import live_agent


EXCLUDED_MODULE_PREFIXES = (
    "skills.android_control.",
    "skills.payments.",
    "skills.phone_call.",
)


def _sample_value(definition):
    if "enum" in definition:
        return definition["enum"][0]
    value_type = definition.get("type")
    if value_type == "string":
        return "test value"
    if value_type == "integer":
        return 1
    if value_type == "boolean":
        return True
    if value_type == "array":
        return ["test value"]
    raise AssertionError(f"Unsupported test schema type: {value_type}")


def _in_scope_actions():
    inventory = build_inventory()
    return {
        item["action"]
        for item in inventory["actions"]
        if item["live_exposure"]["structured_tool"]
        and not item["module"].startswith(EXCLUDED_MODULE_PREFIXES)
    }


def test_every_non_android_structured_action_has_a_registered_live_schema(monkeypatch):
    expected = _in_scope_actions()
    actual = {
        action
        for action in live_agent.LIVE_CAPABILITY_SCHEMAS
        if not action.startswith("android_")
    }
    assert actual == expected

    class Registry:
        def list_skills(self):
            return sorted(expected)

        def has_skill(self, action):
            return action in expected

        def get_skill_category(self, _action):
            return "test"

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    names = [item["name"] for item in declarations]
    assert len(names) == len(set(names))
    assert {
        name.removeprefix("jarvis_capability__")
        for name in names
        if name.startswith("jarvis_capability__")
    } == expected


def test_every_non_android_structured_action_validates_and_reaches_live_executor(monkeypatch):
    expected = _in_scope_actions()

    class Registry:
        def has_skill(self, action):
            return action in expected

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    calls = []

    for action in sorted(expected):
        schema = live_agent.LIVE_CAPABILITY_SCHEMAS[action]
        payload = {
            name: _sample_value(schema["properties"][name])
            for name in schema.get("required", [])
        }
        if action in {"volume", "brightness"}:
            payload = {"direction": "status"}

        result = live_agent.execute_live_capability(
            action,
            payload,
            executor=lambda name, values: calls.append((name, dict(values)))
            or {"ok": True, "status": "mocked_success", "action": name},
        )
        assert result["ok"] is True, (action, result)

    assert [name for name, _ in calls] == sorted(expected)


def test_inventory_classification_distinguishes_evidence_levels():
    inventory = build_inventory()
    in_scope = [
        item for item in inventory["actions"]
        if item["scope"] == "IN_SCOPE_NON_ANDROID"
    ]
    classifications = {item["audit_classification"] for item in in_scope}
    assert classifications <= {"PASS", "PARTIAL", "FAIL", "UNTESTED"}
    assert "PASS" in classifications
    assert "PARTIAL" in classifications
    assert "UNTESTED" in classifications
    assert all(
        item["audit_classification"] != "EXCLUDED_BY_USER"
        for item in in_scope
    )
