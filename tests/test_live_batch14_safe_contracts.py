"""Safe Live-boundary tests for local mutation/result contracts."""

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


def test_batch14_schemas_reject_missing_mutation_arguments():
    for action, payload in (
        ("remember_contact", {"alias": "friend"}),
        ("forget_contact", {}),
        ("close_process", {}),
        ("zip", {"folder": "src"}),
        ("extract", {"zip": "archive.zip"}),
        ("recycle", {}),
    ):
        _payload, error = live_agent._validate_structured_parameters(action, payload)
        assert _payload is None
        assert error["status"] == "invalid_arguments"


def test_clear_notes_returns_confirmed_structured_result(monkeypatch):
    from skills.memory import notes

    monkeypatch.setattr(notes, "_save_notes", lambda values: values == [])
    monkeypatch.setattr(notes, "speak", lambda _message: None)

    result = _live_call(monkeypatch, "clear_notes", notes.clear_notes, {})

    assert result["ok"] is True
    assert result["action"] == "clear_notes"
    assert result["count"] == 0


def test_clear_notes_failure_is_not_success(monkeypatch):
    from skills.memory import notes

    monkeypatch.setattr(notes, "_save_notes", lambda _values: False)
    monkeypatch.setattr(notes, "speak", lambda _message: None)

    result = _live_call(monkeypatch, "clear_notes", notes.clear_notes, {})

    assert result["ok"] is False
    assert result["status"] == "failed"


def test_process_close_reports_termination_and_no_match_without_real_processes(monkeypatch):
    from skills.system import process

    class FakeProcess:
        info = {"pid": 42, "name": "example.exe"}

        def terminate(self):
            self.terminated = True

        def wait(self, timeout):
            return None

    fake = FakeProcess()
    monkeypatch.setattr(process.psutil, "process_iter", lambda _attrs: [fake])
    monkeypatch.setattr(process, "speak", lambda _message: None)

    closed = _live_call(
        monkeypatch,
        "close_process",
        process.process_action,
        {"process": "example"},
    )
    assert closed["ok"] is True
    assert closed["process"] == "example.exe"
    assert closed["pid"] == 42

    monkeypatch.setattr(process.psutil, "process_iter", lambda _attrs: [])
    missing = _live_call(
        monkeypatch,
        "close_process",
        process.process_action,
        {"process": "missing"},
    )
    assert missing["ok"] is True
    assert missing["status"] == "no_results"


def test_zip_and_extract_return_operation_details_with_mocked_archive_calls(monkeypatch):
    from skills.files import zip_manager

    monkeypatch.setattr(zip_manager.shutil, "make_archive", lambda output, *_args: output + ".zip")
    monkeypatch.setattr(zip_manager.shutil, "unpack_archive", lambda *_args: None)
    monkeypatch.setattr(zip_manager, "speak", lambda _message: None)

    zipped = _live_call(
        monkeypatch,
        "zip",
        zip_manager.zip_action,
        {"folder": "source", "output": "backup"},
    )
    extracted = _live_call(
        monkeypatch,
        "extract",
        zip_manager.zip_action,
        {"zip": "backup.zip", "destination": "restored"},
    )

    assert zipped["ok"] is True
    assert zipped["archive"] == "backup.zip"
    assert extracted["ok"] is True
    assert extracted["destination"] == "restored"


def test_recycle_uses_mocked_trash_boundary_and_rejects_empty_path(monkeypatch):
    from skills.files import recycle

    moved = []
    monkeypatch.setattr(recycle, "send2trash", lambda path: moved.append(path))
    monkeypatch.setattr(recycle, "speak", lambda _message: None)

    result = _live_call(
        monkeypatch,
        "recycle",
        recycle.recycle,
        {"path": "example.tmp"},
    )
    assert result["ok"] is True
    assert result["path"] == "example.tmp"
    assert moved == ["example.tmp"]

    invalid = live_agent.execute_live_capability("recycle", {})
    assert invalid["status"] == "invalid_arguments"


def test_contacts_return_truthful_save_and_remove_results(monkeypatch):
    from skills.communication import contact

    monkeypatch.setattr(contact, "add_contact", lambda alias, name: True)
    monkeypatch.setattr(contact, "remove_contact", lambda alias: True)
    monkeypatch.setattr(contact, "speak", lambda _message: None)

    saved = _live_call(
        monkeypatch,
        "remember_contact",
        contact.remember_contact,
        {"alias": "friend", "real_name": "Test Person"},
    )
    removed = _live_call(
        monkeypatch,
        "forget_contact",
        contact.forget_contact,
        {"alias": "friend"},
    )

    assert saved["ok"] is True
    assert saved["alias"] == "friend"
    assert removed["ok"] is True
    assert removed["alias"] == "friend"

    monkeypatch.setattr(contact, "remove_contact", lambda _alias: False)
    missing = _live_call(
        monkeypatch,
        "forget_contact",
        contact.forget_contact,
        {"alias": "missing"},
    )
    assert missing["ok"] is False
    assert missing["status"] == "failed"
