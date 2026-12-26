from unittest.mock import Mock, patch

from core.live_agent import (
    build_live_capability_tool,
    execute_live_capability,
)
from core.routers.system_router import system_route
from voice.agent import _system_prompt


def test_time_paraphrases_reach_the_existing_legacy_time_action():
    phrases = (
        "what time is it",
        "what time is it right now",
        "tell me the current time",
        "what time is it at the moment",
        "what's the time at the moment",
    )

    for phrase in phrases:
        assert system_route(phrase) == [{"action": "time"}]


def test_live_prompt_prefers_dedicated_capabilities_for_natural_intent():
    prompt = _system_prompt()

    assert "jarvis_capability__*" in prompt
    assert "jarvis_capability__time" in prompt
    assert "Do not send a current-time request to jarvis_command" in prompt


def test_live_tool_catalog_exposes_dedicated_time_declaration():
    registry = Mock()
    registry.list_skills.return_value = ["time"]
    registry.has_skill.return_value = True
    registry.get_skill_category.return_value = "system"

    with patch("core.live_agent._registry", return_value=registry):
        declarations = build_live_capability_tool()["function_declarations"]

    names = {declaration["name"] for declaration in declarations}
    assert "jarvis_capability__time" in names
    assert "jarvis_capability" in names


def test_live_capability_executes_one_registered_handler_and_returns_result():
    registry = Mock()
    registry.has_skill.return_value = True
    executor = Mock(return_value={"ok": True, "status": "reported_success", "time": "03:25 PM"})

    with patch("core.live_agent._registry", return_value=registry):
        result = execute_live_capability("time", {}, executor=executor)

    assert result["ok"] is True
    assert result["time"] == "03:25 PM"
    executor.assert_called_once_with("time", {})
