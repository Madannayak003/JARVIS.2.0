import sys
import types
from types import SimpleNamespace

from core import live_agent
from core.live_execution import build_live_function_response, live_execution
from skills.browser.browser_controller import BrowserController


def _voice_manager():
    # These tests exercise the voice gate, but do not need the optional
    # network-backed Edge TTS implementation during collection.
    if "edge_tts" not in sys.modules:
        edge_tts_stub = types.ModuleType("edge_tts")
        edge_tts_stub.Communicate = object
        sys.modules["edge_tts"] = edge_tts_stub
    from voice import manager
    return manager


def _registry_for_time(handler):
    return SimpleNamespace(
        has_skill=lambda action: action == "time",
        execute=handler,
    )


def test_unknown_capability_is_rejected_without_execution(monkeypatch):
    called = False

    def executor(*args):
        nonlocal called
        called = True
        return "should not run"

    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: SimpleNamespace(has_skill=lambda name: False),
    )

    result = live_agent.execute_live_capability("not_registered", {}, executor=executor)

    assert result["status"] == "unsupported"
    assert not called


def test_false_result_is_not_reported_as_success(monkeypatch):
    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: SimpleNamespace(has_skill=lambda name: True),
    )
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_capability(
        "battery",
        {},
        executor=lambda action, parameters: False,
    )

    assert result["ok"] is False
    assert result["status"] == "failed"


def test_live_diagnostics_record_success_without_handler_payload(monkeypatch):
    events = []

    class Registry:
        def has_skill(self, action):
            return action == "create_note"

        def execute(self, action, parameters):
            return {"ok": True, "status": "reported_success", "secret": "do-not-log"}

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])
    monkeypatch.setattr(live_agent, "debug_print", lambda *args: events.append(args))

    result = live_agent.execute_live_capability(
        "create_note",
        {"text": "secret-token"},
    )

    rendered = repr(events)
    assert result["ok"] is True
    assert [event[1]["event"] for event in events] == ["invocation", "completion"]
    assert events[-1][1]["duration_ms"] >= 0
    assert "secret-token" not in rendered
    assert "do-not-log" not in rendered
    assert "field_names" in events[-1][1]


def test_volume_status_diagnostic_records_endpoint_reading(monkeypatch):
    events = []

    class Registry:
        def has_skill(self, action):
            return action == "volume"

        def execute(self, action, parameters):
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])
    monkeypatch.setattr(live_agent, "_volume_status_reading", lambda action, parameters: 30)
    monkeypatch.setattr(live_agent, "debug_print", lambda *args: events.append(args))

    result = live_agent.execute_live_capability("volume", {"direction": "status"})

    completion = events[-1][1]
    assert result["ok"] is True
    assert completion["volume_endpoint_percent"] == 30
    assert completion["result_status"] == "reported_success"


def test_invalid_arguments_are_diagnosed_without_execution(monkeypatch):
    events = []
    called = False

    class Registry:
        def has_skill(self, action):
            return action == "volume"

        def execute(self, action, parameters):
            nonlocal called
            called = True
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "debug_print", lambda *args: events.append(args))

    result = live_agent.execute_live_capability("volume", {})

    assert result["status"] == "invalid_arguments"
    assert called is False
    assert events[-1][1]["error_category"] == "invalid_arguments"


def test_diagnostic_failure_never_changes_tool_result(monkeypatch):
    called = False

    class Registry:
        def has_skill(self, action):
            return action == "battery"

        def execute(self, action, parameters):
            nonlocal called
            called = True
            return True

    def broken_diagnostic(*args, **kwargs):
        raise RuntimeError("diagnostics unavailable")

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])
    monkeypatch.setattr(live_agent, "debug_print", broken_diagnostic)

    result = live_agent.execute_live_capability("battery", {})

    assert called is True
    assert result["ok"] is True
    assert result["status"] == "reported_success"


def test_none_result_requires_verification(monkeypatch):
    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: SimpleNamespace(has_skill=lambda name: True),
    )
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_capability(
        "battery",
        {},
        executor=lambda action, parameters: None,
    )

    assert result["ok"] is False
    assert result["status"] == "no_result"


def test_tool_catalog_is_built_from_registry(monkeypatch):
    registered = {"open", "battery", "volume"}
    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: SimpleNamespace(
            list_skills=lambda: ["open", "battery"],
            get_skill_category=lambda name: "browser" if name == "open" else "system",
            has_skill=lambda name: name in registered,
        ),
    )

    declaration = live_agent.build_live_capability_tool()
    function = declaration["function_declarations"][0]

    assert function["name"] == "jarvis_capability"
    assert "battery" in function["description"]
    assert "open" in function["description"]


def test_registered_action_without_schema_is_rejected_before_execution(monkeypatch):
    called = False

    class Registry:
        def list_skills(self):
            return ["unstructured_action"]

        def get_skill_category(self, name):
            return "system"

        def has_skill(self, name):
            return name == "unstructured_action"

        def execute(self, action, parameters):
            nonlocal called
            called = True
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    result = live_agent.execute_live_capability("unstructured_action", {})

    assert result["status"] == "unsupported"
    assert called is False
    declaration = live_agent.build_live_capability_tool()["function_declarations"][0]
    assert "unstructured_action" not in declaration["description"]


def test_browser_bridge_actions_have_structured_schemas(monkeypatch):
    registered = {"google_search", "browser_open_result", "browser_read_page"}
    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: SimpleNamespace(
            list_skills=lambda: sorted(registered),
            get_skill_category=lambda name: "browser",
            has_skill=lambda name: name in registered,
        ),
    )

    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    by_name = {item["name"]: item for item in declarations}

    assert by_name["jarvis_capability__google_search"]["parameters"]["required"] == ["query"]
    assert by_name["jarvis_capability__browser_open_result"]["parameters"]["required"] == ["url"]
    # Gemini Live function declarations do not accept generic JSON Schema
    # additionalProperties fields; strictness is enforced locally instead.
    assert "additionalProperties" not in by_name["jarvis_capability__browser_read_page"]["parameters"]


def test_time_skill_text_is_authoritative_over_geminis_clock(monkeypatch):
    manager = _voice_manager()
    spoken = []

    def execute(_action, _parameters):
        manager.speak("The time is 06:56 PM")
        return True

    monkeypatch.setattr(live_agent, "_registry", lambda: _registry_for_time(execute))
    monkeypatch.setattr(manager, "_gemini_live_active", lambda: True)
    monkeypatch.setattr(manager, "_notify_speech_listeners", spoken.append)
    monkeypatch.setattr(manager, "_record_conversation_response", lambda *_args: None)

    with live_execution():
        result = live_agent.execute_live_capability("time", {})

    assert result["ok"] is True
    assert result["authoritative"] is True
    assert result["message"] == "The time is 06:56 PM"
    assert spoken == ["The time is 06:56 PM"]
    assert "UTC" not in result["message"]
    assert "1:26 PM" not in result["message"]


def test_gemini_live_function_response_contains_successful_tool_result(monkeypatch):
    manager = _voice_manager()

    class FunctionResponse:
        def __init__(self, **kwargs):
            self.response = kwargs["response"]

    fake_types = SimpleNamespace(FunctionResponse=FunctionResponse)

    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: _registry_for_time(
            lambda _action, _parameters: (manager.speak("The time is 06:56 PM") or True)
        ),
    )
    monkeypatch.setattr(manager, "_gemini_live_active", lambda: True)
    monkeypatch.setattr(manager, "_notify_speech_listeners", lambda *_args: None)
    monkeypatch.setattr(manager, "_record_conversation_response", lambda *_args: None)

    with live_execution():
        result = live_agent.execute_live_capability("time", {})

    response = build_live_function_response(
        fake_types, "call-1", "jarvis_capability", result
    )

    assert response.response["message"] == "The time is 06:56 PM"
    assert "1:26 PM UTC" not in response.response["message"]


def test_time_authority_survives_live_session_reconnection(monkeypatch):
    manager = _voice_manager()
    values = iter(("The time is 06:56 PM", "The time is 07:01 PM"))

    def execute(_action, _parameters):
        manager.speak(next(values))
        return True

    monkeypatch.setattr(live_agent, "_registry", lambda: _registry_for_time(execute))
    monkeypatch.setattr(manager, "_gemini_live_active", lambda: True)
    monkeypatch.setattr(manager, "_notify_speech_listeners", lambda *_args: None)
    monkeypatch.setattr(manager, "_record_conversation_response", lambda *_args: None)

    results = []
    for _ in range(2):
        with live_execution():
            results.append(live_agent.execute_live_capability("time", {}))

    assert [result["message"] for result in results] == [
        "The time is 06:56 PM",
        "The time is 07:01 PM",
    ]
    assert all(result["authoritative"] for result in results)


def test_time_failure_does_not_fabricate_a_time(monkeypatch):
    manager = _voice_manager()
    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: _registry_for_time(lambda _action, _parameters: False),
    )
    monkeypatch.setattr(manager, "_gemini_live_active", lambda: True)

    with live_execution():
        result = live_agent.execute_live_capability("time", {})

    assert result["ok"] is False
    assert result["status"] == "failed"
    assert "time is" not in result["message"].lower()
    assert "UTC" not in result["message"]


def test_structured_capability_schema_discovery_is_action_specific(monkeypatch):
    registered = set(live_agent.LIVE_CAPABILITY_SCHEMAS)
    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: SimpleNamespace(
            list_skills=lambda: list(registered),
            get_skill_category=lambda name: "system",
            has_skill=lambda name: name in registered,
        ),
    )

    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    by_name = {item["name"]: item for item in declarations}

    assert "jarvis_capability__volume" in by_name
    volume = by_name["jarvis_capability__volume"]["parameters"]
    assert volume["properties"]["percent"]["minimum"] == 0
    assert volume["properties"]["percent"]["maximum"] == 100
    assert "mute" in volume["properties"]["direction"]["enum"]
    assert "jarvis_capability__open_file" in by_name
    assert by_name["jarvis_capability__open_file"]["parameters"]["required"] == ["path"]


def test_file_capability_schema_discovery_matches_real_interfaces(monkeypatch):
    registered = set(live_agent.LIVE_CAPABILITY_SCHEMAS)
    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: SimpleNamespace(
            list_skills=lambda: list(registered),
            get_skill_category=lambda name: "files",
            has_skill=lambda name: name in registered,
        ),
    )

    declarations = live_agent.build_live_capability_tool()["function_declarations"]
    by_name = {item["name"]: item for item in declarations}

    assert {
        "jarvis_capability__file_info",
        "jarvis_capability__file_list",
        "jarvis_capability__file_search",
        "jarvis_capability__open_file",
        "jarvis_capability__open_folder",
    } <= set(by_name)
    assert by_name["jarvis_capability__file_info"]["parameters"]["required"] == ["path"]
    assert by_name["jarvis_capability__file_search"]["parameters"]["properties"]["file_ids"]["type"] == "array"


def test_file_capability_calls_preserve_real_handler_payloads(monkeypatch):
    calls = []

    class Registry:
        def has_skill(self, action):
            return action in {"file_info", "file_list", "file_search"}

        def execute(self, action, parameters):
            calls.append((action, dict(parameters)))
            return {"ok": True, "status": "reported_success", "records": []}

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    assert live_agent.execute_live_capability("file_info", {"path": "notes.txt"})["ok"] is True
    assert live_agent.execute_live_capability("file_list", {})["ok"] is True
    assert live_agent.execute_live_capability(
        "file_search",
        {"query": "ESP32", "file_ids": ["file-1"]},
    )["ok"] is True

    assert calls == [
        ("file_info", {"path": "notes.txt"}),
        ("file_list", {"action": "file_list"}),
        ("file_search", {"query": "ESP32", "file_ids": ["file-1"], "action": "file_search"}),
    ]


def test_file_search_payload_matches_file_intelligence_dispatch(monkeypatch):
    calls = []

    class Registry:
        def has_skill(self, action):
            return action == "file_search"

        def execute(self, action, parameters):
            calls.append((action, dict(parameters)))
            assert parameters["action"] == "file_search"
            return []

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_capability(
        "file_search",
        {"query": "ESP32"},
    )

    assert result["ok"] is True
    assert calls == [("file_search", {"query": "ESP32", "action": "file_search"})]


def test_file_search_empty_result_is_explicitly_distinguished(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action == "file_search"

        def execute(self, action, parameters):
            return []

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_capability("file_search", {"query": "missing"})

    assert result == {
        "ok": True,
        "status": "no_results",
        "action": "file_search",
        "data_source": "registered_handler",
        "empty": True,
        "items": [],
        "count": 0,
        "message": "0 file search results returned.",
    }


def test_file_list_result_omits_indexed_file_body(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action == "file_list"

        def execute(self, action, parameters):
            return [{"id": "1", "filename": "led.py", "text": "secret body"}]

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_capability("file_list", {})

    assert result["status"] == "reported_success"
    assert result["data_source"] == "registered_handler"
    assert result["empty"] is False
    assert result["items"] == [{"id": "1", "filename": "led.py"}]


def test_file_list_schema_declares_file_intelligence_scope(monkeypatch):
    monkeypatch.setattr(
        live_agent,
        "_registry",
        lambda: SimpleNamespace(
            list_skills=lambda: ["file_list"],
            get_skill_category=lambda name: "files",
            has_skill=lambda name: name == "file_list",
        ),
    )
    declaration = next(
        item
        for item in live_agent.build_live_capability_tool()["function_declarations"]
        if item["name"] == "jarvis_capability__file_list"
    )

    assert "not an arbitrary filesystem-directory listing" in declaration["description"]


def test_file_list_does_not_accept_an_unimplemented_directory_path():
    result = live_agent.execute_live_capability(
        "file_list",
        {"path": "D:\\MY FILES\\MY-VSCODE\\MY-ASSISTANT\\JARVIS-PRO"},
    )

    assert result["ok"] is False
    assert result["status"] == "invalid_arguments"
    assert "unsupported parameter(s): path" in result["message"]


def test_file_list_registry_boundary_uses_file_intelligence_action(monkeypatch):
    calls = []

    class Registry:
        def has_skill(self, action):
            return action == "file_list"

        def execute(self, action, parameters):
            calls.append((action, dict(parameters)))
            return []

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    result = live_agent.execute_live_capability("file_list", {})

    assert result["ok"] is True
    assert calls == [("file_list", {"action": "file_list"})]


def test_file_search_invalid_arguments_never_reach_handler(monkeypatch):
    called = False

    class Registry:
        def has_skill(self, action):
            return action == "file_search"

        def execute(self, action, parameters):
            nonlocal called
            called = True
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    missing = live_agent.execute_live_capability("file_search", {})
    invalid_ids = live_agent.execute_live_capability(
        "file_search",
        {"query": "needle", "file_ids": [""]},
    )

    assert missing["status"] == "invalid_arguments"
    assert invalid_ids["status"] == "invalid_arguments"
    assert called is False


def test_file_capability_handler_failure_is_not_success(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action == "file_info"

        def execute(self, action, parameters):
            raise FileNotFoundError("not found")

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    result = live_agent.execute_live_capability("file_info", {"path": "missing.txt"})

    assert result["ok"] is False
    assert result["status"] == "failed"


def test_legacy_open_file_schema_remains_compatible(monkeypatch):
    calls = []

    class Registry:
        def has_skill(self, action):
            return action == "open_file"

        def execute(self, action, parameters):
            calls.append((action, parameters))
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_capability("open_file", {"path": "notes.txt"})

    assert result["ok"] is True
    assert calls == [("open_file", {"path": "notes.txt", "action": "open_file"})]


def test_valid_structured_call_injects_shared_handler_action(monkeypatch):
    calls = []

    class Registry:
        def has_skill(self, action):
            return action == "wifi_status"

        def execute(self, action, parameters):
            calls.append((action, parameters))
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_capability("wifi_status", {})

    assert result["ok"] is True
    assert calls == [("wifi_status", {"action": "wifi_status"})]


def test_invalid_structured_arguments_never_reach_handler(monkeypatch):
    called = False

    class Registry:
        def has_skill(self, action):
            return action == "open_file"

        def execute(self, action, parameters):
            nonlocal called
            called = True
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    result = live_agent.execute_live_capability("open_file", {"path": ""})

    assert result["ok"] is False
    assert result["status"] == "invalid_arguments"
    assert called is False


def test_missing_volume_parameters_are_rejected_before_handler(monkeypatch):
    called = False

    class Registry:
        def has_skill(self, action):
            return action == "volume"

        def execute(self, action, parameters):
            nonlocal called
            called = True
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    result = live_agent.execute_live_capability("volume", {})

    assert result["ok"] is False
    assert result["status"] == "invalid_arguments"
    assert "provide direction or percent" in result["message"]
    assert called is False


def test_invalid_volume_percent_is_rejected_before_handler(monkeypatch):
    called = False

    class Registry:
        def has_skill(self, action):
            return action == "volume"

        def execute(self, action, parameters):
            nonlocal called
            called = True
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    result = live_agent.execute_live_capability("volume", {"percent": 140})

    assert result["ok"] is False
    assert result["status"] == "invalid_arguments"
    assert "percent must be at most 100" in result["message"]
    assert called is False


def test_structured_failure_remains_failure(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action == "battery"

        def execute(self, action, parameters):
            return False

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_capability("battery", {})

    assert result["ok"] is False
    assert result["status"] == "failed"


def test_search_tool_is_semantic_and_exposes_real_search_actions():
    declarations = live_agent.build_live_search_tools()
    names = {
        item["function_declarations"][0]["name"]
        for item in declarations
    }

    assert names == {"jarvis_search", "jarvis_open_result", "jarvis_read_page"}
    search = next(
        item["function_declarations"][0]
        for item in declarations
        if item["function_declarations"][0]["name"] == "jarvis_search"
    )
    assert "query" in search["parameters"]["required"]
    assert search["parameters"]["properties"]["provider"]["enum"] == [
        "google", "youtube", "github"
    ]


def test_equivalent_search_requests_do_not_enter_file_router():
    from core.routers.file_router import file_route

    for command in (
        "search for official ESP32 documentation",
        "look for official ESP32 documentation",
        "find official ESP32 documentation",
    ):
        assert file_route(command) is None


def test_legacy_google_search_variants_reach_web_skill():
    from core.routers.browser_router import browser_route

    for command in (
        "google search for ESP32 project ideas",
        "search google for ESP32 project ideas",
        "search google ESP32 project ideas",
    ):
        plan = browser_route(command)
        assert plan == [{
            "action": "google_search",
            "query": "esp32 project ideas",
        }]


def test_search_returns_result_metadata_for_follow_up(monkeypatch):
    from core.browser_context import browser_context

    class Registry:
        def has_skill(self, action):
            return action == "google_search"

        def execute(self, action, parameters):
            browser_context.set_search(
                parameters["query"],
                "google",
                [{"title": "ESP32 Docs", "url": "https://docs.espressif.com"}],
            )
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_search("official ESP32 documentation")

    assert result["ok"] is True
    assert result["search_context"] == {
        "query": "official ESP32 documentation",
        "platform": "google",
        "result_count": 1,
    }
    assert result["results"][0]["position"] == 1
    assert result["results"][0]["title"] == "ESP32 Docs"
    assert result["results"][0]["url"] == "https://docs.espressif.com"


def test_explicit_youtube_query_is_not_defaulted_to_google(monkeypatch):
    calls = []

    class Registry:
        def has_skill(self, action):
            return action == "youtube_search"

        def execute(self, action, parameters):
            calls.append((action, dict(parameters)))
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_search("Search YouTube for Python tutorials", None)

    assert result["ok"] is True
    assert calls == [("youtube_search", {"query": "Python tutorials"})]


def test_generic_search_without_provider_keeps_google_default(monkeypatch):
    calls = []

    class Registry:
        def has_skill(self, action):
            return action == "google_search"

        def execute(self, action, parameters):
            calls.append((action, dict(parameters)))
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_search("Python tutorials", None)

    assert result["ok"] is True
    assert calls == [("google_search", {"query": "Python tutorials"})]


def test_search_then_open_uses_actual_intermediate_result(monkeypatch):
    from core.browser_context import browser_context

    calls = []

    class Registry:
        def has_skill(self, action):
            return action in {"google_search", "browser_open_result"}

        def execute(self, action, parameters):
            calls.append((action, dict(parameters)))
            if action == "google_search":
                browser_context.set_search(
                    parameters["query"],
                    "google",
                    [
                        {"title": "Unrelated", "url": "https://example.test/one"},
                        {"title": "Official docs", "url": "https://docs.espressif.com/idf"},
                    ],
                )
            return True

    browser_context.clear_search()
    browser_context.set_page(url="https://www.google.com/search?q=esp32")
    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    search_result = live_agent.execute_live_search("official ESP32 documentation")
    open_result = live_agent.execute_live_open_result(position=2)

    assert search_result["ok"] is True
    assert open_result["ok"] is True
    assert open_result["position"] == 2
    assert open_result["url"] == "https://docs.espressif.com/idf"
    assert calls == [
        ("google_search", {"query": "official ESP32 documentation"}),
        ("browser_open_result", {"url": "https://docs.espressif.com/idf"}),
    ]


def test_open_result_uses_actual_first_search_result(monkeypatch):
    from core.browser_context import browser_context

    calls = []

    class Registry:
        def has_skill(self, action):
            return action == "browser_open_result"

        def execute(self, action, parameters):
            calls.append((action, parameters))
            return True

    browser_context.set_search(
        "official ESP32 documentation",
        "google",
        [{"title": "ESP32 Docs", "url": "https://docs.espressif.com"}],
    )
    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_open_result(position=1)

    assert result["ok"] is True
    assert calls == [("browser_open_result", {"url": "https://docs.espressif.com"})]


def test_open_result_reports_stale_position_without_opening(monkeypatch):
    from core.browser_context import browser_context

    class Registry:
        def has_skill(self, action):
            return True

        def execute(self, action, parameters):
            raise AssertionError("stale result must not open a URL")

    browser_context.clear_search()
    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())

    result = live_agent.execute_live_open_result(position=1)

    assert result["ok"] is False
    assert result["status"] == "stale_result_context"


def test_open_result_does_not_reopen_current_page(monkeypatch):
    from core.browser_context import browser_context

    calls = []

    class Registry:
        def has_skill(self, action):
            return action == "browser_open_result"

        def execute(self, action, parameters):
            calls.append((action, parameters))
            return True

    browser_context.set_search(
        "official ESP32 documentation",
        "google",
        [{"title": "ESP32 Docs", "url": "https://docs.espressif.com/"}],
    )
    browser_context.set_page(url="https://docs.espressif.com")
    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_open_result(position=1)

    assert result["status"] == "already_open"
    assert result["opened"] is False
    assert calls == []
    assert result["page_content"]["available"] is False


class _FakeBody:
    def __init__(self, text=None, error=None):
        self.text = text
        self.error = error

    def inner_text(self, timeout):
        if self.error:
            raise self.error
        return self.text


class _FakePage:
    def __init__(self, text=None, error=None, url="https://example.test/path?token=secret"):
        self.url = url
        self._text = text
        self._error = error

    def is_closed(self):
        return False

    def title(self):
        return "Example title"

    def locator(self, selector):
        assert selector == "body"
        return _FakeBody(self._text, self._error)


def _read_with_fake_page(page, monkeypatch):
    controller = BrowserController()
    controller.page = page
    monkeypatch.setattr(controller, "_start_impl", lambda: True)
    return controller._read_current_page_impl(max_chars=12000, timeout_ms=10000)


def test_page_reader_extracts_structured_content_without_url_secrets(monkeypatch):
    result = _read_with_fake_page(
        _FakePage("Overview\napi_key=do-not-expose\nUseful details"),
        monkeypatch,
    )

    assert result["ok"] is True
    assert result["extraction_status"] == "success"
    assert result["url"] == "https://example.test/path"
    assert result["title"] == "Example title"
    assert "Useful details" in result["content"]
    assert "do-not-expose" not in result["content"]


def test_page_reader_reports_empty_content_honestly(monkeypatch):
    result = _read_with_fake_page(_FakePage("   "), monkeypatch)

    assert result["ok"] is False
    assert result["status"] == "empty_content"
    assert result["content"] == ""


def test_page_reader_reports_extraction_errors(monkeypatch):
    result = _read_with_fake_page(
        _FakePage(error=TimeoutError("timed out")),
        monkeypatch,
    )

    assert result["ok"] is False
    assert result["status"] == "extraction_failed"
    assert result["extraction_status"] == "failed"


def test_page_reader_applies_content_limit(monkeypatch):
    result = _read_with_fake_page(
        _FakePage("abcdefghij"),
        monkeypatch,
    )
    # The implementation clamps limits to at least one and the public skill
    # passes the caller's limit through to the controller.
    controller = BrowserController()
    controller.page = _FakePage("abcdefghij")
    monkeypatch.setattr(controller, "_start_impl", lambda: True)
    limited = controller._read_current_page_impl(max_chars=5, timeout_ms=10000)

    assert result["ok"] is True
    assert limited["content"] == "abcde"
    assert limited["truncated"] is True


def test_structured_page_result_reaches_live_tool_unchanged(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action == "browser_read_page"

        def execute(self, action, parameters):
            return {
                "ok": True,
                "status": "extracted",
                "url": "https://example.test",
                "title": "Example",
                "content": "Actual page text",
                "extraction_status": "success",
            }

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])

    result = live_agent.execute_live_read_page({})

    assert result["ok"] is True
    assert result["content"] == "Actual page text"
    assert result["extraction_status"] == "success"
