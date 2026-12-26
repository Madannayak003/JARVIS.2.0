import asyncio
import threading

from voice.agent import (
    Agent,
    _live_error_category,
    _live_reconnect_delay_with_jitter,
)


def test_error_categories_distinguish_abnormal_and_1008_paths():
    assert _live_error_category("websocket 1006 abnormal closure") == "transport_closed"
    assert _live_error_category("1008 BidiGenerateContent session is already connected to an existing client") == "duplicate_session"
    assert _live_error_category("1008 session not found or expired") == "resumption_expired"
    assert _live_error_category("1008 policy violation") == "provider_rejected"


def test_runtime_retry_delay_is_bounded(monkeypatch):
    monkeypatch.setattr("voice.agent.random.uniform", lambda _low, _high: _high)
    assert _live_reconnect_delay_with_jitter(1) <= 30.0
    assert _live_reconnect_delay_with_jitter(99) <= 30.0


def test_audio_queue_drain_discards_stale_frames():
    agent = Agent()
    queue = asyncio.Queue(maxsize=4)
    for index in range(4):
        queue.put_nowait(bytes([index]))
    assert agent._drain_audio_queue(queue) == 4
    assert queue.empty()


def test_reconnect_wait_is_cancellation_aware():
    agent = Agent()
    agent._stop_event.set()
    pending = agent._wait_for_reconnect(5)
    try:
        pending.send(None)
    except StopIteration as result:
        assert result.value is False
    else:
        pending.close()
        raise AssertionError("reconnect wait did not observe cancellation")


def test_start_does_not_spawn_a_second_owner_during_thread_start(monkeypatch):
    agent = Agent()
    started = threading.Event()
    release = threading.Event()
    monkeypatch.setattr("voice.agent._api_key", lambda: "test-key")

    def worker():
        started.set()
        release.wait(2)

    monkeypatch.setattr(agent, "_thread_main", worker)
    agent.start()
    assert started.wait(1)
    owner = agent._thread
    agent.start()
    assert agent._thread is owner
    release.set()
    owner.join(2)


def test_speaker_reopens_after_interruption():
    agent = Agent()
    calls = []

    class Speaker:
        def abort(self):
            calls.append("abort")

        def start(self):
            calls.append("start")

        def write(self, audio):
            calls.append(("write", audio))

    speaker = Speaker()
    agent._speaker_started = True
    assert agent._interrupt_speaker(speaker)
    agent._write_speaker(speaker, b"next")
    assert calls == ["abort", "start", ("write", b"next")]
