"""The agent's own voice heard back through the speakers is not user speech.

While a reply is playing (or was just heard), a user transcript that repeats
the agent's recent words is dropped before it opens an utterance, so the model
is not asked to answer itself. Short barge-ins such as "stop" and any other
words pass through.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from freefall.clock import SessionClock
from freefall.live.agent import NOT_PLAYING, LiveAgent
from freefall.live.base import LiveEvent
from freefall.live.fake import FakeLiveBackend


def agent():
    clock = SessionClock()
    session = SimpleNamespace(clock=clock, emit=AsyncMock(), emit_media=AsyncMock(), stop=AsyncMock())
    a = LiveAgent(session, FakeLiveBackend(), None, None)
    return a, session


def live_transcripts(session, role):
    out = []
    for c in session.emit.await_args_list:
        if c.args and c.args[0] == "live.transcript" and c.kwargs.get("role") == role:
            out.append(c.kwargs)
    return out


def test_an_echo_of_the_agents_reply_is_dropped_before_it_opens_an_utterance():
    a, s = agent()

    async def run():
        await a._on_event(LiveEvent("transcript_out", text="I've opened Notepad for you."))
        await a._on_event(LiveEvent("turn_complete"))
        await a._on_event(LiveEvent("transcript_in", text="I've opened Notepad for you.", final=True))

    asyncio.run(run())
    assert a.metrics.echo_dropped == 1
    assert live_transcripts(s, "user") == []
    assert a.user_inputs == 0
    assert not a._utterance_open
    assert any("echo_dropped" in entry for entry in a.trace)


def test_echo_pieces_arriving_one_by_one_are_all_dropped():
    a, s = agent()

    async def run():
        await a._on_event(LiveEvent("transcript_out", text="The file is saved in Documents"))
        await a._on_event(LiveEvent("turn_complete"))
        for piece in ("The file", " is saved", " in Documents"):
            await a._on_event(LiveEvent("transcript_in", text=piece, final=False))
        await a._on_event(LiveEvent("transcript_in", text=" in Documents", final=True))

    asyncio.run(run())
    assert live_transcripts(s, "user") == []
    assert a.user_inputs == 0
    assert a.metrics.echo_dropped >= 1


def test_a_new_request_while_the_voice_plays_is_not_taken_for_echo():
    a, s = agent()

    async def run():
        await a._on_event(LiveEvent("transcript_out", text="I've opened Notepad for you."))
        await a._on_event(LiveEvent("turn_complete"))
        await a._on_event(LiveEvent("transcript_in", text="Now type hello world", final=True))

    asyncio.run(run())
    assert a.metrics.echo_dropped == 0
    assert a.user_inputs == 1
    assert live_transcripts(s, "user")[-1]["text"] == "Now type hello world"


def test_a_short_barge_in_is_kept_even_when_the_agent_said_it():
    a, s = agent()
    a.STOP_SETTLE_S = 0.02

    async def run():
        await a._on_event(LiveEvent("transcript_out", text="Press stop when you are ready."))
        await a._on_event(LiveEvent("turn_complete"))
        await a._on_event(LiveEvent("transcript_in", text="Stop", final=True))
        await asyncio.sleep(0.08)

    asyncio.run(run())
    assert a.metrics.echo_dropped == 0
    assert a.heard_stop
    assert s.stop.await_count == 1


def test_the_same_words_pass_once_the_voice_has_finished():
    a, s = agent()

    async def run():
        await a._on_event(LiveEvent("transcript_out", text="I've opened Notepad for you."))
        await a._on_event(LiveEvent("turn_complete"))
        a.playing_until = NOT_PLAYING
        a._echo_heard_t = a.s.clock.now() - 60
        await a._on_event(LiveEvent("transcript_in", text="I've opened Notepad for you.", final=True))

    asyncio.run(run())
    assert a.metrics.echo_dropped == 0
    assert a.user_inputs == 1
    assert live_transcripts(s, "user")[-1]["text"] == "I've opened Notepad for you."
