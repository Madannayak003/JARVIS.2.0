"""Regression tests for restoring the existing conversation manager in Live."""

from brain.conversation_manager import ConversationManager
from voice.live_context import (
    merge_transcript_text,
    recent_live_messages,
    record_live_turn,
)


def test_prime_minister_follow_up_context_survives_voice_rollover():
    conversation = ConversationManager()
    record_live_turn(
        conversation,
        "Who is the Prime Minister of India?",
        "The Prime Minister of India is Narendra Modi.",
        "turn-1",
    )

    restored = recent_live_messages(conversation)

    assert restored == [
        {"role": "user", "content": "Who is the Prime Minister of India?"},
        {"role": "model", "content": "The Prime Minister of India is Narendra Modi."},
    ]


def test_repeated_rollover_does_not_duplicate_history():
    conversation = ConversationManager()

    assert record_live_turn(conversation, "Who is he?", "Narendra Modi.", "turn-1")
    assert not record_live_turn(conversation, "Who is he?", "Narendra Modi.", "turn-1")
    assert len(conversation.get_all_messages()) == 2


def test_relevant_tool_result_is_carried_with_assistant_context():
    conversation = ConversationManager()
    record_live_turn(
        conversation,
        "What is the weather?",
        "It is sunny.",
        "turn-tool",
        tool_results=['{"temperature": 25}'],
    )

    restored = recent_live_messages(conversation)

    assert "Relevant tool results" in restored[-1]["content"]
    assert "temperature" in restored[-1]["content"]


def test_new_conversation_does_not_restore_old_live_context():
    conversation = ConversationManager()
    record_live_turn(conversation, "Old question", "Old answer", "turn-1")
    conversation.new_session()

    assert recent_live_messages(conversation) == []


def test_transcript_chunks_and_repeats_merge_without_fabrication():
    merged = merge_transcript_text("Who is the Prime Minister", "Who is the Prime Minister of India?")
    merged = merge_transcript_text(merged, "Who is the Prime Minister of India?")

    assert merged == "Who is the Prime Minister of India?"
    assert merge_transcript_text("", "") == ""
