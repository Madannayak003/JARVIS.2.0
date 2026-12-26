"""Focused regression coverage for the first non-Android Live repair batch."""

from core import live_agent


FIRST_BATCH = {
    "assistant_name",
    "back",
    "forward",
    "close_tab",
    "refresh",
    "bluetooth_devices",
    "bluetooth_status",
    "camera_close",
    "camera_preview",
    "camera_status",
}

SECOND_BATCH = {"list_notes", "clipboard", "new_tab", "scroll_down", "scroll_up"}


def test_first_batch_actions_have_live_boundary_contracts(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action in FIRST_BATCH

        def list_skills(self):
            return sorted(FIRST_BATCH)

        def get_skill_category(self, _action):
            return "test"

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    names = {item["name"] for item in declarations}
    assert {f"jarvis_capability__{action}" for action in FIRST_BATCH} <= names

    calls = []
    for action in sorted(FIRST_BATCH - {"bluetooth_devices", "bluetooth_status"}):
        result = live_agent.execute_live_capability(
            action,
            {},
            executor=lambda name, payload: calls.append((name, dict(payload)))
            or {"ok": True, "status": "mocked_success", "action": name},
        )
        assert result["ok"] is True

    assert [name for name, _ in calls] == sorted(
        FIRST_BATCH - {"bluetooth_devices", "bluetooth_status"}
    )


def test_bluetooth_structured_dispatch_injects_registered_action(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action in {"bluetooth_devices", "bluetooth_status"}

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    calls = []
    for action in ("bluetooth_devices", "bluetooth_status"):
        result = live_agent.execute_live_capability(
            action,
            {},
            executor=lambda name, payload: calls.append((name, dict(payload)))
            or {"ok": True, "status": "mocked_success", "action": name},
        )
        assert result["ok"] is True

    assert calls == [
        ("bluetooth_devices", {"action": "bluetooth_devices"}),
        ("bluetooth_status", {"action": "bluetooth_status"}),
    ]


def test_bluetooth_handler_reports_launch_failure_without_claiming_success(monkeypatch):
    from skills.network import bluetooth

    spoken = []
    monkeypatch.setattr(bluetooth.subprocess, "Popen", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("blocked")))
    monkeypatch.setattr(bluetooth, "speak", spoken.append)

    assert bluetooth.bluetooth_action({"action": "bluetooth_status"}) is False
    assert spoken == ["I couldn't open the Bluetooth settings."]


def test_second_batch_read_only_actions_have_live_contracts(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action in SECOND_BATCH

        def list_skills(self):
            return sorted(SECOND_BATCH)

        def get_skill_category(self, _action):
            return "test"

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    by_name = {item["name"]: item for item in declarations}
    assert {f"jarvis_capability__{action}" for action in SECOND_BATCH} <= by_name.keys()
    clipboard = by_name["jarvis_capability__clipboard"]["parameters"]
    assert clipboard["properties"]["mode"]["enum"] == ["read", "summary", "explain"]

    calls = []
    for action in sorted(SECOND_BATCH):
        payload = {"mode": "read"} if action == "clipboard" else {}
        result = live_agent.execute_live_capability(
            action,
            payload,
            executor=lambda name, values: calls.append((name, dict(values)))
            or {"ok": True, "status": "mocked_success", "action": name},
        )
        assert result["ok"] is True
    assert [name for name, _ in calls] == sorted(SECOND_BATCH)

    invalid = live_agent.execute_live_capability(
        "clipboard", {"mode": "delete"}, executor=lambda *_: None
    )
    assert invalid["status"] == "invalid_arguments"
