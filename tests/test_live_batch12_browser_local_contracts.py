"""Safe Live-boundary contracts for browser-open and local greeting actions."""

from unittest.mock import Mock

from core import live_agent
from skills.assistant import greetings
from skills.navigation import maps, translate
from skills.web import personal_links


def _live_call(monkeypatch, action, handler, payload):
    class Registry:
        def has_skill(self, name):
            return name == action

        def execute(self, name, values):
            return handler(values)

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])
    return live_agent.execute_live_capability(action, payload)


def test_batch12_schemas_validate_required_personal_link_and_maps_destination():
    assert live_agent.LIVE_CAPABILITY_SCHEMAS["welcome"]["properties"] == {}
    assert live_agent.LIVE_CAPABILITY_SCHEMAS["translate_open"]["properties"] == {}
    assert live_agent.LIVE_CAPABILITY_SCHEMAS["open_personal_link"]["required"] == ["name"]

    missing, error = live_agent._validate_structured_parameters("open_personal_link", {})
    assert missing is None
    assert error["status"] == "invalid_arguments"

    missing, error = live_agent._validate_structured_parameters("maps_directions", {})
    assert missing is None
    assert error["status"] == "invalid_arguments"


def test_maps_actions_return_browser_open_results_through_live(monkeypatch):
    opened = []
    monkeypatch.setattr(maps.webbrowser, "open_new_tab", lambda url: opened.append(url) or True)
    monkeypatch.setattr(maps, "speak", lambda _message: None)

    opened_maps = _live_call(monkeypatch, "maps_open", maps.maps_open, {})
    directions = _live_call(
        monkeypatch,
        "maps_directions",
        maps.maps_directions,
        {"destination": "Bangalore", "origin": "Mysore"},
    )

    assert opened_maps["ok"] is True
    assert opened_maps["action"] == "maps_open"
    assert directions["ok"] is True
    assert directions["action"] == "maps_directions"
    assert "origin=Mysore" in opened[-1]
    assert "destination=Bangalore" in opened[-1]


def test_maps_failure_and_missing_destination_are_truthful(monkeypatch):
    monkeypatch.setattr(maps.webbrowser, "open_new_tab", lambda _url: False)
    monkeypatch.setattr(maps, "speak", lambda _message: None)

    failed = _live_call(
        monkeypatch,
        "maps_directions",
        maps.maps_directions,
        {"destination": "Bangalore"},
    )
    missing = live_agent.execute_live_capability("maps_directions", {})

    assert failed["ok"] is False
    assert failed["status"] == "failed"
    assert missing["status"] == "invalid_arguments"


def test_translate_open_and_personal_link_use_safe_mocked_browser_boundaries(monkeypatch):
    translate_browser = Mock(return_value=True)
    monkeypatch.setattr(translate.webbrowser, "open_new_tab", translate_browser)
    monkeypatch.setattr(translate, "speak", lambda _message: None)
    translated = _live_call(monkeypatch, "translate_open", translate.translate_open, {})

    monkeypatch.setattr(personal_links, "open_personal_link", lambda name: {
        "ok": True,
        "status": "reported_success",
        "name": name,
    })
    personal = _live_call(
        monkeypatch,
        "open_personal_link",
        personal_links.personal_link_action,
        {"name": "github"},
    )

    assert translated["ok"] is True
    assert personal["ok"] is True
    assert personal["name"] == "github"
    translate_browser.assert_called_once_with(translate.GOOGLE_TRANSLATE_URL)


def test_welcome_uses_local_speaker_and_reports_completion(monkeypatch):
    speaker = Mock()
    monkeypatch.setattr(greetings, "_get_speaker", lambda: speaker)

    result = _live_call(monkeypatch, "welcome", greetings.welcome, {})

    assert result["ok"] is True
    assert result["action"] == "welcome"
    speaker.assert_called_once()
