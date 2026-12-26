"""Safe result-contract tests for Batch 9 local persistence actions."""

from core import live_agent


def test_note_and_schedule_results_are_structured(monkeypatch):
    from skills.memory import notes
    from skills.automation import scheduling

    stored_notes = []
    monkeypatch.setattr(notes, "_load_notes", lambda: list(stored_notes))

    def save_notes(values):
        stored_notes[:] = values
        return True

    monkeypatch.setattr(notes, "_save_notes", save_notes)
    monkeypatch.setattr(notes, "speak", lambda _text: None)
    note_result = notes.create_note({"text": "batch nine"})
    assert note_result == {
        "ok": True,
        "status": "reported_success",
        "action": "create_note",
        "item": {"text": "batch nine"},
        "count": 1,
    }

    schedules = [{"id": 3, "command": "time", "status": "pending"}]
    monkeypatch.setattr(scheduling, "_load", lambda: list(schedules))
    schedule_result = scheduling.list_schedules({})
    assert schedule_result == schedules


def test_batch9_empty_results_are_explicit(monkeypatch):
    from skills.memory import notes
    from skills.automation import scheduling

    monkeypatch.setattr(notes, "_load_notes", lambda: [])
    monkeypatch.setattr(notes, "speak", lambda _text: None)
    assert notes.create_note({}) is False
    monkeypatch.setattr(scheduling, "_load", lambda: [])
    result = scheduling.list_schedules({})
    assert result == []

    live_result = live_agent.execute_live_capability(
        "list_schedules", {}, executor=lambda *_args: []
    )
    assert live_result["status"] == "no_results"
    assert live_result["items"] == []
    assert live_result["count"] == 0
