"""Safe regression coverage for the non-Android file action boundary."""


def test_file_actions_reach_safe_path_validation(monkeypatch, tmp_path):
    from skills.files import files

    monkeypatch.setattr(files, "speak", lambda _text: None)
    missing = str(tmp_path / "missing-item")
    cases = [
        ("open_file", {"path": missing}),
        ("open_folder", {"path": missing}),
        ("create_folder", {"path": ""}),
        ("create_file", {"path": ""}),
        ("copy", {"source": missing, "destination": str(tmp_path / "copy")}),
        ("move", {"source": missing, "destination": str(tmp_path / "move")}),
        ("delete", {"path": missing}),
        ("rename", {"source": missing, "destination": str(tmp_path / "rename")}),
    ]

    for action, payload in cases:
        result = files.file_action({"action": action, **payload})
        assert result is False, action


def test_file_path_helper_reports_missing_paths_without_name_error(tmp_path):
    from skills.files import files

    assert files._path_exists(str(tmp_path / "not-there")) is False
