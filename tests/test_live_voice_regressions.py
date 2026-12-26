from unittest.mock import patch
import subprocess
import sys
from pathlib import Path


def _load_manager():
    """Import the manager without allowing its startup probe to use the network."""
    with patch("requests.get"):
        import voice.manager as manager
    return manager


def test_voice_agent_import_does_not_initialize_gemini_sdk():
    """Routing helpers remain usable when the optional Live SDK is unavailable."""
    root = Path(__file__).resolve().parents[1]
    probe = subprocess.run(
        [sys.executable, "-c", "import sys; import voice.agent; print('google.genai' in sys.modules)"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    assert probe.stdout.strip() == "False"


def test_gemini_live_active_suppresses_edge_tts_but_keeps_remote_text():
    manager = _load_manager()

    remote = []
    with patch.object(manager, "_gemini_live_active", return_value=True), \
         patch.object(manager, "speak_online") as edge_tts, \
         patch.object(manager, "_notify_speech_listeners", side_effect=remote.append):
        manager.speak("Opening YouTube")

    edge_tts.assert_not_called()
    assert remote == ["Opening YouTube"]


def test_non_live_mode_retains_edge_tts_path():
    manager = _load_manager()

    with patch.object(manager, "_gemini_live_active", return_value=False), \
         patch.object(manager, "is_live_execution", return_value=False), \
         patch.object(manager, "ONLINE", True), \
         patch.object(manager, "start_speech_session", return_value=object()), \
         patch.object(manager, "is_current", return_value=True), \
         patch.object(manager, "is_cancelled", return_value=False), \
         patch.object(manager, "speak_online", return_value=True) as edge_tts, \
         patch.object(manager, "HUDIntegration"):
        manager.speak("Opening YouTube", wait=False, notify_remote=False)

    edge_tts.assert_called_once()


def test_persistent_live_suppresses_edge_tts_before_audio_generation():
    manager = _load_manager()

    with patch.object(manager, "_gemini_live_active", return_value=True), \
         patch.object(manager, "is_live_execution", return_value=False), \
         patch.object(manager, "ONLINE", True), \
         patch.object(manager, "generate_audio") as generate_audio:
        result = manager.prepare_speech("A legacy worker response", object())

    assert result is None
    generate_audio.assert_not_called()
