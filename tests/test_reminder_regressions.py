from datetime import datetime, timedelta

import pytest


def test_relative_resolution_uses_one_aware_reference_across_units():
    from core.reminder_time import local_now, resolve_reminder_time

    reference = local_now(datetime(2026, 12, 31, 23, 59, 55))
    assert resolve_reminder_time("in 10 seconds", reference) == reference + timedelta(seconds=10)
    assert resolve_reminder_time("30 seconds from now", reference) == reference + timedelta(seconds=30)
    assert resolve_reminder_time("in 1 minute", reference) == reference + timedelta(minutes=1)
    assert resolve_reminder_time("in 2 hours", reference) == reference + timedelta(hours=2)


def test_absolute_clock_and_day_rollover_are_timezone_aware():
    from core.reminder_time import local_now, resolve_reminder_time

    reference = local_now(datetime(2026, 1, 15, 16, 0))
    assert resolve_reminder_time("tomorrow at 9:05 PM", reference).hour == 21
    assert resolve_reminder_time("tomorrow at 18:30", reference).hour == 18
    assert resolve_reminder_time("tomorrow at noon", reference).hour == 12
    assert resolve_reminder_time("tomorrow at midnight", reference).hour == 0


@pytest.mark.parametrize("value", ["10", "tomorrow sometime", "25:90", "2026-01-14 10:00"])
def test_invalid_ambiguous_and_past_times_are_rejected(value):
    from core.reminder_time import ReminderTimeError, local_now, resolve_reminder_time

    reference = local_now(datetime(2026, 1, 15, 16, 0))
    with pytest.raises(ReminderTimeError):
        resolve_reminder_time(value, reference)


def test_create_is_persistent_and_idempotent_for_one_invocation(tmp_path, monkeypatch):
    import skills.memory.reminders as reminders
    from core.reminder_time import local_now, normalize_stored_datetime

    monkeypatch.setattr(reminders, "REMINDERS_FILE", tmp_path / "reminders.json")
    monkeypatch.setattr(reminders, "speak", lambda *_args, **_kwargs: None)
    reference = local_now()
    payload = {
        "text": "drink water",
        "remind_at": "in 30 seconds",
        "_invocation_id": "gemini-call-1",
    }

    assert reminders.create_reminder(payload) is True
    assert reminders.create_reminder(payload) is True
    stored = reminders._load_reminders()
    assert len(stored) == 1
    assert normalize_stored_datetime(stored[0]["remind_at"]) > reference


def test_due_processing_waits_for_future_time_and_delivers_once(tmp_path, monkeypatch):
    import skills.memory.reminders as reminders
    from core.reminder_time import local_now

    monkeypatch.setattr(reminders, "REMINDERS_FILE", tmp_path / "reminders.json")
    monkeypatch.setattr(reminders, "speak", lambda *_args, **_kwargs: None)
    reference = local_now(datetime(2027, 2, 3, 10, 0))
    future = (reference + timedelta(minutes=1)).isoformat()
    assert reminders.create_reminder({"text": "check oven", "remind_at": future}) is True

    assert reminders._process_due_reminders(reference) == []
    deliveries = reminders._process_due_reminders(reference + timedelta(minutes=1, seconds=1))
    assert deliveries == [(1, "check oven")]
    assert reminders._process_due_reminders(reference + timedelta(minutes=2)) == []


def test_background_delivery_uses_hud_and_toast_without_tts(tmp_path, monkeypatch):
    import skills.memory.reminders as reminders

    monkeypatch.setattr(reminders, "REMINDERS_FILE", tmp_path / "reminders.json")
    monkeypatch.setattr(reminders, "speak", lambda *_args, **_kwargs: None)
    hud = []
    toast = []
    monkeypatch.setattr(reminders.HUDIntegration, "notify", lambda *args, **kwargs: hud.append((args, kwargs)))
    monkeypatch.setattr(reminders, "notify_windows_toast", lambda *args: toast.append(args) or True)
    reminders._deliver_reminder_notifications([(4, "stand up")])
    assert len(hud) == 1
    assert toast == [("J.A.R.V.I.S Reminder", "stand up")]


def test_real_scheduler_worker_one_pass_isolated_and_exactly_once(tmp_path, monkeypatch):
    import skills.memory.reminders as reminders
    from core.reminder_time import local_now

    monkeypatch.setattr(reminders, "REMINDERS_FILE", tmp_path / "reminders.json")
    monkeypatch.setattr(reminders, "speak", lambda *_args, **_kwargs: None)
    notifications = []
    monkeypatch.setattr(reminders.HUDIntegration, "notify", lambda *args, **kwargs: notifications.append((args, kwargs)))
    monkeypatch.setattr(reminders, "notify_windows_toast", lambda *args: notifications.append((args, {})) or True)

    reference = local_now(datetime(2027, 3, 4, 10, 0))
    assert reminders.create_reminder({
        "text": "isolated scheduler check",
        "remind_at": (reference + timedelta(minutes=1)).isoformat(),
    }) is True
    monkeypatch.setattr(reminders, "speak", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("TTS used")))

    class OnePassStop:
        def __init__(self):
            self.waited = False

        def is_set(self):
            return self.waited

        def wait(self, _seconds):
            self.waited = True

    monkeypatch.setattr(reminders, "_scheduler_stop", OnePassStop())
    original_local_now = reminders.local_now
    monkeypatch.setattr(reminders, "local_now", lambda now=None: reference + timedelta(minutes=2) if now is None else original_local_now(now))
    reminders._reminder_worker()

    stored = reminders._load_reminders()
    assert stored[0]["completed"] is True
    assert len(notifications) == 2  # HUD and toast, each exactly once.

    # A restart-equivalent pass sees the persisted completed flag and emits nothing.
    assert reminders._process_due_reminders(reference + timedelta(minutes=3)) == []
