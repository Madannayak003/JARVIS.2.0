"""Safe Live-boundary tests for weather and news result truthfulness."""

from core import live_agent
from skills.news import news
from skills.network import weather


WEATHER_PAYLOAD = {
    "current": {
        "temperature_2m": 24.0,
        "apparent_temperature": 25.0,
        "relative_humidity_2m": 60,
        "precipitation": 0,
        "weather_code": 1,
        "wind_speed_10m": 8,
    }
}


def _live_call(monkeypatch, action, handler, payload):
    class Registry:
        def has_skill(self, name):
            return name == action

        def execute(self, name, values):
            return handler(values)

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])
    return live_agent.execute_live_capability(action, payload)


def test_weather_sync_returns_measured_fields_to_live(monkeypatch):
    resolved = {"name": "Bengaluru", "latitude": 12.97, "longitude": 77.59}
    monkeypatch.setattr(weather, "_resolve_location", lambda _location: resolved)
    monkeypatch.setattr(weather, "_get_weather", lambda _lat, _lon: WEATHER_PAYLOAD)
    monkeypatch.setattr(weather, "speak", lambda _message: None)

    result = _live_call(monkeypatch, "weather", weather._weather_sync, {"location": "Bengaluru"})

    assert result["ok"] is True
    assert result["location"] == "Bengaluru"
    assert result["temperature"] == 24.0
    assert result["condition"] == "mainly clear skies"
    assert result["humidity"] == 60


def test_weather_async_returns_the_same_structured_result(monkeypatch):
    resolved = {"name": "Bengaluru", "latitude": 12.97, "longitude": 77.59}

    async def resolve(_location):
        return resolved

    async def to_thread(function, *args, **kwargs):
        return function(*args, **kwargs)

    monkeypatch.setattr(weather, "_resolve_location_async", resolve)
    monkeypatch.setattr(weather, "_get_weather", lambda _lat, _lon: WEATHER_PAYLOAD)
    monkeypatch.setattr(weather.asyncio, "to_thread", to_thread)
    monkeypatch.setattr(weather, "speak", lambda _message: None)

    result = _run_coroutine(weather._weather_async({"location": "Bengaluru"}))

    assert result["ok"] is True
    assert result["action"] == "weather"
    assert result["weather_code"] == 1


def test_weather_unavailable_path_is_failed_not_success(monkeypatch):
    monkeypatch.setattr(weather, "_resolve_location", lambda _location: None)
    monkeypatch.setattr(weather, "speak", lambda _message: None)

    result = _live_call(monkeypatch, "weather", weather._weather_sync, {})

    assert result["ok"] is False
    assert result["status"] == "failed"


def test_news_unavailable_and_exception_paths_do_not_report_truthy_text(monkeypatch):
    monkeypatch.setattr(news, "get_morning_brief", lambda: None)
    unavailable = _live_call(monkeypatch, "get_news", news.get_news, {})
    assert unavailable["ok"] is False
    assert unavailable["status"] == "failed"

    monkeypatch.setattr(news, "get_morning_brief", lambda: (_ for _ in ()).throw(RuntimeError("offline")))
    failed = _live_call(monkeypatch, "get_news", news.get_news, {})
    assert failed["ok"] is False
    assert failed["status"] == "failed"


def test_news_success_preserves_the_legacy_spoken_text_result(monkeypatch):
    monkeypatch.setattr(news, "get_morning_brief", lambda: "Top headline")

    result = _live_call(monkeypatch, "get_news", news.get_news, {})

    assert result["ok"] is True
    assert result["message"] == "Top headline"


def _run_coroutine(coroutine):
    try:
        coroutine.send(None)
    except StopIteration as completed:
        return completed.value
    raise AssertionError("Coroutine unexpectedly suspended")
