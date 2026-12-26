from tools.live_capability_audit import build_inventory


def test_static_inventory_does_not_initialize_skills():
    inventory = build_inventory()
    assert inventory["audit_mode"] == "static_ast_only"
    assert inventory["side_effects_during_audit"] is False
    assert inventory["configured_module_count"] >= 48


def test_required_live_capabilities_are_discovered_without_importing_skills():
    inventory = build_inventory()
    actions = {item["action"]: item for item in inventory["actions"]}
    for action in {"get_news", "weather", "screen_vision_analyze"}:
        assert action in actions
        assert actions[action]["live_exposure"]["generic_dispatcher_tool"] is True
        assert actions[action]["implementation_defined"] is True
