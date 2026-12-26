"""Safe Live-boundary contract tests for Spotify actions."""

from core import live_agent


PAYLOADS = {
    "spotify_open": {},
    "spotify_close": {},
    "spotify_next": {},
    "spotify_previous": {},
    "spotify_pause": {},
    "spotify_play": {},
    "spotify_volume_up": {},
    "spotify_volume_down": {},
    "spotify_play_song": {"song": "test track"},
}


def test_spotify_actions_validate_and_reach_executor(monkeypatch):
    class Registry:
        def has_skill(self, action):
            return action in PAYLOADS

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    calls = []
    for action, payload in PAYLOADS.items():
        result = live_agent.execute_live_capability(
            action,
            payload,
            executor=lambda name, values: calls.append((name, dict(values)))
            or {"ok": True, "status": "mocked_success", "action": name},
        )
        assert result["ok"] is True
        assert result["action"] == action
    assert [name for name, _ in calls] == list(PAYLOADS)
    assert calls[-1][1] == {"song": "test track"}


def test_spotify_play_song_requires_a_song_without_calling_executor(monkeypatch):
    class Registry:
        def has_skill(self, _action):
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    called = []
    result = live_agent.execute_live_capability(
        "spotify_play_song", {}, executor=lambda *args: called.append(args)
    )
    assert result["status"] == "invalid_arguments"
    assert called == []
