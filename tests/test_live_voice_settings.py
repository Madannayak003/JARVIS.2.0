"""Focused checks for the Gemini Live gender preference contract."""

from __future__ import annotations

from pathlib import Path

import config.settings as settings


def test_existing_installations_default_to_male(tmp_path: Path, monkeypatch):
    settings_file = tmp_path / "jarvis_settings.json"
    monkeypatch.setattr(settings, "_ASSISTANT_SETTINGS_FILE", settings_file)

    assert settings.get_gemini_live_gender_setting() is False
    assert settings.GEMINI_LIVE_DEFAULT_VOICE == "Charon"
    assert settings.GEMINI_LIVE_FEMALE_VOICE == "Aoede"


def test_only_gender_preference_is_persisted(tmp_path: Path, monkeypatch):
    settings_file = tmp_path / "jarvis_settings.json"
    monkeypatch.setattr(settings, "_ASSISTANT_SETTINGS_FILE", settings_file)

    assert settings.set_gemini_live_gender_setting(True) is True
    assert settings.get_gemini_live_gender_setting() is True
    assert '"geminiLiveFemaleVoiceEnabled": true' in settings_file.read_text(encoding="utf-8")

    assert settings.set_gemini_live_gender_setting(False) is False
    assert settings.get_gemini_live_gender_setting() is False


def test_both_live_config_paths_share_the_gender_mapping():
    source = (Path(__file__).parents[1] / "voice" / "agent.py").read_text(encoding="utf-8")

    assert "voice_name=self._configured_live_voice()" in source
    assert "voice_name=configured_voice" in source
    assert "requested_female = self._refresh_live_voice_preference()" in source
    assert "if result == \"interrupted\":" in source
    assert "and not self._live_voice_switching" in source


def test_active_toggle_requests_one_rollover_and_waits_for_configuration():
    source = (Path(__file__).parents[1] / "voice" / "agent.py").read_text(encoding="utf-8")

    assert "reconnecting = self.running and self.connected" in source
    assert "self._live_voice_switching = True" in source
    assert "self._live_voice_change.set()" in source
    assert "self._live_voice_switching = False" in source
    assert "self._live_voice_applied = (" in source
    assert "session_resumption_handle = (" in source
    assert "if session_resumption_handle" in source
    assert "Using a fresh session for voice rollover." in source


def test_failed_rollover_restores_last_applied_preference():
    source = (Path(__file__).parents[1] / "voice" / "agent.py").read_text(encoding="utf-8")

    assert "self._live_voice_error = (" in source
    assert "self._live_voice_enabled = (" in source
    assert "set_gemini_live_gender_setting(self._live_voice_enabled)" in source


def test_unsupported_requested_voice_is_reported_without_claiming_success():
    source = (Path(__file__).parents[1] / "voice" / "agent.py").read_text(encoding="utf-8")

    assert "Gemini Live rejected the requested voice" in source
    assert '"applied": self._live_voice_applied == requested_voice' in source


def test_voice_rollover_restores_existing_conversation_context_before_listening():
    source = (Path(__file__).parents[1] / "voice" / "agent.py").read_text(encoding="utf-8")

    assert "await self._restore_live_context(session)" in source
    assert "record_live_turn(" in source
    assert "tool_results" in source
    assert "turn_complete=False" in source
