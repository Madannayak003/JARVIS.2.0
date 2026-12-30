import unittest
from unittest.mock import Mock, patch

from core.live_agent import LIVE_CAPABILITY_SCHEMAS, _validate_structured_parameters, execute_live_capability
from core.live_execution import resolve_live_task_results
from core.routers.memory_router import memory_route
from core.routers.vision_router import vision_route
from core.routers.whatsapp_router import whatsapp_route
from core.routers.system_router import system_route
from voice.agent import _live_whatsapp_schedule_key


class LiveRoutingRegressionTests(unittest.TestCase):
    def test_photo_and_screenshot_have_distinct_routes(self):
        self.assertEqual(vision_route("take a photo"), [{"action": "capture"}])
        self.assertEqual(vision_route("capture a photo with my camera"), [{"action": "capture"}])
        self.assertIsNone(vision_route("take a screenshot"))

    def test_reminder_router_preserves_text_and_time(self):
        plan = memory_route("remind me in 30 seconds to drink water")
        self.assertEqual(plan[0]["action"], "create_reminder")
        self.assertEqual(plan[0]["text"], "drink water")
        self.assertTrue(plan[0]["remind_at"])

    def test_live_schemas_expose_camera_and_reminders(self):
        for action in ("capture", "camera_preview", "camera_status", "screenshot", "create_reminder", "list_reminders", "cancel_reminder", "create_schedule", "list_schedules", "cancel_schedule"):
            self.assertIn(action, LIVE_CAPABILITY_SCHEMAS)

    def test_live_schemas_expose_distinct_system_controls(self):
        for action in ("lock", "shutdown", "pc_shutdown", "pc_restart", "terminate_jarvis"):
            self.assertIn(action, LIVE_CAPABILITY_SCHEMAS)

        shutdown = LIVE_CAPABILITY_SCHEMAS["shutdown"]
        self.assertEqual(shutdown["properties"], {})
        self.assertEqual(LIVE_CAPABILITY_SCHEMAS["pc_shutdown"]["properties"]["confirmed"]["type"], "boolean")
        self.assertIn("close JARVIS", LIVE_CAPABILITY_SCHEMAS["terminate_jarvis"]["purpose"])

        self.assertIn("running_apps", LIVE_CAPABILITY_SCHEMAS)
        self.assertIn("Windows", LIVE_CAPABILITY_SCHEMAS["running_apps"]["purpose"])
        self.assertIn("Windows", LIVE_CAPABILITY_SCHEMAS["android_foreground_app"]["purpose"])

    def test_system_router_separates_windows_and_application_shutdown(self):
        self.assertEqual(system_route("lock my screen"), [{"action": "lock"}])
        self.assertEqual(system_route("lock this computer"), [{"action": "lock"}])
        self.assertEqual(system_route("shut down my computer"), [{"action": "pc_shutdown"}])
        self.assertEqual(system_route("turn off windows"), [{"action": "pc_shutdown"}])
        self.assertEqual(system_route("shut yourself down"), [{"action": "shutdown"}])
        self.assertEqual(system_route("close the jarvis application"), [{"action": "shutdown"}])
        self.assertEqual(system_route("running apps"), [{"action": "running_apps"}])
        self.assertEqual(system_route("list running applications"), [{"action": "running_apps"}])

    def test_shutdown_confirmation_argument_is_boolean(self):
        payload, error = _validate_structured_parameters("pc_shutdown", {"confirmed": True})
        self.assertEqual(payload, {"confirmed": True, "action": "pc_shutdown"})
        self.assertIsNone(error)
        payload, error = _validate_structured_parameters("pc_shutdown", {"confirmed": "yes"})
        self.assertIsNone(payload)
        self.assertEqual(error["status"], "invalid_arguments")

        for action in (
            "whatsapp_open", "whatsapp_close", "whatsapp_send_message",
            "whatsapp_wait_contact", "whatsapp_wait_message",
            "schedule_whatsapp_message", "list_scheduled_whatsapp",
            "cancel_scheduled_whatsapp", "reschedule_scheduled_whatsapp",
            "whatsapp_send_latest_photo", "whatsapp_send_latest_screenshot",
            "whatsapp_send_file", "whatsapp_send_selected_file",
            "whatsapp_call", "whatsapp_video_call",
        ):
            self.assertIn(action, LIVE_CAPABILITY_SCHEMAS)

    def test_whatsapp_capability_parameters_match_registered_skills(self):
        payload, error = _validate_structured_parameters(
            "whatsapp_send_message",
            {"contact": "me", "message": "hello"},
        )
        self.assertEqual(payload, {"contact": "me", "message": "hello"})
        self.assertIsNone(error)

        payload, error = _validate_structured_parameters(
            "schedule_whatsapp_message",
            {"contact": "me", "message": "hello", "send_at": "2026-10-18T20:00:00"},
        )
        self.assertEqual(payload["contact"], "me")
        self.assertIsNone(error)

    def test_whatsapp_router_separates_immediate_and_scheduled_messages(self):
        immediate = whatsapp_route("send whatsapp to me saying hello")
        scheduled = whatsapp_route("send whatsapp to me in 10 seconds saying hello")
        self.assertEqual(immediate[0]["action"], "whatsapp_send_message")
        self.assertEqual(scheduled[0]["action"], "schedule_whatsapp_message")

    def test_duplicate_whatsapp_schedule_key_is_payload_specific(self):
        first = {"contact": "me", "message": "hello", "send_at": "2026-10-18T20:00:30+05:30"}
        same = dict(first)
        separate = {**first, "send_at": "2026-10-18T20:01:30+05:30"}
        self.assertEqual(_live_whatsapp_schedule_key(first), _live_whatsapp_schedule_key(same))
        self.assertNotEqual(_live_whatsapp_schedule_key(first), _live_whatsapp_schedule_key(separate))

    def test_live_schemas_expose_existing_spotify_capabilities(self):
        for action in ("spotify_open", "spotify_close", "spotify_play", "spotify_pause", "spotify_next", "spotify_previous", "spotify_play_song"):
            self.assertIn(action, LIVE_CAPABILITY_SCHEMAS)
        payload, error = _validate_structured_parameters("spotify_play_song", {"song": "Daft Punk"})
        self.assertEqual(payload["song"], "Daft Punk")
        self.assertIsNone(error)

    def test_generic_spotify_play_pause_route_to_local_controls(self):
        from core.fast_router import fast_route

        self.assertEqual(fast_route("play"), [{"action": "spotify_play"}])
        self.assertEqual(fast_route("play music"), [{"action": "spotify_play"}])
        self.assertEqual(fast_route("pause"), [{"action": "spotify_pause"}])
        self.assertEqual(fast_route("resume music"), [{"action": "spotify_play"}])

    def test_reminder_arguments_are_validated(self):
        payload, error = _validate_structured_parameters("create_reminder", {"text": "drink water", "remind_at": "2026-10-10T20:00:00"})
        self.assertEqual(payload["text"], "drink water")
        self.assertIsNone(error)
        payload, error = _validate_structured_parameters("cancel_reminder", {"id": "1"})
        self.assertIsNone(payload)
        self.assertEqual(error["status"], "invalid_arguments")

    def test_live_result_preserves_false_and_structured_success(self):
        fake_registry = Mock()
        fake_registry.has_skill.return_value = True
        with patch("core.live_agent._registry", return_value=fake_registry):
            failed = execute_live_capability("capture", {}, executor=lambda action, data: False)
            succeeded = execute_live_capability("capture", {}, executor=lambda action, data: {"ok": True, "path": "photo.jpg"})
        self.assertFalse(failed["ok"])
        self.assertTrue(succeeded["ok"])
        self.assertEqual(succeeded["action"], "capture")

    def test_delayed_results_are_truthful(self):
        pending = {"ok": True, "status": "pending_weather", "message": "scheduled"}
        self.assertEqual(resolve_live_task_results(pending, [True], "weather")["status"], "completed")
        self.assertEqual(resolve_live_task_results(pending, [{"ok": True, "status": "reported_success", "message": "22 C"}], "weather")["message"], "22 C")
        self.assertFalse(resolve_live_task_results(pending, [False], "weather")["ok"])
        self.assertFalse(resolve_live_task_results(pending, [RuntimeError("boom")], "weather")["ok"])
        self.assertEqual(resolve_live_task_results(pending, [None], "weather")["status"], "pending_weather")


if __name__ == "__main__":
    unittest.main()
