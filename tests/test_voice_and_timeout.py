"""Testes de timeout rígido (hard_timeout) e presença mutada na call (voice_presence)."""
import asyncio
import time
from types import SimpleNamespace

import hard_timeout
import voice_presence


def test_hard_timeout_interrupts_hung_thread():
    def hang():
        time.sleep(2.0)
        return "late"

    async def run():
        started = time.monotonic()
        try:
            await hard_timeout.run_with_hard_timeout(hang, timeout=0.08)
            raise AssertionError("deveria ter dado TimeoutError")
        except asyncio.TimeoutError:
            elapsed = time.monotonic() - started
            assert elapsed < 0.5

    asyncio.run(run())


def test_voice_presence_joins_muted_and_deafened(monkeypatch):
    monkeypatch.setenv("VOICE_CHANNEL_ID", "1550869391233781894")
    assert voice_presence.configured_voice_channel_id() == 1550869391233781894

    calls = []

    class FakeWS:
        async def voice_state(self, guild_id, channel_id, self_mute=False, self_deaf=False):
            calls.append((guild_id, channel_id, self_mute, self_deaf))

    channel = SimpleNamespace(id=1550869391233781894, name="Call Geral", guild=SimpleNamespace(id=999))
    client = SimpleNamespace(get_channel=lambda cid: channel, ws=FakeWS())

    ok = asyncio.run(voice_presence._join_voice_muted(client, "Rem", 1550869391233781894))
    assert ok is True
    assert calls == [(999, 1550869391233781894, True, True)]
