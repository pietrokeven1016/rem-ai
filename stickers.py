"""Envio de figurinhas Discord com cooldowns independentes e bloqueio concorrente."""
from __future__ import annotations

import asyncio
import discord

REM_STICKER_ID = 1578094972199108618
RAM_STICKER_ID = 1578094452109611141
# A Echidna tomando chá: olhos arregalados sobre a xícara, expressão vazia.
ECHIDNA_STICKER_ID = 1582885159105994903
STICKER_COOLDOWN_SECONDS = 3 * 60
STICKER_FAILURE_RETRY_SECONDS = 90


class StickerManager:
    def __init__(self, rem_client, ram_client, echidna_client=None):
        self.clients = {"rem": rem_client, "ram": ram_client}
        self.last_sent_at = {"rem": 0.0, "ram": 0.0}
        self.last_failure_at = {"rem": 0.0, "ram": 0.0}
        self.cache = {}
        self.locks = {"rem": asyncio.Lock(), "ram": asyncio.Lock()}
        # A Echidna é opcional: sem ela, as duas irmãs continuam funcionando.
        if echidna_client is not None:
            self.clients["echidna"] = echidna_client
            self.last_sent_at["echidna"] = 0.0
            self.last_failure_at["echidna"] = 0.0
            self.locks["echidna"] = asyncio.Lock()

    async def send(self, message, character, requested):
        key = str(character or "").casefold()
        if key not in self.clients:
            print(f"[STICKER] Personagem desconhecida: {key!r}.")
            return False
        if not requested:
            print(f"[STICKER] {key.title()}: IA não solicitou figurinha nesta resposta.")
            return False
        if message.guild is None:
            print(f"[STICKER] {key.title()}: envio ignorado fora de um servidor.")
            return False

        async with self.locks[key]:
            client = self.clients[key]
            sticker_id = {
                "rem": REM_STICKER_ID,
                "ram": RAM_STICKER_ID,
                "echidna": ECHIDNA_STICKER_ID,
            }.get(key, REM_STICKER_ID)
            now = asyncio.get_running_loop().time()
            if now - self.last_sent_at[key] < STICKER_COOLDOWN_SECONDS:
                remaining = int(STICKER_COOLDOWN_SECONDS - (now - self.last_sent_at[key]))
                print(f"[STICKER] {key.title()}: cooldown ativo ({remaining}s restantes).")
                return False
            if now - self.last_failure_at[key] < STICKER_FAILURE_RETRY_SECONDS:
                print(f"[STICKER] {key.title()}: nova tentativa adiada após falha anterior.")
                return False
            try:
                cache_key = (message.guild.id, sticker_id)
                sticker = self.cache.get(cache_key) or client.get_sticker(sticker_id)
                if sticker is None:
                    sticker = await message.guild.fetch_sticker(sticker_id)
                if sticker is None:
                    raise RuntimeError("Figurinha não encontrada no servidor.")
                sticker_guild_id = getattr(sticker, "guild_id", None)
                if sticker_guild_id is not None and sticker_guild_id != message.guild.id:
                    raise ValueError("A figurinha pertence a outro servidor.")
                bot_member = message.guild.get_member(client.user.id) if client.user else None
                if bot_member is None:
                    bot_member = getattr(message.guild, "me", None)
                if bot_member is not None:
                    permissions = message.channel.permissions_for(bot_member)
                    is_thread = isinstance(message.channel, discord.Thread)
                    can_send = permissions.send_messages_in_threads if is_thread else permissions.send_messages
                    if not can_send:
                        raise PermissionError("Sem permissão para enviar mensagens neste canal.")
                self.cache[cache_key] = sticker
                await message.channel.send(
                    stickers=[sticker],
                    allowed_mentions=discord.AllowedMentions.none(),
                )
                self.last_sent_at[key] = asyncio.get_running_loop().time()
                self.last_failure_at[key] = 0.0
                print(f"[STICKER] SUCESSO: {key.title()} enviou a figurinha {sticker_id} no canal {message.channel.id}.")
                return True
            except Exception as error:
                self.last_failure_at[key] = asyncio.get_running_loop().time()
                print(f"[STICKER] Falha no envio de {key.title()} (ID {sticker_id}): {type(error).__name__}: {str(error)[:250]}")
                return False
