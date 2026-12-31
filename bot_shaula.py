"""Evento de mensagens da conta Shaula.

Canal próprio: responde a tudo, menos quando a mensagem marca outro membro ou
responde a outra pessoa.
"""
import asyncio

import discord

import romance_proposal
import routing
from hard_timeout import run_with_hard_timeout


async def is_addressed(message, bot_user):
    reference = getattr(message, "reference", None)
    if reference is not None:
        original = getattr(reference, "resolved", None)
        if original is None and getattr(reference, "message_id", None):
            try:
                original = await message.channel.fetch_message(reference.message_id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                return False
        author = getattr(original, "author", None)
        if author is not None and bot_user is not None:
            return author.id == bot_user.id
    ids = [m.id for m in (message.mentions or [])]
    if bot_user is not None and bot_user.id in ids:
        return True
    return not ids


async def handle_shaula_message(message, ctx):
    if message.author.bot or not isinstance(message.channel, discord.TextChannel):
        return
    if message.channel.name != ctx["SHAULA_CHANNEL_NAME"]:
        return
    if not message.content.strip():
        return
    verify = ctx.get("handle_verify_social_command")
    if verify and await verify(message, ctx["memory_shaula"]):
        return
    bot_user = ctx["shaula_bot"].user
    if not await is_addressed(message, bot_user):
        print("[MENSAGEM IGNORADA] Shaula: dirigida a outra pessoa.")
        return

    user_id = str(message.author.id)
    channel_id = str(message.channel.id)
    mentioned = bool(bot_user and bot_user.id in [m.id for m in (message.mentions or [])])
    if routing.get_active_character(channel_id, user_id) == "nenhuma" and not mentioned:
        return

    if ctx.get("burst_buffer") is not None:
        merged = await ctx["burst_buffer"].coalesce("shaula", channel_id, user_id, message.content)
        if merged is None:
            return
        message.content = merged

    store = ctx["memory_shaula"]
    name = message.author.display_name
    try:
        import titulos
        name = titulos.display_name(user_id, name) or name
    except Exception:
        pass
    channel_lock = ctx["shaula_channel_locks"].setdefault(channel_id, asyncio.Lock())
    lock = ctx["shaula_user_locks"].setdefault(user_id, asyncio.Lock())
    sent = False
    stage = "salvar mensagem"
    async with channel_lock, lock:
        try:
            await asyncio.to_thread(store.save_message, user_id, "user", message.content,
                                    channel_id, message.author.display_name)
            previous = await asyncio.to_thread(store.get_relationship, user_id)
            await asyncio.to_thread(store.register_interaction, user_id,
                                    message.author.display_name)
            await asyncio.to_thread(ctx["update_shaula_relationship_from_message"],
                                    user_id, message.content)

            # Os passos abaixo são extras: uma falha não pode calar a conversa.
            stage = "extras de memória"
            try:
                current = await asyncio.to_thread(store.get_relationship, user_id)
                await asyncio.to_thread(
                    ctx["romance"].register_interaction, "shaula", user_id,
                    message.author.display_name, current, user_message=message.content)
                promises = ctx["promises"]
                await asyncio.to_thread(promises.resolve_promises_from_reply,
                                        "shaula", user_id, message.content)
                await asyncio.to_thread(promises.register_promise_from_message, "shaula",
                                        user_id, message.author.display_name, message.content)
                await asyncio.to_thread(
                    ctx["capture_mentioned_social_claims"], "shaula", user_id,
                    message.author.display_name, message.content, message.mentions, store)
                await asyncio.to_thread(store.register_channel_member, channel_id,
                                        user_id, message.author.display_name)
                await asyncio.to_thread(
                    ctx["record_conversation_signals"], "shaula", store, user_id,
                    message.author.display_name, message.content, channel_id, previous)
            except Exception as error:
                print("[MEMÓRIA] Shaula: extra falhou:", type(error).__name__)

            stage = "gerar resposta"
            targets = [{"id": str(m.id), "name": str(m.display_name)}
                       for m in message.mentions if not getattr(m, "bot", False)]
            async with message.channel.typing():
                answer, promise_ids = await run_with_hard_timeout(
                    ctx["generate_shaula_response"], user_id, name, targets,
                    channel_id, previous, timeout=45.0)

            stage = "enviar"
            allowed = discord.AllowedMentions(users=False, roles=False,
                                              everyone=False, replied_user=True)
            await message.reply(answer, mention_author=True, allowed_mentions=allowed)
            sent = True

            stage = "pós-resposta"
            await asyncio.to_thread(store.save_message, user_id, "assistant", answer, channel_id)
            await romance_proposal.offer(message, "shaula", store)
            if promise_ids:
                await asyncio.to_thread(ctx["promises"].mark_promises_reminded, promise_ids)
            await asyncio.to_thread(
                ctx["capture_world_continuity"], "shaula", user_id,
                message.author.display_name, message.content, answer,
                ctx["world_visibility_for_message"](message), channel_id, str(message.id))

            counts = ctx["shaula_message_counts"]
            counts[user_id] = counts.get(user_id, 0) + 1
            if counts[user_id] >= ctx["MEMORY_UPDATE_INTERVAL"]:
                updated = await asyncio.to_thread(ctx["update_shaula_long_term_memory"], user_id)
                counts[user_id] = 0 if updated else ctx["MEMORY_UPDATE_INTERVAL"] - 1
        except Exception as error:
            print(f"[ERRO] Shaula: etapa={stage} | {type(error).__name__}: {str(error)[:400]}")
            if not sent:
                try:
                    await message.channel.send(
                        "Ué... deu ruim aqui na torre. Fala de novo daqui a pouco!",
                        allowed_mentions=discord.AllowedMentions.none())
                except Exception:
                    pass
