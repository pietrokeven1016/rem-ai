"""Mantém as personagens conectadas e mutadas em um canal de voz.

Usa `ws.voice_state(...)` diretamente no Gateway do Discord: não exige PyNaCl,
ffmpeg nem davey, apenas mantém presença mutada/ensurdecida na call.
"""
from __future__ import annotations

import asyncio
import os

DEFAULT_VOICE_CHANNEL_ID = 1550869391233781894


def configured_voice_channel_id() -> int | None:
    raw = os.getenv("VOICE_CHANNEL_ID", str(DEFAULT_VOICE_CHANNEL_ID)).strip()
    if not raw or raw in {"0", "off", "none", "false"}:
        return None
    try:
        value = int(raw)
        return value if value > 0 else None
    except ValueError:
        return DEFAULT_VOICE_CHANNEL_ID


async def _join_voice_muted(client, character: str, channel_id: int) -> bool:
    channel = client.get_channel(channel_id)
    if channel is None:
        try:
            channel = await client.fetch_channel(channel_id)
        except Exception as error:
            print(f"[CALL] {character}: canal de voz {channel_id} indisponível ({type(error).__name__}).")
            return False
    guild = getattr(channel, "guild", None)
    if guild is None:
        print(f"[CALL] {character}: canal {channel_id} não pertence a um servidor.")
        return False
    # O Discord ignora o pedido sem avisar quando falta permissão.
    me = getattr(guild, "me", None)
    if me is not None and hasattr(channel, "permissions_for"):
        perms = channel.permissions_for(me)
        if not (perms.view_channel and perms.connect):
            print(f"[CALL] {character}: sem permissão 'Ver canal'/'Conectar' em "
                  f"{getattr(channel, 'name', channel_id)}.")
            return False
    ws = getattr(client, "ws", None)
    if ws is None:
        return False
    try:
        await ws.voice_state(guild.id, channel.id, self_mute=True, self_deaf=True)
        print(f"[CALL] {character}: conectada e mutada em {getattr(channel, 'name', channel_id)}.")
        return True
    except Exception as error:
        print(f"[CALL] {character}: falha ao entrar na call ({type(error).__name__}: {str(error)[:160]}).")
        return False


async def keep_in_voice_loop(client, character: str, interval_seconds: int = 120) -> None:
    """Entra mutada/ensurdecida na call configurada e garante reconexão periódica."""
    await client.wait_until_ready()
    await asyncio.sleep(3)
    while not client.is_closed():
        channel_id = configured_voice_channel_id()
        if channel_id:
            await _join_voice_muted(client, character.title(), channel_id)
        await asyncio.sleep(max(30, int(interval_seconds)))
