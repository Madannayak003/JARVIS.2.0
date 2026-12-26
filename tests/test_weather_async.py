import asyncio

from core.live_execution import live_execution
from skills.network import weather as weather_module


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


def test_current_location_sync_context_awaits_location_service(monkeypatch):
    async def fake_location():
        return {
            "latitude": 12.97,
            "longitude": 77.59,
            "accuracy": 10,
            "source": "test",
        }

    monkeypatch.setattr(weather_module.location_service, "get_location", fake_location)
    monkeypatch.setattr(weather_module.asyncio, "run", _run_immediately)

    result = weather_module._detect_current_location()

    assert result["latitude"] == 12.97
    assert result["longitude"] == 77.59


def test_current_location_async_context_awaits_location_service(monkeypatch):
    async def fake_location():
        return {
            "latitude":  Mysore_LATITUDE,
            "longitude":  Mysore_LONGITUDE,
            "accuracy": 20,
            "source": "test",
        }

    Mysore_LATITUDE = 12.30
    Mysore_LONGITUDE = 76.65
    monkeypatch.setattr(weather_module.location_service, "get_location", fake_location)

    result = _run_immediately(weather_module._detect_current_location_async())

    assert result["latitude"] == Mysore_LATITUDE
    assert result["longitude"] == Mysore_LONGITUDE


def test_current_weather_supports_sync_and_async_boundaries(monkeypatch):
    resolved = {
        "name": "Bengaluru",
        "latitude": 12.97,
        "longitude": 77.59,
    }
    monkeypatch.setattr(weather_module, "_resolve_location", lambda location: resolved)
    monkeypatch.setattr(weather_module, "_resolve_location_async", lambda location: _resolved())
    monkeypatch.setattr(weather_module, "_get_weather", lambda latitude, longitude: WEATHER_PAYLOAD)
    monkeypatch.setattr(weather_module.asyncio, "to_thread", _to_thread_immediately)

    sync_result = weather_module.get_current_weather("Bengaluru")
    async_result = _run_immediately(weather_module.get_current_weather_async("Bengaluru"))

    assert sync_result["temperature"] == 24.0
    assert async_result["condition"] == "mainly clear skies"


async def _resolved():
    return {
        "name": "Bengaluru",
        "latitude": 12.97,
        "longitude": 77.59,
    }


def test_live_weather_schedules_and_drains_async_lookup(monkeypatch):
    spoken = []
    scheduled = []

    async def fake_resolve(location):
        return {
            "name": "Bengaluru",
            "latitude": 12.97,
            "longitude": 77.59,
        }

    monkeypatch.setattr(weather_module, "_resolve_location_async", fake_resolve)
    monkeypatch.setattr(weather_module, "_get_weather", lambda latitude, longitude: WEATHER_PAYLOAD)
    monkeypatch.setattr(weather_module.asyncio, "to_thread", _to_thread_immediately)
    monkeypatch.setattr(weather_module.asyncio, "get_running_loop", lambda: object())
    monkeypatch.setattr(
        "core.live_execution.schedule_live_task",
        lambda coroutine: scheduled.append(coroutine) or True,
    )
    monkeypatch.setattr(weather_module, "speak", spoken.append)

    with live_execution(loop=object()):
        result = weather_module.weather({})
    assert result["status"] == "pending_weather"
    assert scheduled
    _run_immediately(scheduled.pop())
    assert spoken and "Bengaluru" in spoken[0]


def test_ip_location_uses_ipwho_once_after_ipapi_rate_limit(monkeypatch):
    calls = []

    class RateLimitedResponse:
        status_code = 429

        def raise_for_status(self):
            raise weather_module.requests.HTTPError("rate limited")

        def json(self):
            return {}

    class FallbackResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "success": True,
                "city": "Bengaluru",
                "country": "India",
                "latitude": 12.97,
                "longitude": 77.59,
            }

    def fake_get(url, **kwargs):
        calls.append(url)
        return RateLimitedResponse() if "ipapi.co" in url else FallbackResponse()

    monkeypatch.setattr(weather_module.requests, "get", fake_get)

    result = weather_module._detect_ip_location()

    assert result["name"] == "Bengaluru"
    assert calls == ["https://ipapi.co/json/", "https://ipwho.is/"]


def _run_immediately(coroutine):
    try:
        coroutine.send(None)
    except StopIteration as completed:
        return completed.value
    raise AssertionError("Test coroutine unexpectedly suspended")


async def _to_thread_immediately(function, *args, **kwargs):
    return function(*args, **kwargs)
