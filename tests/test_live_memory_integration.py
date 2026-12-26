import importlib


def _memory_modules(tmp_path, monkeypatch):
    memory = importlib.import_module("ai.memory")
    monkeypatch.setattr(memory, "DB", tmp_path / "memory.db")
    memory.init_memory()
    store = importlib.import_module("ai.memory_store")
    return memory, store


def test_live_memory_tool_is_declared():
    from core.live_agent import build_live_memory_tool

    declaration = build_live_memory_tool()["function_declarations"][0]
    assert declaration["name"] == "jarvis_memory"
    assert set(declaration["parameters"]["properties"]["operation"]["enum"]) == {
        "recall", "remember", "forget", "list"
    }


def test_live_recall_uses_persistent_store(tmp_path, monkeypatch):
    _, store = _memory_modules(tmp_path, monkeypatch)
    store.remember("preferred_name", "TestUser", category="identity", keywords="name,user", importance=5)

    from core.live_agent import execute_live_memory

    result = execute_live_memory({"operation": "recall", "query": "What is my name?"})
    assert result["ok"] is True
    assert "TestUser" in result["message"]


def test_live_memory_persists_updates_and_deletion(tmp_path, monkeypatch):
    _, store = _memory_modules(tmp_path, monkeypatch)
    from core.live_agent import execute_live_memory

    saved = execute_live_memory({
        "operation": "remember",
        "key": "current_project",
        "value": "JARVIS Ultra",
        "category": "project",
    })
    assert saved["ok"] is True
    assert store.get("current_project").value == "JARVIS Ultra"

    updated = execute_live_memory({
        "operation": "remember",
        "key": "current_project",
        "value": "JARVIS Ultra Live",
        "category": "project",
    })
    assert updated["status"] == "updated"
    assert store.get("current_project").value == "JARVIS Ultra Live"
    assert len(store.list_all()) == 1

    forgotten = execute_live_memory({"operation": "forget", "key": "current_project"})
    assert forgotten["status"] == "forgotten"
    assert store.get("current_project") is None


def test_live_recall_empty_result_is_honest(tmp_path, monkeypatch):
    _memory_modules(tmp_path, monkeypatch)
    from core.live_agent import execute_live_memory

    result = execute_live_memory({"operation": "recall", "query": "What is my favorite planet?"})
    assert result["ok"] is True
    assert result["status"] == "not_found"
    assert result["memories"] == []


def test_live_learning_rejects_sensitive_and_uncertain_text(tmp_path, monkeypatch):
    _memory_modules(tmp_path, monkeypatch)
    from core.live_agent import learn_live_memory

    assert learn_live_memory("My API key is secret-value")["status"] == "sensitive_rejected"
    assert learn_live_memory("I think my project might be Orion")["status"] == "uncertain_rejected"


def test_live_learning_saves_confirmed_preference_without_duplicate(tmp_path, monkeypatch):
    _memory_modules(tmp_path, monkeypatch)
    from core.live_agent import learn_live_memory
    from ai.memory_store import list_all
    import sys
    import types

    fake_memory_ai = types.ModuleType("ai.memory_ai")
    fake_memory_ai.extract_memory = lambda text: {"remember": False}
    monkeypatch.setitem(sys.modules, "ai.memory_ai", fake_memory_ai)

    first = learn_live_memory("I prefer VS Code")
    second = learn_live_memory("I prefer VS Code")
    assert first["saved"] is True
    assert second["saved"] is True
    assert len(list_all()) == 1
