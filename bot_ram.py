"""Evento de mensagens da conta Ram. Mantém filtros/estado independentes de Rem."""
import asyncio
import time
import discord
from routing import get_active_character, is_calling_rem_by_name
from hard_timeout import run_with_hard_timeout
import romance_proposal


async def _send_character_reply(message, content):
    allowed = discord.AllowedMentions(
        users=False, roles=False, everyone=False, replied_user=True
    )
    try:
        await message.reply(
            content, mention_author=True, allowed_mentions=allowed
        )
    except discord.HTTPException as error:
        # A mensagem original pode ter sido apagada enquanto a IA gerava.
        # Nesse caso, envia no canal sem message_reference em vez de falhar.
        if getattr(error, "code", None) != 50035:
            raise
        print("[DISCORD] Ram: mensagem original indisponível; enviando sem referência.")
        await message.channel.send(
            content,
            allowed_mentions=discord.AllowedMentions.none(),
        )


def _nome_de_tratamento(user_id, fallback: str) -> str:
    """O nome que a Ram usa para chamar a pessoa.

    Se ela equipou um título (`/titulos`), o título substitui o nome. Qualquer
    falha devolve o nome de sempre: perfil inacessível não pode calar o bot.
    """
    try:
        import titulos
        return titulos.display_name(user_id, fallback) or fallback
    except Exception as error:
        print(f"[TÍTULOS] Ram: falha ao ler o título: {type(error).__name__}")
        return fallback


async def handle_ram_message(message, ctx):
    if message.author.bot:
        print("[MENSAGEM IGNORADA] Ram: mensagem enviada por bot/webhook.")
        return
    if not isinstance(message.channel, discord.TextChannel):
        print("[MENSAGEM IGNORADA] Ram: tipo de canal não suportado.")
        return
    if message.channel.name != ctx["CHANNEL_NAME"]:
        print(f"[MENSAGEM IGNORADA] Ram: canal {message.channel.name!r} diferente do configurado.")
        return
    if not message.content.strip():
        print(
            "[MENSAGEM IGNORADA] Ram: conteúdo vazio. "
            "Se a mensagem continha texto, verifique Message Content Intent "
            "no Developer Portal da aplicação correspondente."
        )
        return

    print(
        f"[MENSAGEM RECEBIDA] Bot: Ram | Usuário: "
        f"{message.author.display_name} | Canal: {message.channel.name}"
    )

    user_id = str(message.author.id)
    mentioned = bool(ctx["ram_bot"].user and ctx["ram_bot"].user in message.mentions)
    replied = await ctx["is_reply_to_ram"](message)
    is_ram_command = message.content.strip().lower().startswith("!ram_")
    called_by_name = ctx["is_calling_ram_by_name"](message.content)
    mentioned_rem_only = bool(
        ctx.get("bot") and ctx["bot"].user and ctx["bot"].user in message.mentions
        and not mentioned
    )
    called_rem = is_calling_rem_by_name(message.content)
    ref_resolved = getattr(getattr(message, "reference", None), "resolved", None)
    replied_rem = bool(
        ref_resolved and ctx.get("bot") and ctx["bot"].user
        and getattr(getattr(ref_resolved, "author", None), "id", None) == ctx["bot"].user.id
    )
    active_mode = get_active_character(str(message.channel.id), user_id)
    active_for_user = (
        active_mode in {"ram", "ambas"}
        and not mentioned_rem_only
        and not called_rem
        and not replied_rem
    )
    if not mentioned and not replied and not is_ram_command and not called_by_name and not active_for_user:
        print("[MENSAGEM IGNORADA] Ram: não houve menção, resposta, comando ou chamada pelo nome.")
        return
    if not mentioned and not replied and not is_ram_command and not called_by_name:
        mentions_other = any(
            getattr(m, "id", None) not in {
                getattr(ctx["ram_bot"].user, "id", None),
                getattr(ctx["bot"].user, "id", None) if ctx.get("bot") else None,
            }
            for m in (message.mentions or [])
        )
        if mentions_other:
            print(f"[ROTEAMENTO] Ram ignorou mensagem que menciona outro membro: {message.content[:100]!r}.")
            return
        is_reply_other = ctx.get("is_reply_to_another_user")
        if is_reply_other and await is_reply_other(message):
            return
    if called_by_name:
        print(f"[ROTEAMENTO] Ram reconheceu chamada pelo nome de {message.author.display_name}: {message.content[:100]!r}.")
    elif mentioned:
        print(f"[ROTEAMENTO] Ram recebeu menção direta de {message.author.display_name}.")
    elif replied:
        print(f"[ROTEAMENTO] Ram recebeu resposta direta de {message.author.display_name}.")
    elif active_for_user:
        print(f"[ROTEAMENTO] Ram respondeu pelo modo ativo de {message.author.display_name}.")
        if active_mode == "ambas":
            await asyncio.sleep(1.2)

    now_loop = asyncio.get_running_loop()
    ctx["ram_last_activity_at"] = now_loop.time()
    ctx["last_activity_at"] = ctx["ram_last_activity_at"]
    if len(ctx["ram_user_locks"]) > 2000:
        for old_id, old_lock in list(ctx["ram_user_locks"].items()):
            if old_id != user_id and not old_lock.locked():
                ctx["ram_user_locks"].pop(old_id, None)
                ctx["ram_message_counts"].pop(old_id, None)
            if len(ctx["ram_user_locks"]) <= 1500:
                break
    if ctx.get("burst_buffer") is not None:
        merged = await ctx["burst_buffer"].coalesce("ram", str(message.channel.id), user_id, message.content)
        if merged is None:
            return
        message.content = merged

    channel_id = str(message.channel.id)
    channel_lock = ctx["ram_channel_locks"].setdefault(channel_id, asyncio.Lock())
    lock = ctx["ram_user_locks"].setdefault(user_id, asyncio.Lock())
    response_sent = False
    stage = "roteamento"
    request_started = time.monotonic()

    async with channel_lock, lock:
        # Os comandos de barra (slash) substituíram os antigos comandos "!".
        if await ctx["handle_verify_social_command"](message, ctx["memory_ram"]):
            return
        if message.content.strip().lower().startswith((
            "!limpar_memoria", "!cancelar_limpeza", "!confirmar_limpeza",
            "!rem_sem_mencoes", "!rem_aceitar_mencoes", "!admin_relacoes",
            "!verificar_relato",
        )):
            return

        try:
            print("[ROTEAMENTO] Mensagem destinada à Ram.")
            stage = "Supabase/memória: salvar mensagem e relacionamento"
            await asyncio.to_thread(ctx["memory_ram"].save_message, user_id, "user", message.content,
                                    channel_id, message.author.display_name)
            previous_relationship = await asyncio.to_thread(ctx["memory_ram"].get_relationship, user_id)
            await asyncio.to_thread(ctx["memory_ram"].register_interaction, user_id, message.author.display_name)
            await asyncio.to_thread(ctx["update_ram_relationship_from_message"], user_id, message.content)
            await asyncio.to_thread(ctx["promises"].resolve_promises_from_reply, "ram", user_id, message.content)
            await asyncio.to_thread(ctx["promises"].register_promise_from_message, "ram", user_id,
                                    message.author.display_name, message.content)
            await asyncio.to_thread(ctx["capture_mentioned_social_claims"], "ram", user_id,
                                    message.author.display_name, message.content,
                                    message.mentions, ctx["memory_ram"])
            await asyncio.to_thread(ctx["memory_ram"].register_channel_member,
                                    channel_id, user_id, message.author.display_name)
            await asyncio.to_thread(ctx["record_conversation_signals"], "ram", ctx["memory_ram"],
                                    user_id, message.author.display_name, message.content,
                                    channel_id, previous_relationship)
            ctx["record_daily_observation"]("ram", message)

            note_for_rem = await asyncio.to_thread(
                ctx["register_message_for_rem"], message.author.display_name,
                message.content, str(message.id), user_id,
            )
            social_targets = [
                {"id": str(member.id), "name": str(member.display_name)}
                for member in message.mentions if not getattr(member, "bot", False)
            ]
            print("[MEMÓRIA] Ram: histórico e dados do usuário registrados; preparando contexto.")
            print(f"[TEMPO] Ram: preparação de memória={time.monotonic() - request_started:.2f}s.")
            stage = "provedores de IA: geração da resposta"
            generation_started = time.monotonic()
            async with message.channel.typing():
                print("[IA] Ram: enviando contexto aos provedores.")
                answer, use_sticker, ram_note_included, promise_ids = await run_with_hard_timeout(
                    ctx["generate_ram_response"], user_id,
                    _nome_de_tratamento(user_id, message.author.display_name),
                    social_targets, channel_id, previous_relationship,
                    timeout=45.0,
                )
            print(f"[TEMPO] Ram: geração/contexto={time.monotonic() - generation_started:.2f}s.")
            if note_for_rem:
                answer = (f"Hmph. Ram transmitirá seu recado para Rem: “{note_for_rem}”. "
                          "Não é necessário fazer tanto alarde por isso.")
                use_sticker = False
                ram_note_included = False
                promise_ids = []

            print("[DISCORD] Ram: enviando resposta ao canal.")
            stage = "Discord: envio da resposta"
            await _send_character_reply(message, answer[:1900])
            response_sent = True
            print("[SUCESSO] Ram respondeu ao usuário.")
            print(f"[TEMPO] Ram: tempo até resposta enviada={time.monotonic() - request_started:.2f}s.")
            stage = "pós-resposta: sticker e persistência do histórico"
            await ctx["send_character_sticker"](message, "ram", use_sticker)
            await asyncio.to_thread(ctx["memory_ram"].save_message, user_id, "assistant", answer,
                                    channel_id)
            await romance_proposal.offer(message, "ram", ctx["memory_ram"])
            capture_world = ctx.get("capture_world_continuity")
            if capture_world:
                await asyncio.to_thread(
                    capture_world, "ram", user_id,
                    message.author.display_name, message.content, answer,
                    ctx.get("world_visibility_for_message", lambda _message: "private")(message),
                    str(channel_id), str(message.id),
                )
            if ram_note_included:
                await asyncio.to_thread(ctx["mark_message_received_by_ram"], ram_note_included)
            if promise_ids:
                await asyncio.to_thread(ctx["promises"].mark_promises_reminded, promise_ids)

            await asyncio.to_thread(ctx["record_shared_server_event"], message.author.display_name,
                                    message.content, answer, str(message.id), "ram", user_id)
            await ctx["maybe_create_private_sister_conversation"]()
            await ctx["maybe_sister_interjection"]("ram", message.channel, message, answer)

            ctx["ram_message_counts"][user_id] = ctx["ram_message_counts"].get(user_id, 0) + 1
            if ctx["ram_message_counts"][user_id] >= ctx["MEMORY_UPDATE_INTERVAL"]:
                try:
                    updated = await asyncio.to_thread(ctx["update_ram_long_term_memory"], user_id)
                    ctx["ram_message_counts"][user_id] = 0 if updated else max(0, ctx["MEMORY_UPDATE_INTERVAL"] - 1)
                except Exception as error:
                    print("Erro ao atualizar memória da Ram:", type(error).__name__, str(error)[:250])
                    ctx["ram_message_counts"][user_id] = max(0, ctx["MEMORY_UPDATE_INTERVAL"] - 1)
        except Exception as error:
            print(
                f"[ERRO] Ram: etapa={stage} | "
                f"{type(error).__name__}: {str(error)[:450]}"
            )
            if not response_sent:
                try:
                    await message.channel.send(
                        "Ram teve um contratempo. Tente novamente daqui a pouco.",
                        allowed_mentions=discord.AllowedMentions.none(),
                    )
                except Exception as reply_error:
                    print("Erro ao enviar mensagem de erro da Ram:", str(reply_error)[:180])
