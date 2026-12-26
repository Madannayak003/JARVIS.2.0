"""Safe Live-boundary tests for browser and YouTube capabilities."""

from core import live_agent


def _live_call(monkeypatch, action, handler, payload):
    class Registry:
        def has_skill(self, name):
            return name == action

        def execute(self, name, values):
            return handler(values)

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    monkeypatch.setattr(live_agent, "get_live_responses", lambda: [])
    return live_agent.execute_live_capability(action, payload)


def test_batch15_youtube_schemas_are_registered_and_validate():
    for action in (
        "youtube_play_first",
        "youtube_pause",
        "youtube_resume",
        "youtube_next",
        "youtube_previous",
    ):
        assert action in live_agent.LIVE_CAPABILITY_SCHEMAS
        assert live_agent.LIVE_CAPABILITY_SCHEMAS[action]["properties"] is not None

    payload, error = live_agent._validate_structured_parameters(
        "youtube_play_first", {"query": "test"}
    )
    assert error is None
    assert payload == {"query": "test"}


def test_google_search_returns_browser_context_results_to_live(monkeypatch):
    from skills.browser import browser_ai

    monkeypatch.setattr(browser_ai, "is_live_execution", lambda: True)
    monkeypatch.setattr(browser_ai.browser, "search_google", lambda _query: True)
    monkeypatch.setattr(
        browser_ai.browser_context,
        "set_search",
        lambda **kwargs: None,
    )
    monkeypatch.setattr(
        browser_ai.browser_context,
        "search_snapshot",
        lambda: {"query": "python", "platform": "google", "results": [{"position": 1, "title": "Python", "url": "https://python.org"}]},
    )
    monkeypatch.setattr(browser_ai.browser_context, "set_page", lambda **kwargs: None)

    result = _live_call(
        monkeypatch,
        "google_search",
        browser_ai.ai_google,
        {"query": "python"},
    )

    assert result["ok"] is True
    assert result["result_count"] == 1
    assert result["results"][0]["url"] == "https://python.org"


def test_google_search_failure_is_not_reported_as_success(monkeypatch):
    from skills.browser import browser_ai

    monkeypatch.setattr(browser_ai.browser, "search_google", lambda _query: False)
    monkeypatch.setattr(browser_ai, "is_live_execution", lambda: True)

    result = _live_call(
        monkeypatch,
        "google_search",
        browser_ai.ai_google,
        {"query": "python"},
    )

    assert result["ok"] is False
    assert result["status"] == "failed"


def test_open_returns_target_details_and_failure_is_truthful(monkeypatch):
    from skills.browser import browser_ai

    monkeypatch.setattr(browser_ai, "is_live_execution", lambda: True)
    monkeypatch.setattr(browser_ai.navigation, "open", lambda _url: True)
    monkeypatch.setattr(browser_ai.browser_context, "set_page", lambda **kwargs: None)

    opened = _live_call(monkeypatch, "open", browser_ai.ai_open, {"app": "youtube"})
    assert opened["ok"] is True
    assert opened["url"] == browser_ai.SITES["youtube"]

    monkeypatch.setattr(browser_ai.navigation, "open", lambda _url: False)
    failed = _live_call(monkeypatch, "open", browser_ai.ai_open, {"app": "youtube"})
    assert failed["ok"] is False
    assert failed["status"] == "failed"


def test_youtube_pause_and_resume_preserve_verified_failure_states(monkeypatch):
    from skills.browser import youtube

    monkeypatch.setattr(youtube, "is_live_execution", lambda: True)
    monkeypatch.setattr(youtube.browser, "pause_video", lambda: True)
    monkeypatch.setattr(youtube.browser, "resume_video", lambda: False)

    paused = _live_call(monkeypatch, "youtube_pause", youtube.youtube_pause, {})
    resumed = _live_call(monkeypatch, "youtube_resume", youtube.youtube_resume, {})

    assert paused["ok"] is True
    assert paused["playback_state_verified"] is True
    assert resumed["ok"] is False
    assert resumed["status"] == "failed"


def test_youtube_queue_navigation_reports_success_and_empty_queue(monkeypatch):
    from skills.browser import youtube

    monkeypatch.setattr(youtube, "is_live_execution", lambda: True)
    monkeypatch.setattr(youtube, "speak", lambda _message: None)
    monkeypatch.setattr(youtube.browser, "play_video", lambda _video_id: True)
    youtube.youtube_queue = [
        {"title": "First", "video_id": "v1"},
        {"title": "Second", "video_id": "v2"},
    ]
    youtube.youtube_index = 0
    monkeypatch.setattr(youtube.browser_context, "set_current_youtube", lambda _index: None)

    next_result = _live_call(monkeypatch, "youtube_next", youtube.youtube_next, {})
    assert next_result["ok"] is True
    assert next_result["video_id"] == "v2"

    youtube.youtube_queue = []
    empty = _live_call(monkeypatch, "youtube_next", youtube.youtube_next, {})
    assert empty["ok"] is False
    assert empty["status"] == "failed"


def test_youtube_play_first_and_previous_return_navigation_details(monkeypatch):
    from skills.browser import youtube

    monkeypatch.setattr(youtube, "is_live_execution", lambda: True)
    monkeypatch.setattr(youtube, "speak", lambda _message: None)
    monkeypatch.setattr(youtube, "get_video_list", lambda _query, _limit: [{"title": "First", "video_id": "v1"}])
    monkeypatch.setattr(youtube.browser, "play_video", lambda _video_id: True)
    monkeypatch.setattr(youtube.browser_context, "set_search", lambda **kwargs: None)
    monkeypatch.setattr(youtube.browser_context, "set_youtube_queue", lambda **kwargs: None)
    monkeypatch.setattr(youtube.browser_context, "set_current_youtube", lambda _index: None)

    first = _live_call(
        monkeypatch,
        "youtube_play_first",
        youtube.youtube_play_first,
        {"query": "test"},
    )
    assert first["ok"] is True
    assert first["video_id"] == "v1"

    youtube.youtube_queue = [
        {"title": "First", "video_id": "v1"},
        {"title": "Second", "video_id": "v2"},
    ]
    youtube.youtube_index = 1
    previous = _live_call(monkeypatch, "youtube_previous", youtube.youtube_previous, {})
    assert previous["ok"] is True
    assert previous["video_id"] == "v1"
