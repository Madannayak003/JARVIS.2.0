from urllib.parse import parse_qs, urlparse

from core import registry
from core.live_agent import (
    LIVE_CAPABILITY_SCHEMAS,
    _validate_structured_parameters,
    build_live_capability_tool,
    execute_live_capability,
)
from core.routers.browser_router import browser_route
from skills.navigation import maps


def test_maps_actions_are_registered_and_exposed_to_live():
    assert registry.has_skill("maps_open")
    assert registry.has_skill("maps_directions")
    assert "maps_open" in LIVE_CAPABILITY_SCHEMAS
    assert "maps_directions" in LIVE_CAPABILITY_SCHEMAS

    declarations = build_live_capability_tool()["function_declarations"]
    by_name = {item["name"]: item for item in declarations}
    assert "jarvis_capability__maps_open" in by_name
    assert "jarvis_capability__maps_directions" in by_name
    assert by_name["jarvis_capability__maps_directions"]["parameters"]["required"] == ["destination"]


def test_live_maps_parameters_preserve_origin_and_destination():
    payload, error = _validate_structured_parameters(
        "maps_directions",
        {"origin": "Suttru", "destination": "Bangalore"},
    )
    assert error is None
    assert payload == {"origin": "Suttru", "destination": "Bangalore"}

    missing, error = _validate_structured_parameters("maps_directions", {})
    assert missing is None
    assert error["status"] == "invalid_arguments"
    assert "missing required parameter: destination" in error["errors"]


def test_legacy_maps_aliases_preserve_destination_only_and_origin_routes():
    assert browser_route("open google maps") == [{"action": "maps_open"}]
    assert browser_route("navigate to Bangalore") == [
        {"action": "maps_directions", "destination": "bangalore"}
    ]
    assert browser_route("navigate from Suttru to Bangalore") == [
        {
            "action": "maps_directions",
            "origin": "suttru",
            "destination": "bangalore",
        }
    ]


def test_maps_open_uses_browser_result_contract(monkeypatch):
    opened = []
    monkeypatch.setattr(maps.webbrowser, "open_new_tab", lambda url: opened.append(url) or True)
    monkeypatch.setattr(maps, "speak", lambda _message: None)

    assert maps.maps_open() is True
    assert opened == ["https://www.google.com/maps/?api=1"]


def test_maps_directions_builds_supported_urls_and_handles_missing_destination(monkeypatch):
    opened = []
    monkeypatch.setattr(maps.webbrowser, "open_new_tab", lambda url: opened.append(url) or True)
    monkeypatch.setattr(maps, "speak", lambda _message: None)

    assert maps.maps_directions({"destination": "Bangalore"}) is True
    query = parse_qs(urlparse(opened[-1]).query)
    assert query["api"] == ["1"]
    assert query["destination"] == ["Bangalore"]
    assert query["travelmode"] == ["driving"]
    assert query["dir_action"] == ["navigate"]
    assert "origin" not in query

    assert maps.maps_directions({"origin": "Suttru", "destination": "Bangalore"}) is True
    query = parse_qs(urlparse(opened[-1]).query)
    assert query["origin"] == ["Suttru"]
    assert query["destination"] == ["Bangalore"]

    assert maps.maps_directions({}) is False
    assert len(opened) == 2


def test_live_maps_execution_uses_registered_handler_and_reports_browser_failure(monkeypatch):
    monkeypatch.setattr(maps.webbrowser, "open_new_tab", lambda _url: False)
    monkeypatch.setattr(maps, "speak", lambda _message: None)

    result = execute_live_capability("maps_directions", {"destination": "Bangalore"})
    assert result["ok"] is False
    assert result["status"] == "failed"
    assert result["action"] == "maps_directions"
