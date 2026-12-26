"""Safe structured result and schema tests for Batch 7 file capabilities."""

from core import live_agent


def test_file_info_and_search_return_structured_results(monkeypatch, tmp_path):
    from skills.files import file_info
    from skills.utilities import search

    target = tmp_path / "report.txt"
    target.write_text("hello", encoding="utf-8")
    monkeypatch.setattr(file_info, "speak", lambda _text: None)
    info_result = file_info.info({"path": str(target)})
    assert info_result["ok"] is True
    assert info_result["type"] == "file"
    assert info_result["size"] == 5

    monkeypatch.setattr(search, "speak", lambda _text: None)
    monkeypatch.setattr(search, "search_files", lambda query, extension: ["C:/one.txt", "C:/two.txt"])
    monkeypatch.setattr(search, "set_files", lambda payload: None)
    search_result = search.search_action({"query": "report"})
    assert search_result == {
        "ok": True,
        "status": "reported_success",
        "action": "search_file",
        "items": ["C:/one.txt", "C:/two.txt"],
        "count": 2,
    }


def test_file_intelligence_request_schemas_inject_action(monkeypatch):
    actions = {"file_intelligence_request", "file_question_request", "file_search_request"}

    class Registry:
        def has_skill(self, action):
            return action in actions

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    payloads = {
        "file_intelligence_request": {"request": "summarize this"},
        "file_question_request": {"question": "what is this about?"},
        "file_search_request": {"query": "invoice"},
    }
    calls = []
    for action, payload in payloads.items():
        result = live_agent.execute_live_capability(
            action,
            payload,
            executor=lambda name, values: calls.append((name, dict(values)))
            or {"ok": True, "status": "mocked_success", "action": name},
        )
        assert result["ok"] is True
    assert calls == [
        ("file_intelligence_request", {"request": "summarize this", "action": "file_intelligence_request"}),
        ("file_question_request", {"question": "what is this about?", "action": "file_question_request"}),
        ("file_search_request", {"query": "invoice", "action": "file_search_request"}),
    ]


def test_file_intelligence_required_arguments_fail_before_executor(monkeypatch):
    class Registry:
        def has_skill(self, _action):
            return True

    monkeypatch.setattr(live_agent, "_registry", lambda: Registry())
    called = []
    for action in ("file_intelligence_request", "file_question_request", "file_search_request"):
        result = live_agent.execute_live_capability(action, {}, executor=lambda *args: called.append(args))
        assert result["status"] == "invalid_arguments"
    assert called == []
