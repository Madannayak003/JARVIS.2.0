"""Safe Live-boundary tests for local/network/translation result contracts."""

from types import SimpleNamespace

from core import live_agent
from skills.navigation import translate
from skills.network import wifi
from skills.system import taskmanager
from skills.utilities import time_skill


def _live_call(monkeypatch, action, handler, payload):
    class Registry:
        def has_skill(self, name):
            return name == action

        def execute(self, name, values):
            return handler(values)

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])
    return live_agent.execute_live_capability(action, payload)


def test_time_returns_the_value_to_live_without_breaking_truthiness(monkeypatch):
    class FixedDateTime:
        @classmethod
        def now(cls):
            return cls()

        def strftime(self, _format):
            return "09:41 AM"

    monkeypatch.setattr(time_skill, "datetime", FixedDateTime)
    monkeypatch.setattr(time_skill, "speak", lambda _message: None)

    result = _live_call(monkeypatch, "time", time_skill.current_time, {})

    assert result["ok"] is True
    assert result["status"] == "reported_success"
    assert result["action"] == "time"
    assert result["time"] == "09:41 AM"


def test_taskmanager_returns_measured_usage_to_live(monkeypatch):
    monkeypatch.setattr(taskmanager.psutil, "cpu_percent", lambda interval: 12.4)
    monkeypatch.setattr(
        taskmanager.psutil,
        "virtual_memory",
        lambda: SimpleNamespace(percent=45.6),
    )
    monkeypatch.setattr(
        taskmanager.psutil,
        "disk_usage",
        lambda _path: SimpleNamespace(percent=78.9),
    )
    monkeypatch.setattr(taskmanager, "speak", lambda _message: None)

    result = _live_call(monkeypatch, "taskmanager", taskmanager.taskmanager, {})

    assert result["ok"] is True
    assert result["action"] == "taskmanager"
    assert result["cpu_percent"] == 12
    assert result["memory_percent"] == 46
    assert result["disk_percent"] == 79


def test_taskmanager_reports_failure_without_fabricating_metrics(monkeypatch):
    monkeypatch.setattr(
        taskmanager.psutil,
        "cpu_percent",
        lambda interval: (_ for _ in ()).throw(RuntimeError("metrics unavailable")),
    )
    monkeypatch.setattr(taskmanager, "speak", lambda _message: None)

    result = _live_call(monkeypatch, "taskmanager", taskmanager.taskmanager, {})

    assert result["ok"] is False
    assert result["status"] == "failed"
    assert "cpu_percent" not in result


def test_wifi_status_and_list_return_structured_read_only_results(monkeypatch):
    responses = {
        "netsh wlan show interfaces": SimpleNamespace(
            returncode=0,
            stdout="State                   : connected\nSSID                    : TestNet\n",
            stderr="",
        ),
        "netsh wlan show networks": SimpleNamespace(
            returncode=0,
            stdout="SSID 1 : Alpha\nSSID 2 : Beta\n",
            stderr="",
        ),
    }
    monkeypatch.setattr(wifi, "_run", lambda command: responses[command])
    monkeypatch.setattr(wifi, "speak", lambda _message: None)

    status = _live_call(
        monkeypatch,
        "wifi_status",
        lambda _values: wifi.wifi_action({"action": "wifi_status"}),
        {},
    )
    networks = _live_call(
        monkeypatch,
        "wifi_list",
        lambda _values: wifi.wifi_action({"action": "wifi_list"}),
        {},
    )

    assert status["connected"] is True
    assert status["ssid"] == "TestNet"
    assert networks["networks"] == ["Alpha", "Beta"]
    assert networks["count"] == 2


def test_wifi_enable_and_disable_return_verified_mocked_state(monkeypatch):
    commands = []

    def run(command):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(wifi, "_run", run)
    monkeypatch.setattr(wifi, "speak", lambda _message: None)

    enabled = _live_call(
        monkeypatch,
        "wifi_on",
        lambda _values: wifi.wifi_action({"action": "wifi_on"}),
        {},
    )
    disabled = _live_call(
        monkeypatch,
        "wifi_off",
        lambda _values: wifi.wifi_action({"action": "wifi_off"}),
        {},
    )

    assert enabled["state"] == "enabled"
    assert disabled["state"] == "disabled"
    assert commands == [
        'netsh interface set interface "Wi-Fi" enable',
        'netsh interface set interface "Wi-Fi" disable',
    ]


def test_wifi_failure_is_returned_as_failed_live_result(monkeypatch):
    monkeypatch.setattr(
        wifi,
        "_run",
        lambda _command: SimpleNamespace(returncode=1, stdout="", stderr="access denied"),
    )
    monkeypatch.setattr(wifi, "speak", lambda _message: None)

    result = _live_call(
        monkeypatch,
        "wifi_list",
        lambda _values: wifi.wifi_action({"action": "wifi_list"}),
        {},
    )

    assert result["ok"] is False
    assert result["status"] == "failed"


def test_translate_text_returns_translation_and_rejects_missing_arguments(monkeypatch):
    calls = []

    def generate(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(success=True, text="Hola", error=None)

    monkeypatch.setattr(translate.ai_service, "generate", generate)
    monkeypatch.setattr(translate, "speak", lambda _message: None)

    result = _live_call(
        monkeypatch,
        "translate_text",
        translate.translate_text,
        {"text": "Hello", "target": "Spanish"},
    )

    assert result["ok"] is True
    assert result["text"] == "Hola"
    assert result["target"] == "Spanish"
    assert calls

    missing = live_agent._validate_structured_parameters("translate_text", {"text": "Hello"})
    assert missing[0] is None
    assert missing[1]["status"] == "invalid_arguments"


def test_translate_service_failure_is_not_reported_as_success(monkeypatch):
    monkeypatch.setattr(
        translate.ai_service,
        "generate",
        lambda **_kwargs: SimpleNamespace(success=False, text="", error="offline"),
    )
    monkeypatch.setattr(translate, "speak", lambda _message: None)

    result = _live_call(
        monkeypatch,
        "translate_text",
        translate.translate_text,
        {"text": "Hello", "target": "Spanish"},
    )

    assert result["ok"] is False
    assert result["status"] == "failed"
