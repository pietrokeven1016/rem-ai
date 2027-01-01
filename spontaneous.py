"""Agendamento de iniciativas, diálogos entre irmãs e acompanhamento de promessas.

O módulo recebe o dicionário de dependências do main.py para evitar importação circular.
"""
from __future__ import annotations

import asyncio
import random
from datetime import timedelta

import discord


def _find_character_channel(client, channel_name: str, guild_id=None):
    if not client.is_ready():
        return None
    return next(
        (
            channel for channel in client.get_all_channels()
            if isinstance(channel, discord.TextChannel)
            and channel.name == channel_name
            and (guild_id is None or channel.guild.id == guild_id)
        ),
        None,
    )


async def spontaneous_conversation_loop(ctx):
    """Conversa pública das irmãs: até 20 falas, com encerramento natural."""
    await ctx["bot"].wait_until_ready()
    await ctx["ram_bot"].wait_until_ready()
    loop = asyncio.get_running_loop()

    while not ctx["bot"].is_closed() and not ctx["ram_bot"].is_closed():
        await asyncio.sleep(30)
        last_activity = ctx.get("last_activity_at")
        if last_activity is None:
            continue
        now = loop.time()
        idle_for = now - last_activity
        if idle_for < ctx["SISTER_IDLE_SECONDS"]:
            continue
        if now - ctx["last_sister_idle_chat_at"] < ctx["SISTER_IDLE_COOLDOWN"]:
            continue

        print(
            f"[IRMÃS] Tentativa de conversa espontânea: "
            f"{int(idle_for // 60)} minuto(s) sem mensagem humana."
        )
        channel = _find_character_channel(ctx["bot"], ctx["CHANNEL_NAME"])
        ram_channel = _find_character_channel(
            ctx["ram_bot"], ctx["CHANNEL_NAME"], channel.guild.id if channel else None
        )
        ctx["last_sister_idle_chat_at"] = now
        if channel is None or ram_channel is None:
            print("[IRMÃS] Tentativa cancelada: não encontrei o canal das duas irmãs.")
            continue

        activity_snapshot = ctx.get("last_activity_at")
        try:
            messages = []
            async for msg in channel.history(limit=20):
                if msg.author.bot or not msg.content.strip():
                    continue
                messages.append({
                    "author": msg.author.display_name,
                    "content": msg.content[:300],
                })
            messages.reverse()
            if not messages:
                print("[IRMÃS] Tentativa cancelada: não há mensagens humanas recentes para contextualizar.")
                continue

            shared_raw = await asyncio.to_thread(ctx["_shared_memory_text"], "server_recent_events")
            shared_events = ctx["_user_only_shared_events"](shared_raw)
            opening = await asyncio.to_thread(
                ctx["generate_idle_sister_turn"], "Rem", messages, shared_events, [], True
            )
            current_activity = ctx.get("last_activity_at")
            if current_activity != activity_snapshot or current_activity is None or loop.time() - current_activity < ctx["SISTER_IDLE_SECONDS"]:
                print("[IRMÃS] Tentativa cancelada: alguém voltou a falar durante a preparação.")
                continue
            if not opening:
                print("[IRMÃS] Sem assunto natural no momento; nova tentativa após cooldown.")
                continue

            dialogue = [("Rem", opening)]
            await channel.send(opening, allowed_mentions=discord.AllowedMentions.none())
            for turn_number in range(2, 21):
                await asyncio.sleep(3)
                current_activity = ctx.get("last_activity_at")
                if current_activity != activity_snapshot or current_activity is None or loop.time() - current_activity < ctx["SISTER_IDLE_SECONDS"]:
                    print("[IRMÃS] Conversa interrompida: alguém voltou a falar no canal.")
                    break
                speaker = "Ram" if turn_number % 2 == 0 else "Rem"
                target_channel = ram_channel if speaker == "Ram" else channel
                next_line = await asyncio.to_thread(
                    ctx["generate_idle_sister_turn"],
                    speaker, messages, shared_events, dialogue, turn_number != 2,
                )
                if ctx.get("last_activity_at") != activity_snapshot:
                    print("[IRMÃS] Conversa interrompida durante a geração: houve nova mensagem.")
                    break
                if not next_line:
                    print(f"[IRMÃS] {speaker} encerrou a conversa após {len(dialogue)} fala(s).")
                    break
                await target_channel.send(next_line, allowed_mentions=discord.AllowedMentions.none())
                dialogue.append((speaker, next_line))
                if getattr(next_line, "ends", False):
                    break

            transcript = "\n".join(f"{name}: {content[:300]}" for name, content in dialogue)
            await asyncio.to_thread(
                ctx["memory_ram"].save_shared_sisters_memory,
                "sisters_public_conversation", transcript, None, "sisters",
            )
            last = loop.time()
            ctx["last_sister_idle_chat_at"] = last
            ctx["last_activity_at"] = last
            ctx["ram_last_activity_at"] = last
            print(f"[IRMÃS] Conversa encerrada com {len(dialogue)} fala(s).")
        except Exception as error:
            print("Erro na conversa espontânea entre as irmãs:", type(error).__name__, str(error)[:400])


async def spontaneous_ping_loop(ctx):
    """Agendador único de menções espontâneas; cada irmã envia pela própria conta."""
    loop = asyncio.get_running_loop()
    while not (ctx["bot"].is_closed() and ctx["ram_bot"].is_closed()):
        await asyncio.sleep(600)
        rem_channel = _find_character_channel(ctx["bot"], ctx["CHANNEL_NAME"])
        ram_channel = _find_character_channel(
            ctx["ram_bot"], ctx["CHANNEL_NAME"], rem_channel.guild.id if rem_channel else None
        )
        if rem_channel is None and ram_channel is None:
            continue
        context_channel = rem_channel or ram_channel
        last_activity = ctx.get("last_activity_at")
        if last_activity is None or loop.time() - last_activity < ctx["IDLE_SECONDS"]:
            continue

        now = loop.time()
        rem_ready = rem_channel is not None and now - ctx["last_rem_ping_attempt_at"] >= ctx["SPONTANEOUS_COOLDOWN"]
        ram_ready = ram_channel is not None and now - ctx["last_ram_ping_attempt_at"] >= ctx["RAM_SPONTANEOUS_COOLDOWN"]
        if not rem_ready and not ram_ready:
            continue
        preferred = "rem" if rem_ready and (not ram_ready or random.random() < 0.5) else "ram"
        order = [preferred, "ram" if preferred == "rem" else "rem"]

        recent_messages = []
        try:
            async for item in context_channel.history(limit=12):
                if item.author.bot or not item.content.strip():
                    continue
                recent_messages.append({"author": item.author.display_name, "content": item.content[:300]})
            recent_messages.reverse()
        except (discord.Forbidden, discord.HTTPException) as error:
            print("[PING] Não foi possível ler o contexto do canal:", type(error).__name__)
            continue
        if not recent_messages:
            continue

        for character in order:
            if character == "rem" and rem_ready and rem_channel is not None:
                candidate = await ctx["choose_ping_candidate"](rem_channel.guild)
                if not candidate:
                    ctx["last_rem_ping_attempt_at"] = now
                    continue
                member, relationship = candidate
                text = await asyncio.to_thread(ctx["generate_spontaneous_response"], recent_messages, relationship)
                if "split_end_marker" in ctx:
                    text, _ = ctx["split_end_marker"](text)
                text = ctx["strip_character_label"](text, member.display_name)
                if not text or text.strip().upper().replace(" ", "_") in {"SEM_NOVIDADE", "SEM_NOVIDADES"} or ctx["is_near_duplicate"](text, [x["content"] for x in recent_messages[-5:]]):
                    ctx["last_rem_ping_attempt_at"] = now
                    continue
                try:
                    await rem_channel.send(
                        f"{member.mention} {text[:1500]}",
                        allowed_mentions=discord.AllowedMentions(users=[member], roles=False, everyone=False),
                    )
                    await asyncio.to_thread(ctx["memory"].mark_rem_ping_sent, member.id)
                    ctx["last_rem_ping_attempt_at"] = loop.time()
                    print(f"[PING] Rem iniciou uma conversa com {member.display_name}.")
                    break
                except (discord.Forbidden, discord.HTTPException) as error:
                    print("[PING] Falha ao enviar menção da Rem:", type(error).__name__)
                    ctx["last_rem_ping_attempt_at"] = now

            elif character == "ram" and ram_ready and ram_channel is not None:
                member = await ctx["choose_ram_ping_candidate"](ram_channel.guild)
                if not member:
                    ctx["last_ram_ping_attempt_at"] = now
                    continue
                relationship = await asyncio.to_thread(ctx["memory_ram"].get_relationship, member.id)
                text = await asyncio.to_thread(ctx["generate_ram_spontaneous_response"], recent_messages, relationship)
                if "split_end_marker" in ctx:
                    text, _ = ctx["split_end_marker"](text)
                text = ctx["strip_character_label"](text, member.display_name)
                if not text or text.strip().upper().replace(" ", "_") in {"SEM_NOVIDADE", "SEM_NOVIDADES"} or ctx["is_near_duplicate"](text, [x["content"] for x in recent_messages[-5:]]):
                    ctx["last_ram_ping_attempt_at"] = now
                    continue
                try:
                    await ram_channel.send(
                        f"{member.mention} {text[:1300]}",
                        allowed_mentions=discord.AllowedMentions(users=[member], roles=False, everyone=False),
                    )
                    await asyncio.to_thread(ctx["memory_ram"].mark_ram_ping_sent, member.id)
                    ctx["last_ram_ping_attempt_at"] = loop.time()
                    print(f"[PING] Ram iniciou uma conversa com {member.display_name}.")
                    break
                except (discord.Forbidden, discord.HTTPException) as error:
                    print("[PING] Falha ao enviar menção da Ram:", type(error).__name__)
                    ctx["last_ram_ping_attempt_at"] = now

        # Follow-ups de promessas são tratados em loop próprio, para não disputar
        # o cooldown geral de iniciativas espontâneas.


async def promise_followup_loop(ctx, interval_seconds: int = 900):
    """Entrega lembretes vencidos sem IA e agrupa promessas do mesmo membro."""
    await asyncio.sleep(10)
    while not (ctx["bot"].is_closed() and ctx["ram_bot"].is_closed()):
        try:
            for character in ("rem", "ram", "shaula"):
                client = ctx[{"rem": "bot", "ram": "ram_bot", "shaula": "shaula_bot"}[character]]
                if not client.is_ready():
                    continue
                channel = _find_character_channel(
                    client, ctx["SHAULA_CHANNEL_NAME" if character == "shaula" else "CHANNEL_NAME"])
                if channel is None:
                    continue
                rows = await asyncio.to_thread(ctx["promises"].get_due_candidates, character, 40)
                grouped = {}
                for row in rows:
                    user_id = str(row.get("user_id") or "")
                    if user_id:
                        grouped.setdefault(user_id, []).append(row)
                for user_id, user_rows in list(grouped.items())[:5]:
                    try:
                        member = channel.guild.get_member(int(user_id)) or await channel.guild.fetch_member(int(user_id))
                    except (ValueError, discord.NotFound, discord.Forbidden, discord.HTTPException):
                        continue
                    if member.bot:
                        continue
                    memory_module = ctx[{"rem": "memory", "ram": "memory_ram", "shaula": "memory_shaula"}[character]]
                    relationship = await asyncio.to_thread(memory_module.get_relationship, user_id)
                    optout_key = f"{character}_ping_opt_out"
                    if relationship.get(optout_key) is True or int(relationship.get("irritation_score") or 0) >= 45:
                        continue
                    if len(user_rows) == 1:
                        text = await asyncio.to_thread(ctx["promises"].format_followup, character, user_rows[0].get("promise_text"))
                    elif character == "shaula":
                        text = "Ei! Você falou que ia me contar umas coisas. Desembucha!"
                    elif character == "rem":
                        text = "Você tinha comentado que me contaria como algumas coisas tinham corrido. Quando puder, Rem gostaria de saber como foram."
                    else:
                        text = "Você disse que me contaria algumas coisas. Então? Como foram? Ram não pretende cobrar... muito."
                    try:
                        await channel.send(
                            f"{member.mention} {text}",
                            allowed_mentions=discord.AllowedMentions(users=[member], roles=False, everyone=False),
                        )
                        promise_ids = [row.get("id") for row in user_rows if row.get("id") is not None]
                        await asyncio.to_thread(ctx["promises"].mark_promises_reminded, promise_ids)
                        print(f"[PROMESSA] Follow-up enviado por {character.title()} para {member.display_name} ({len(promise_ids)} promessa(s)).")
                    except (discord.Forbidden, discord.HTTPException) as error:
                        print(f"[PROMESSA] Falha ao enviar follow-up de {character.title()}:", type(error).__name__)
        except Exception as error:
            print("[PROMESSA] Erro no agendador:", type(error).__name__, str(error)[:240])
        await asyncio.sleep(max(60, int(interval_seconds)))


async def romance_loop(ctx, interval_seconds: int = 6 * 3600):
    """Balanço diário dos namoros: felicidade, avisos e términos.

    Avisa o dono por DM quando um término se aproxima (24 h para impedir) e
    quando ele acontece. Namoros protegidos nunca terminam aqui. Sem IA.
    """
    import romance
    from commands import ADMIN_USER_IDS

    await asyncio.sleep(60)
    while not (ctx["bot"].is_closed() and ctx["ram_bot"].is_closed()):
        try:
            if romance.enabled():
                for character in ("rem", "ram", "echidna", "shaula"):
                    if character == "rem":
                        client = ctx.get("bot")
                        memory_module = ctx.get("memory")
                    elif character == "ram":
                        client = ctx.get("ram_bot")
                        memory_module = ctx.get("memory_ram")
                    elif character == "shaula":
                        client = ctx.get("shaula_bot")
                        memory_module = ctx.get("memory_shaula")
                    else:
                        client = ctx.get("echidna_bot")
                        memory_module = ctx.get("memory_echidna")
                    if client is None or memory_module is None or not client.is_ready():
                        continue
                    results = await asyncio.to_thread(
                        romance.daily_tick, character, memory_module.get_relationship
                    )
                    for item in results:
                        await _romance_notify(ctx, client, character, item, ADMIN_USER_IDS)
                    ai_fn = _spontaneous_romance_ai()
                    initiatives = await asyncio.to_thread(
                        romance.spontaneous_initiatives, character, ai_generator=ai_fn
                    )
                    for initiative in initiatives:
                        await _send_romance_initiative(ctx, client, character, initiative, memory_module)
        except Exception as error:
            print("[ROMANCE] Erro no agendador:", type(error).__name__, str(error)[:240])
        await asyncio.sleep(max(600, int(interval_seconds)))


def _spontaneous_romance_ai():
    import os
    keys = ("GEMINI_API_KEY", "GROQ_API_KEY", "CLOUDFLARE_API_TOKEN", "OPENROUTER_API_KEY")
    if not any(os.getenv(k, "").strip() for k in keys):
        return None
    try:
        import providers
        return providers.call_ai
    except Exception:
        return None


def _romance_channel_for(ctx, client, character):
    name = ctx.get("ECHIDNA_CHANNEL_NAME", "castelo-dos-sonhos") if str(character).casefold() == "echidna" else ctx["CHANNEL_NAME"]
    if str(character).casefold() == "shaula":
        name = ctx["SHAULA_CHANNEL_NAME"]
    return _find_character_channel(client, name)


async def _send_romance_initiative(ctx, client, character, initiative, memory_module):
    row = initiative.get("row") or {}
    channel = _romance_channel_for(ctx, client, character)
    if channel is None:
        return
    kind = initiative.get("kind")
    text = str(initiative.get("text") or "").strip()
    if not text:
        return
    if kind == "competition":
        try:
            users = []
            for uid in initiative.get("user_ids") or []:
                try:
                    m = channel.guild.get_member(int(uid)) or await channel.guild.fetch_member(int(uid))
                    if m and not m.bot:
                        users.append(m)
                except (ValueError, discord.NotFound, discord.Forbidden, discord.HTTPException):
                    continue
            await channel.send(
                text[:1900],
                allowed_mentions=discord.AllowedMentions(users=users, roles=False, everyone=False),
            )
        except (discord.Forbidden, discord.HTTPException) as error:
            print(f"[ROMANCE] Falha ao enviar competição de {character}:", type(error).__name__)
        return
    try:
        member = channel.guild.get_member(int(row["user_id"])) or await channel.guild.fetch_member(int(row["user_id"]))
    except (ValueError, discord.NotFound, discord.Forbidden, discord.HTTPException):
        return
    if member.bot:
        return
    if kind == "gift" and hasattr(memory_module, "save_gift"):
        try:
            await asyncio.to_thread(
                memory_module.save_gift, character, str(member.id),
                str(initiative.get("item") or "um presente"), "Presente espontâneo",
            )
        except Exception:
            pass
    try:
        if kind == "surprise":
            import romance_media
            embed, file = romance_media.build_romance_embed(
                character, "surpresa", text, footer=f"Surpresa para {member.display_name}"
            )
            kwargs = {
                "content": member.mention,
                "embed": embed,
                "allowed_mentions": discord.AllowedMentions(users=[member], roles=False, everyone=False),
            }
            if file is not None:
                kwargs["file"] = file
            await channel.send(**kwargs)
        else:
            await channel.send(
                f"{member.mention} {text[:1500]}",
                allowed_mentions=discord.AllowedMentions(users=[member], roles=False, everyone=False),
            )
    except (discord.Forbidden, discord.HTTPException) as error:
        print(f"[ROMANCE] Falha ao enviar iniciativa de {character}:", type(error).__name__)


async def _romance_notify(ctx, client, character, item, admin_ids):
    action, row = item["action"], item["row"]
    name = row.get("user_name") or "o membro"
    who = romance_name(character)

    admin_text = {
        "notice": (f"💔 {who} está infeliz há dias com {name} e vai terminar o namoro em "
                   "cerca de 24 horas. Para impedir, use /admin_romance com a ação "
                   "Proteger."),
        "end": f"💔 {who} terminou o namoro com {name}.",
    }.get(action)
    if admin_text:
        for admin_id in admin_ids:
            try:
                user = client.get_user(int(admin_id)) or await client.fetch_user(int(admin_id))
                await user.send(admin_text)
            except (ValueError, discord.NotFound, discord.Forbidden, discord.HTTPException):
                continue

    if action not in {"warn2", "end", "anniversary"}:
        return
    import romance
    channel = _romance_channel_for(ctx, client, character)
    if channel is None:
        return
    try:
        member = channel.guild.get_member(int(row["user_id"])) or await channel.guild.fetch_member(int(row["user_id"]))
    except (ValueError, discord.NotFound, discord.Forbidden, discord.HTTPException):
        return
    if member.bot:
        return
    if action == "warn2":
        text = romance.talk_line(character, member.display_name)
    elif action == "anniversary":
        text = romance.anniversary_line(character, member.display_name, item.get("months", 1))
    else:
        text = romance.breakup_line(character, member.display_name)
    try:
        await channel.send(
            f"{member.mention} {text}",
            allowed_mentions=discord.AllowedMentions(users=[member], roles=False, everyone=False),
        )
    except (discord.Forbidden, discord.HTTPException) as error:
        print(f"[ROMANCE] Falha ao enviar aviso de {character}:", type(error).__name__)


def romance_name(character) -> str:
    return {"rem": "Rem", "ram": "Ram", "echidna": "Echidna", "shaula": "Shaula"}.get(str(character).casefold(), "Rem")
