"""Safe Live-boundary coverage for local greeting capabilities."""

from core import live_agent


def test_greeting_actions_have_live_contracts_and_local_handlers(monkeypatch):
    actions = {"greet", "how_are_you", "goodbye"}

    class Registry:
        def has_skill(self, action):
            return action in actions

        def list_skills(self):
            return sorted(actions)

        def get_skill_category(self, _action):
            return "assistant"

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    by_name = {item["name"]: item for item in declarations}
    assert {f"jarvis_capability__{action}" for action in actions} <= by_name.keys()
    greet_properties = by_name["jarvis_capability__greet"]["parameters"]["properties"]
    assert greet_properties["command"]["type"] == "string"

    calls = []
    for action, payload in (("greet", {"command": "good morning"}), ("how_are_you", {}), ("goodbye", {})):
        result = live_agent.execute_live_capability(
            action,
            payload,
            executor=lambda name, values: calls.append((name, dict(values)))
            or {"ok": True, "status": "mocked_success", "action": name},
        )
        assert result["ok"] is True
    assert [name for name, _ in calls] == ["greet", "how_are_you", "goodbye"]

    from skills.assistant import greetings

    spoken = []
    monkeypatch.setattr(greetings, "_get_speaker", lambda: spoken.append)
    assert greetings.greet({"command": "good morning"}) is True
    assert greetings.how_are_you({}) is True
    assert greetings.goodbye({}) is True
    assert len(spoken) == 3
    assert all(isinstance(message, str) and message for message in spoken)
