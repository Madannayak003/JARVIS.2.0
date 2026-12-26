from datetime import datetime, timedelta, timezone


def test_relative_whatsapp_schedule_uses_future_local_offset(tmp_path, monkeypatch):
    import services.whatsapp_parser as parser
    import skills.communication.whatsapp as whatsapp

    monkeypatch.setattr(whatsapp, "SCHEDULED_WHATSAPP_FILE", tmp_path / "scheduled.json")
    monkeypatch.setattr(whatsapp, "speak", lambda *_args: None)
    monkeypatch.setattr(whatsapp, "resolve_contact", lambda value: value)

    parsed = parser.parse_scheduled_whatsapp(
        "send whatsapp to me in 30 seconds saying scheduled test"
    )
    before = parser.local_now()
    assert parsed is not None
    deadline = parser.parse_whatsapp_datetime(parsed["send_at"])
    assert timedelta(seconds=29) <= deadline - before <= timedelta(seconds=31)
    assert deadline.tzinfo is not None

    assert whatsapp.schedule_whatsapp_message(parsed) is True
    stored = whatsapp._load_scheduled_whatsapp()[0]
    assert whatsapp.parse_whatsapp_datetime(stored["send_at"]) > parser.local_now()


def test_utc_and_legacy_naive_values_are_normalized_consistently():
    from services.whatsapp_parser import local_now, parse_whatsapp_datetime

    local_value = local_now().replace(microsecond=0)
    utc_value = local_value.astimezone(timezone.utc).isoformat()
    naive_value = local_value.replace(tzinfo=None).isoformat()

    assert parse_whatsapp_datetime(utc_value).replace(microsecond=0) == local_value
    assert parse_whatsapp_datetime(naive_value).replace(microsecond=0) == local_value


def test_whatsapp_scheduler_delivers_once_after_deadline_and_survives_restart(tmp_path, monkeypatch):
    import services.whatsapp_parser as parser
    import skills.communication.whatsapp as whatsapp

    monkeypatch.setattr(whatsapp, "SCHEDULED_WHATSAPP_FILE", tmp_path / "scheduled.json")
    monkeypatch.setattr(whatsapp, "speak", lambda *_args: None)
    monkeypatch.setattr(whatsapp, "resolve_contact", lambda value: value)
    sent = []
    monkeypatch.setattr(whatsapp, "send_message", lambda contact, message: sent.append((contact, message)) or True)

    target = parser.local_now() + timedelta(seconds=30)
    assert whatsapp.schedule_whatsapp_message({
        "contact": "me",
        "message": "scheduled test",
        "send_at": target.isoformat(),
    }) is True
    whatsapp._whatsapp_scheduler_worker(once=True, now_provider=lambda: target - timedelta(seconds=1))
    assert sent == []

    whatsapp._whatsapp_scheduler_worker(once=True, now_provider=lambda: target + timedelta(seconds=1))
    assert sent == [("me", "scheduled test")]
    assert whatsapp._load_scheduled_whatsapp()[0]["completed"] is True

    whatsapp._whatsapp_scheduler_worker(once=True, now_provider=lambda: target + timedelta(minutes=1))
    assert sent == [("me", "scheduled test")]
