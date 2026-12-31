"""Evento de mensagens da conta Rem. A lógica é injetada pelo módulo principal."""
import asyncio
import time
import discord
from routing import get_active_character, is_calling_rem_by_name
from hard_timeout import run_with_hard_timeout
import romance_proposal
from passive_observation import observe_member_conversation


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
        print("[DISCORD] Rem: mensagem original indisponível; enviando sem referência.")
        await message.channel.send(
            content,
            allowed_mentions=discord.AllowedMentions.none(),
        )


def _nome_de_tratamento(user_id, fallback: str) -> str:
    """O nome que a Rem usa para chamar a pessoa.

    Se ela equipou um título (`/titulos`), o título substitui o nome. Qualquer
    falha devolve o nome de sempre: perfil inacessível não pode calar o bot.
    """
    try:
        import titulos
        return titulos.display_name(user_id, fallback) or fallback
    except Exception as error:
        print(f"[TÍTULOS] Rem: falha ao ler o título: {type(error).__name__}")
        return fallback


async def handle_rem_message(message, ctx):
    if message.author.bot:
        print("[MENSAGEM IGNORADA] Rem: mensagem enviada por bot/webhook.")
        return
    if not isinstance(message.channel, discord.TextChannel):
        print("[MENSAGEM IGNORADA] Rem: tipo de canal não suportado.")
        return
    if message.channel.name != ctx["CHANNEL_NAME"]:
        print(f"[MENSAGEM IGNORADA] Rem: canal {message.channel.name!r} diferente do configurado.")
        return
    if not message.content.strip():
        print(
            "[MENSAGEM IGNORADA] Rem: conteúdo vazio. "
            "Se a mensagem continha texto, verifique Message Content Intent "
            "no Developer Portal da aplicação correspondente."
        )
        return

    print(
        f"[MENSAGEM RECEBIDA] Bot: Rem | Usuário: "
        f"{message.author.display_name} | Canal: {message.channel.name}"
    )

    user_id = str(message.author.id)
    ctx["last_activity_at"] = asyncio.get_running_loop().time()
    ctx["ram_last_activity_at"] = ctx["last_activity_at"]

    if len(ctx["user_locks"]) > 2000:
        for old_id, old_lock in list(ctx["user_locks"].items()):
            if old_id != user_id and not old_lock.locked():
                ctx["user_locks"].pop(old_id, None)
                ctx["message_counts"].pop(old_id, None)
            if len(ctx["user_locks"]) <= 1500:
                break
    if ctx.get("burst_buffer") is not None:
        merged = await ctx["burst_buffer"].coalesce("rem", str(message.channel.id), user_id, message.content)
        if merged is None:
            return
        message.content = merged

    # Fila por canal: duas pessoas no mesmo canal não podem gerar respostas
    # simultâneas, ou as duas se atropelam no histórico e nas memórias.
    channel_id = str(message.channel.id)
    channel_lock = ctx["channel_locks"].setdefault(channel_id, asyncio.Lock())
    lock = ctx["user_locks"].setdefault(user_id, asyncio.Lock())
    response_sent = False
    stage = "roteamento"
    request_started = time.monotonic()

    async with channel_lock, lock:
        # Os comandos de barra (slash) substituíram os antigos comandos "!".
        # O que começa com "!" não é mais comando: vira conversa normal.
        if await ctx["handle_verify_social_command"](message, ctx["memory"]):
            return

        # Só Rem ignora chamados exclusivamente dirigidos a Ram. Saudações
        # como "boa noite, Ram" e respostas diretas à Ram entram neste filtro.
        if message.content.strip().lower().startswith("!ram_"):
            return
        called_ram = ctx["is_calling_ram_by_name"](message.content)
        mentioned_ram_only = bool(
            ctx["ram_bot"].user and ctx["ram_bot"].user in message.mentions
            and (not ctx["bot"].user or ctx["bot"].user not in message.mentions)
        )
        reply_to_ram = await ctx["is_reply_to_ram"](message)
        if called_ram or mentioned_ram_only or reply_to_ram:
            print(f"[ROTEAMENTO] Rem ignorou mensagem dirigida a Ram: {message.content[:100]!r}.")
            return
        if await ctx["is_reply_to_another_user"](message):
            # Registra a conversa pública para os participantes, mas não responde.
            try:
                saved = await observe_member_conversation(
                    message, ctx["memory"], interaction_kind="reply"
                )
                if saved:
                    print(f"[OBSERVAÇÃO] Rem: conversa entre membros registrada para {saved} participante(s).")
            except Exception as observation_error:
                print(
                    "[OBSERVAÇÃO] Rem: falha ao registrar resposta entre membros: "
                    f"{type(observation_error).__name__}: {str(observation_error)[:180]}"
                )
            return
        mentioned_rem = bool(ctx["bot"].user and ctx["bot"].user in message.mentions)
        called_rem = is_calling_rem_by_name(message.content)
        ref_resolved = getattr(getattr(message, "reference", None), "resolved", None)
        replied_rem = bool(
            ref_resolved and ctx["bot"].user
            and getattr(getattr(ref_resolved, "author", None), "id", None) == ctx["bot"].user.id
        )
        # Se marcou outro membro (ex.: @MGL) sem marcar nem chamar a Rem, ignora.
        mentions_other = any(
            getattr(m, "id", None) not in {
                getattr(ctx["bot"].user, "id", None),
                getattr(ctx["ram_bot"].user, "id", None),
            }
            for m in (message.mentions or [])
        )
        if mentions_other and not (mentioned_rem or called_rem or replied_rem):
            print(f"[ROTEAMENTO] Rem ignorou mensagem que menciona outro membro: {message.content[:100]!r}.")
            try:
                saved = await observe_member_conversation(
                    message, ctx["memory"], interaction_kind="mention"
                )
                if saved:
                    print(f"[OBSERVAÇÃO] Rem: conversa por menção registrada para {saved} participante(s).")
            except Exception as observation_error:
                print(
                    "[OBSERVAÇÃO] Rem: falha ao registrar menção entre membros: "
                    f"{type(observation_error).__name__}: {str(observation_error)[:180]}"
                )
            return
        active_mode = get_active_character(channel_id, user_id)
        if active_mode in {"ram", "nenhuma"} and not (mentioned_rem or called_rem or replied_rem):
            print(f"[ROTEAMENTO] Rem ignorou mensagem (modo ativo: {active_mode} para {user_id}).")
            return

        try:
            print("[ROTEAMENTO] Mensagem destinada à Rem.")
            stage = "Supabase/memória: salvar mensagem e relacionamento"
            await asyncio.to_thread(ctx["memory"].save_message, user_id, "user", message.content,
                                    channel_id, message.author.display_name)
            previous_relationship = await asyncio.to_thread(ctx["memory"].get_relationship, user_id)
            await asyncio.to_thread(ctx["memory"].register_interaction, user_id, message.author.display_name)
            await asyncio.to_thread(ctx["update_relationship_from_message"], user_id, message.content,
                                    bool(ctx["bot"].user and ctx["bot"].user in message.mentions))

            # Promessas, lembranças sociais e observações diárias são separadas da memória pessoal.
            await asyncio.to_thread(ctx["promises"].resolve_promises_from_reply, "rem", user_id, message.content)
            await asyncio.to_thread(ctx["promises"].register_promise_from_message, "rem", user_id,
                                    message.author.display_name, message.content)
            await asyncio.to_thread(ctx["capture_mentioned_social_claims"], "rem", user_id,
                                    message.author.display_name, message.content,
                                    message.mentions, ctx["memory"])
            await asyncio.to_thread(ctx["memory"].register_channel_member,
                                    channel_id, user_id, message.author.display_name)
            await asyncio.to_thread(ctx["record_conversation_signals"], "rem", ctx["memory"],
                                    user_id, message.author.display_name, message.content,
                                    channel_id, previous_relationship)
            ctx["record_daily_observation"]("rem", message)

            sister_note = await asyncio.to_thread(
                ctx["register_message_for_ram"], message.author.display_name,
                message.content, str(message.id), user_id,
            )
            social_targets = [
                {"id": str(member.id), "name": str(member.display_name)}
                for member in message.mentions if not getattr(member, "bot", False)
            ]
            print("[MEMÓRIA] Rem: histórico e dados do usuário registrados; preparando contexto.")
            print(f"[TEMPO] Rem: preparação de memória={time.monotonic() - request_started:.2f}s.")
            stage = "provedores de IA: geração da resposta"
            generation_started = time.monotonic()
            async with message.channel.typing():
                print("[IA] Rem: enviando contexto aos provedores.")
                answer, use_sticker, promise_ids, note_from_ram = await run_with_hard_timeout(
                    ctx["generate_response"], user_id,
                    _nome_de_tratamento(user_id, message.author.display_name),
                    social_targets,
                    channel_id, previous_relationship,
                    timeout=45.0,
                )
            print(f"[TEMPO] Rem: geração/contexto={time.monotonic() - generation_started:.2f}s.")

            if sister_note:
                answer = (f"Claro. Deixei seu recado registrado para Ram: “{sister_note}”. "
                          "Ela poderá lê-lo no próximo contato dela.")
                use_sticker = False
                note_from_ram = ""
                promise_ids = []

            print("[DISCORD] Rem: enviando resposta ao canal.")
            stage = "Discord: envio da resposta"
            await _send_character_reply(message, answer[:1900])
            response_sent = True
            try:
                import conversation_polish
                conversation_polish.record_sister_channel_reply(channel_id, "rem", answer)
            except Exception:
                pass
            print("[SUCESSO] Rem respondeu ao usuário.")
            print(f"[TEMPO] Rem: tempo até resposta enviada={time.monotonic() - request_started:.2f}s.")
            stage = "pós-resposta: sticker e persistência do histórico"
            await ctx["send_character_sticker"](message, "rem", use_sticker)
            await asyncio.to_thread(ctx["memory"].save_message, user_id, "assistant", answer,
                                    channel_id)
            await romance_proposal.offer(message, "rem", ctx["memory"])
            capture_world = ctx.get("capture_world_continuity")
            if capture_world:
                await asyncio.to_thread(
                    capture_world, "rem", user_id,
                    message.author.display_name, message.content, answer,
                    ctx.get("world_visibility_for_message", lambda _message: "private")(message),
                    str(channel_id), str(message.id),
                )
            if note_from_ram:
                await asyncio.to_thread(ctx["mark_message_received_by_rem"], note_from_ram)
            if promise_ids:
                await asyncio.to_thread(ctx["promises"].mark_promises_reminded, promise_ids)

            await asyncio.to_thread(ctx["record_shared_server_event"], message.author.display_name,
                                    message.content, answer, str(message.id), "rem", user_id)
            await ctx["maybe_create_private_sister_conversation"]()
            await ctx["maybe_sister_interjection"]("rem", message.channel, message, answer)

            ctx["message_counts"][user_id] = ctx["message_counts"].get(user_id, 0) + 1
            if ctx["message_counts"][user_id] >= ctx["MEMORY_UPDATE_INTERVAL"]:
                try:
                    updated = await asyncio.to_thread(ctx["update_long_term_memory"], user_id)
                    ctx["message_counts"][user_id] = 0 if updated else max(0, ctx["MEMORY_UPDATE_INTERVAL"] - 1)
                except Exception as error:
                    print("Erro ao atualizar memória da Rem:", type(error).__name__, str(error)[:250])
                    ctx["message_counts"][user_id] = max(0, ctx["MEMORY_UPDATE_INTERVAL"] - 1)
        except Exception as error:
            print(
                f"[ERRO] Rem: etapa={stage} | "
                f"{type(error).__name__}: {str(error)[:450]}"
            )
            if not response_sent:
                try:
                    await message.channel.send(
                        "Perdão... Rem teve um pequeno problema. Poderia tentar novamente?",
                        allowed_mentions=discord.AllowedMentions.none(),
                    )
                except Exception as reply_error:
                    print("Erro ao enviar mensagem de erro da Rem:", str(reply_error)[:180])
