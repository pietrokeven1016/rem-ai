"""Evento de mensagens da conta Echidna.

Estado totalmente independente de Rem e Ram: a Echidna tem canal próprio, canal
de texto exclusivo (`ECHIDNA_CHANNEL_NAME`) e não puxa conversa sozinha — quem
quer falar com ela vai até o Castelo dos Sonhos.
"""
import asyncio
import functools
import time
import discord

import echidna_lore
from hard_timeout import run_with_hard_timeout
import romance_proposal
import routing


async def _send_character_reply(message, content="", **kwargs):
    allowed = discord.AllowedMentions(
        users=False, roles=False, everyone=False, replied_user=True
    )
    send_kwargs = dict(kwargs)
    if content:
        send_kwargs["content"] = content
    try:
        await message.reply(
            mention_author=True, allowed_mentions=allowed, **send_kwargs
        )
    except discord.HTTPException as error:
        # A mensagem original pode ter sido apagada enquanto a IA gerava.
        if getattr(error, "code", None) != 50035:
            raise
        print("[DISCORD] Echidna: mensagem original indisponível; enviando sem referência.")
        await message.channel.send(
            allowed_mentions=discord.AllowedMentions.none(), **send_kwargs
        )


def _mentions_other_member(message, ctx) -> bool:
    """True quando o autor está falando com outra pessoa (menciona alguém que não é o bot)."""
    bot_user = ctx["echidna_bot"].user
    for member in (message.mentions or []):
        if bot_user is not None and getattr(member, "id", None) == getattr(bot_user, "id", None):
            continue
        return True
    return False


def _is_talking_about_someone(message, ctx) -> bool:
    """True quando o autor fala SOBRE outra pessoa, não com ela.

    "o João disse que você é assustadora" menciona o João, mas a conversa é
    com a Echidna. A diferença está em onde está o verbo: se o nome vem no
    meio e a frase se dirige a ela, ela responde.
    """
    conteudo = str(message.content or "").casefold()
    if not conteudo:
        return False
    # Segunda pessoa dirigida a ela: "você", "tu", "te", "sua", "seu".
    dirigido = any(p in conteudo for p in ("você", "voce", "tu ", " te ", "sua ", "seu "))
    return dirigido


def _is_reply_to_other_user(message, ctx) -> bool:
    """True quando a mensagem responde (reply) a outro usuário que não é a Echidna."""
    reference = getattr(message, "reference", None)
    if reference is None:
        return False
    bot_user = ctx["echidna_bot"].user
    resolved = getattr(reference, "resolved", None)
    if resolved is None:
        return False
    author = getattr(resolved, "author", None)
    if author is None or bot_user is None:
        return False
    return getattr(author, "id", None) != getattr(bot_user, "id", None)


def _is_addressed(message, ctx):
    """O canal é dela: responde a qualquer mensagem, menos as dirigidas a outra pessoa."""
    mentioned = bool(ctx["echidna_bot"].user and ctx["echidna_bot"].user in message.mentions)
    if mentioned:
        return True, "menção direta"
    if _is_reply_to_other_user(message, ctx):
        return False, "resposta a outro membro"
    if _mentions_other_member(message, ctx) and not _is_talking_about_someone(message, ctx):
        return False, "menciona outro membro"
    return True, "mensagem no canal dela"


def _check_quiz_answer(ctx, user_id, conteudo):
    """Corrige a resposta do /questionar e já entrega a próxima pergunta.

    A sessão continua sozinha: enquanto houver `asked_question`, cada mensagem
    da pessoa é uma resposta. Sai quando ela digita "parar" ou clica no botão.
    Devolve o texto para o canal, ou None se não havia nada a corrigir.
    """
    import echidna_quiz

    memory = ctx["memory_echidna"]
    estado = memory.get_quiz(user_id)
    aberta = estado.get("asked_question")
    if not aberta:
        return None

    dificuldade = str(estado.get("difficulty") or "facil")

    # Pediu para parar.
    if echidna_quiz.is_stop_word(conteudo):
        memory.save_quiz(user_id, asked_question="")
        print("[QUIZ] Echidna: sessão encerrada a pedido.")
        return (
            "Encerramos. "
            + echidna_quiz.score_line(
                dificuldade, int(estado.get("correct") or 0),
                int(estado.get("wrong") or 0), int(estado.get("streak") or 0),
            )
            + "\n\n_Quando quiser voltar, `/questionar`._"
        )

    pergunta = next(
        (q for q in echidna_quiz.questions_for(dificuldade) if q[0] == aberta),
        None,
    )
    if pergunta is None:
        memory.save_quiz(user_id, asked_question="")
        return None

    escolha = echidna_quiz.parse_answer(conteudo, pergunta)
    if escolha is None:
        # Não é resposta de quiz: é conversa. Não pune e não encerra — mas
        # lembra que a pergunta continua esperando.
        return (
            "Anotei o que você disse. Mas a pergunta continua de pé:\n\n"
            + echidna_quiz.format_question(dificuldade, pergunta)
            + "\n\n_Responda com o número, ou digite `parar`._"
        )

    acertou = escolha == echidna_quiz.correct_index(pergunta)
    resultado = echidna_quiz.apply_result(
        dificuldade, int(estado.get("streak") or 0),
        int(estado.get("best_streak") or 0), acertou,
    )
    vistas = list(estado.get("seen") or [])
    if pergunta[0] not in vistas:
        vistas.append(pergunta[0])

    acertos = int(estado.get("correct") or 0) + (1 if acertou else 0)
    erros = int(estado.get("wrong") or 0) + (0 if acertou else 1)
    nova_dificuldade = resultado["difficulty"]

    # Próxima pergunta do nível novo.
    proxima = echidna_quiz.pick_question(nova_dificuldade, vistas)
    if proxima is None:
        # Esgotou: tenta subir de nível, senão encerra.
        subiu = echidna_quiz.next_difficulty(nova_dificuldade, 99)
        if subiu != nova_dificuldade:
            nova_dificuldade = subiu
            vistas = []
            proxima = echidna_quiz.pick_question(nova_dificuldade, vistas)

    memory.save_quiz(
        user_id,
        difficulty=nova_dificuldade,
        streak=resultado["streak"],
        best_streak=resultado["best_streak"],
        correct=acertos,
        wrong=erros,
        asked_question=proxima[0] if proxima else "",
        seen=vistas,
    )
    print(f"[QUIZ] Echidna: {'acertou' if acertou else 'errou'} "
          f"({dificuldade}) -> {nova_dificuldade}.")

    partes = [echidna_quiz.reaction(acertou, pergunta)]
    if nova_dificuldade != dificuldade:
        partes.append("_Subi o nível. Vamos ver se você continua assim._")
    partes.append(echidna_quiz.score_line(
        nova_dificuldade, acertos, erros, resultado["streak"]
    ))
    if proxima is None:
        partes.append(
            "\nVocê respondeu tudo o que eu tinha. Não sobrou pergunta "
            "neste nível — e eu não vou inventar."
        )
    else:
        partes.append("")
        partes.append(echidna_quiz.format_question(
            nova_dificuldade, proxima, acertos + erros + 1
        ))
        partes.append("\n_Responda com o número, ou digite `parar`._")
    return "\n".join(partes)


def _check_trial_answer(user_id, conteudo):
    """Avalia uma resposta digitada para a etapa ativa das Provações.

    Só age quando o jogador é autorizado, tem provação em andamento e está
    em uma etapa de resposta por texto (F2 usa botões A–E).
    """
    import provas_acesso
    import provas_conteudo
    import provas_engine
    import provas_memoria

    if not provas_acesso.is_allowed(user_id):
        return None
    if not provas_memoria.has_progress(user_id):
        return None
    etapa = provas_engine.current_stage(user_id)
    if not etapa or provas_conteudo.has_sequence(etapa):
        return None
    if not str(conteudo or "").strip():
        return None
    return provas_engine.submit_answer(user_id, conteudo)


async def _after_reply(ctx, user_id, message, answer, *, capture_world=True):
    """O que fica registrado depois de cada resposta.

    Tudo em try/except separado: uma falha aqui não pode derrubar a conversa,
    porque a resposta já foi enviada.
    """
    conteudo = str(message.content or "")

    # Memória de continuidade global, separada das lembranças pessoais.
    try:
        capture_function = ctx.get("capture_world_continuity")
        if capture_world and capture_function:
            await asyncio.to_thread(
                capture_function,
                "echidna", user_id, getattr(message.author, "display_name", ""),
                conteudo, answer,
                ctx.get("world_visibility_for_message", lambda _message: "private")(message),
                str(getattr(message.channel, "id", "") or "") or None,
                str(getattr(message, "id", "") or "") or None,
            )
    except Exception as error:
        print("[CONTINUIDADE] Echidna: falha no pós-resposta:", type(error).__name__)

    # O que ela concluiu sobre a pessoa.
    try:
        for texto, categoria, assunto in echidna_lore.observations_from_message(conteudo):
            ctx["memory_echidna"].save_observation(
                user_id, texto, subject=assunto, category=categoria
            )
    except Exception as error:
        print("[OBSERVAÇÃO] Echidna: falha ao registrar:", type(error).__name__)

    # O chá: ela ofereceu? a pessoa aceitou ou recusou?
    # Só conta quando a mensagem inteira é a resposta — "claro que a Emilia é
    # melhor" não aceita chá, e "passo o dia aqui" não recusa.
    try:
        escolha = echidna_lore.tea_choice_from_message(conteudo)
        if escolha is not None:
            ctx["memory_echidna"].register_tea_choice(user_id, escolha)
    except Exception as error:
        print("[CHÁ] Echidna: falha ao registrar escolha:", type(error).__name__)

    # Omissão: se a resposta saiu curta sobre um tema sensível, guarda o que
    # ficou de fora para ela poder admitir depois.
    try:
        tema = echidna_lore.pick_omission(conteudo)
        if tema and ctx["memory_echidna"].get_pending_omission(user_id) is None:
            escondido = echidna_lore.OMISSION_TOPICS[tema][1]
            ctx["memory_echidna"].save_omission(user_id, tema, escondido)
    except Exception as error:
        print("[OMISSÃO] Echidna: falha ao registrar:", type(error).__name__)

    # Experimento: a criação e o registro da resposta ficam no main, que é
    # quem tem o prompt. Aqui o contador antigo zerava antes de chegar em
    # %7 == 6 e o experimento nunca nascia.


def _describe_image(message) -> str:
    """Anota o que veio anexado, para ela comentar.

    Não é OCR nem visão de verdade: é o que o Discord informa sobre o anexo
    (nome, tipo, tamanho) mais o texto alternativo, quando existe. Já é
    suficiente para ela reagir a um print ou a um fanart sem inventar o que
    não viu.
    """
    anexos = list(getattr(message, "attachments", None) or [])
    if not anexos:
        return ""
    linhas = []
    for anexo in anexos[:3]:
        nome = str(getattr(anexo, "filename", "arquivo"))
        tipo = str(getattr(anexo, "content_type", "") or "")
        tamanho = int(getattr(anexo, "size", 0) or 0)
        alt = str(getattr(anexo, "description", "") or "").strip()
        eh_imagem = tipo.startswith("image/") or nome.lower().endswith(
            (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")
        )
        if not eh_imagem:
            linhas.append(f"- arquivo enviado: {nome} ({tipo or 'tipo desconhecido'})")
            continue
        kb = max(1, tamanho // 1024)
        linha = f"- imagem: {nome} ({kb} KB)"
        if alt:
            linha += f" — descrição dada por quem enviou: {alt}"
        linhas.append(linha)
    if not linhas:
        return ""
    return "\n".join(linhas)


def _nome_de_tratamento(user_id, fallback: str) -> str:
    """O nome que a Echidna usa para chamar a pessoa.

    Se ela equipou um título (`/titulos`), o título substitui o nome. Qualquer
    falha devolve o nome de sempre: perfil inacessível não pode calar o bot.
    """
    try:
        import titulos
        return titulos.display_name(user_id, fallback) or fallback
    except Exception as error:
        print(f"[TÍTULOS] Echidna: falha ao ler o título: {type(error).__name__}")
        return fallback


async def _handle_dm_trial_message(message):
    """Processa respostas das Provações enviadas no privado (DM) da Echidna."""
    if not str(message.content or "").strip():
        return
    user_id = str(message.author.id)
    try:
        trial_result = await asyncio.to_thread(
            _check_trial_answer, user_id, message.content
        )
    except Exception as error:
        print("[PROVAÇÃO] Echidna (PV): falha ao avaliar:", type(error).__name__)
        return

    if not trial_result:
        return

    import provas_view

    kind = trial_result.get("kind")
    texto = str(trial_result.get("text") or "")[:1900]
    if kind == "modal":
        await _send_character_reply(
            message,
            texto,
            embed=provas_view.modal_embed(),
            view=provas_view.BotaoInserirResposta(
                trial_result.get("stage") or "F1", user_id
            ),
        )
    elif kind in ("avancou", "final"):
        await provas_view.send_stage_prompt(
            functools.partial(_send_character_reply, message),
            user_id,
            intro_text=texto,
        )
    else:
        await _send_character_reply(message, texto)
    print(f"[PROVAÇÃO] Echidna (PV): etapa avaliada (kind={kind}).")


async def handle_echidna_message(message, ctx):
    if message.author.bot:
        print("[MENSAGEM IGNORADA] Echidna: mensagem enviada por bot/webhook.")
        return
    if isinstance(message.channel, discord.DMChannel):
        await _handle_dm_trial_message(message)
        return
    if not isinstance(message.channel, discord.TextChannel):
        print("[MENSAGEM IGNORADA] Echidna: tipo de canal não suportado.")
        return
    if message.channel.name != ctx["ECHIDNA_CHANNEL_NAME"]:
        # Diz os dois nomes: sem isso não dá para saber o que corrigir.
        print(
            f"[MENSAGEM IGNORADA] Echidna: canal {message.channel.name!r} "
            f"diferente do configurado em ECHIDNA_CHANNEL_NAME "
            f"({ctx['ECHIDNA_CHANNEL_NAME']!r}). "
            f"Renomeie o canal para {ctx['ECHIDNA_CHANNEL_NAME']!r} "
            f"ou mude a variável para {message.channel.name!r}."
        )
        return
    verify = ctx.get("handle_verify_social_command")
    if verify and await verify(message, ctx["memory_echidna"]):
        return
    image_note = _describe_image(message)
    if not message.content.strip() and not image_note:
        print(
            "[MENSAGEM IGNORADA] Echidna: conteúdo vazio. "
            "Se a mensagem continha texto, verifique Message Content Intent "
            "no Developer Portal da aplicação correspondente."
        )
        return

    print(
        f"[MENSAGEM RECEBIDA] Bot: Echidna | Usuário: "
        f"{message.author.display_name} | Canal: {message.channel.name}"
    )

    user_id = str(message.author.id)
    addressed, reason = _is_addressed(message, ctx)
    if addressed and reason != "menção direta":
        reference = getattr(message, "reference", None)
        if reference is not None and getattr(reference, "resolved", None) is None and getattr(reference, "message_id", None):
            try:
                original = await message.channel.fetch_message(reference.message_id)
                bot_user = ctx["echidna_bot"].user
                orig_author = getattr(original, "author", None)
                if orig_author is not None and bot_user is not None and getattr(orig_author, "id", None) != getattr(bot_user, "id", None):
                    addressed, reason = False, "resposta a outro membro"
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
    if not addressed:
        print(
            f"[MENSAGEM IGNORADA] Echidna: {reason}; "
            "ela não se mete em conversa que não é dela."
        )
        return

    # /silencio pausa respostas espontâneas da Echidna para este membro/canal.
    # Uma menção direta continua sendo uma chamada explícita e pode reativar a conversa.
    bot_user = ctx["echidna_bot"].user
    mentioned_directly = bool(bot_user and bot_user in (message.mentions or []))
    channel_id = str(message.channel.id)
    if routing.get_active_character(channel_id, user_id) == "nenhuma" and not mentioned_directly:
        print(
            f"[MENSAGEM IGNORADA] Echidna: modo silêncio ativo para "
            f"usuário={user_id}, canal={channel_id}."
        )
        return

    print(f"[ROTEAMENTO] Echidna reconheceu {reason} de {message.author.display_name}.")

    now_loop = asyncio.get_running_loop()
    ctx["echidna_last_activity_at"] = now_loop.time()
    if len(ctx["echidna_user_locks"]) > 2000:
        for old_id, old_lock in list(ctx["echidna_user_locks"].items()):
            if old_id != user_id and not old_lock.locked():
                ctx["echidna_user_locks"].pop(old_id, None)
                ctx["echidna_message_counts"].pop(old_id, None)
            if len(ctx["echidna_user_locks"]) <= 1500:
                break

    if ctx.get("burst_buffer") is not None and message.content.strip():
        merged = await ctx["burst_buffer"].coalesce("echidna", str(message.channel.id), user_id, message.content)
        if merged is None:
            return
        message.content = merged

    channel_lock = ctx["echidna_channel_locks"].setdefault(channel_id, asyncio.Lock())
    lock = ctx["echidna_user_locks"].setdefault(user_id, asyncio.Lock())
    response_sent = False
    stage = "roteamento"
    request_started = time.monotonic()

    async with channel_lock, lock:
        try:
            # O quiz vem antes da IA: se há pergunta aberta, esta mensagem é a
            # resposta, e ela deve ser corrigida antes de qualquer fala.
            stage = "quiz: corrigir resposta pendente"
            quiz_feedback = None
            try:
                quiz_feedback = await asyncio.to_thread(
                    _check_quiz_answer, ctx, user_id, message.content
                )
            except Exception as error:
                print("[QUIZ] Echidna: falha ao avaliar:", type(error).__name__)

            stage = "Supabase/memória: salvar mensagem e relacionamento"
            await asyncio.to_thread(
                ctx["memory_echidna"].save_message,
                user_id, "user", message.content,
                channel_id, message.author.display_name,
            )
            previous_relationship = await asyncio.to_thread(
                ctx["memory_echidna"].get_relationship, user_id
            )
            await asyncio.to_thread(
                ctx["memory_echidna"].register_interaction,
                user_id, message.author.display_name,
            )
            await asyncio.to_thread(
                ctx["update_echidna_relationship_from_message"], user_id, message.content
            )
            try:
                import romance
                updated_rel = await asyncio.to_thread(
                    ctx["memory_echidna"].get_relationship, user_id
                )
                await asyncio.to_thread(
                    romance.register_interaction,
                    "echidna", user_id, message.author.display_name, updated_rel,
                    user_message=message.content,
                )
            except Exception as rom_err:
                print(f"[ROMANCE] Echidna register_interaction: {type(rom_err).__name__}")
            await asyncio.to_thread(
                ctx["promises"].resolve_promises_from_reply, "echidna", user_id, message.content
            )
            await asyncio.to_thread(
                ctx["promises"].register_promise_from_message, "echidna", user_id,
                message.author.display_name, message.content,
            )
            await asyncio.to_thread(
                ctx["capture_mentioned_social_claims"], "echidna", user_id,
                message.author.display_name, message.content,
                message.mentions, ctx["memory_echidna"],
            )
            await asyncio.to_thread(
                ctx["memory_echidna"].register_channel_member,
                channel_id, user_id, message.author.display_name,
            )
            await asyncio.to_thread(
                ctx["record_conversation_signals"], "echidna", ctx["memory_echidna"],
                user_id, message.author.display_name, message.content,
                channel_id, previous_relationship,
            )
            ctx["record_daily_observation"]("echidna", message)

            social_targets = [
                {"id": str(member.id), "name": str(member.display_name)}
                for member in message.mentions if not getattr(member, "bot", False)
            ]
            print("[MEMÓRIA] Echidna: histórico e dados do usuário registrados; preparando contexto.")
            print(f"[TEMPO] Echidna: preparação de memória={time.monotonic() - request_started:.2f}s.")

            stage = "provedores de IA: geração da resposta"
            generation_started = time.monotonic()
            async with message.channel.typing():
                print("[IA] Echidna: enviando contexto aos provedores.")
                answer, use_sticker, promise_ids = await run_with_hard_timeout(
                    ctx["generate_echidna_response"], user_id,
                    _nome_de_tratamento(user_id, message.author.display_name),
                    social_targets, channel_id, previous_relationship,
                    image_note=image_note,
                    timeout=45.0,
                )
            print(f"[TEMPO] Echidna: geração/contexto={time.monotonic() - generation_started:.2f}s.")

            stage = "Discord: envio da resposta"
            if quiz_feedback:
                # O quiz responde sozinho: correção + próxima pergunta. Não
                # gasta IA e não vira fala da Echidna.
                texto = str(quiz_feedback)
                await _send_character_reply(message, texto[:1900])
                response_sent = True
                print("[QUIZ] Echidna: correção enviada; IA não foi chamada.")
                await asyncio.to_thread(
                    ctx["memory_echidna"].save_message,
                    user_id, "assistant", texto, channel_id,
                )
                await _after_reply(ctx, user_id, message, texto, capture_world=False)
                ctx["echidna_message_counts"][user_id] = (
                    ctx["echidna_message_counts"].get(user_id, 0) + 1
                )
                return

            await _send_character_reply(message, answer[:1900])
            response_sent = True
            print("[SUCESSO] Echidna respondeu ao usuário.")
            print(f"[TEMPO] Echidna: tempo até resposta enviada={time.monotonic() - request_started:.2f}s.")

            stage = "pós-resposta: sticker e persistência do histórico"
            await ctx["send_character_sticker"](message, "echidna", use_sticker)
            await asyncio.to_thread(
                ctx["memory_echidna"].save_message, user_id, "assistant", answer, channel_id
            )
            if promise_ids:
                await asyncio.to_thread(ctx["promises"].mark_promises_reminded, promise_ids)

            await _after_reply(ctx, user_id, message, answer)
            await romance_proposal.offer(message, "echidna", ctx["memory_echidna"])

            ctx["echidna_message_counts"][user_id] = (
                ctx["echidna_message_counts"].get(user_id, 0) + 1
            )
            if ctx["echidna_message_counts"][user_id] >= ctx["MEMORY_UPDATE_INTERVAL"]:
                try:
                    updated = await asyncio.to_thread(
                        ctx["update_echidna_long_term_memory"], user_id
                    )
                    ctx["echidna_message_counts"][user_id] = (
                        0 if updated else max(0, ctx["MEMORY_UPDATE_INTERVAL"] - 1)
                    )
                except Exception as error:
                    print("Erro ao atualizar memória da Echidna:",
                          type(error).__name__, str(error)[:250])
                    ctx["echidna_message_counts"][user_id] = max(
                        0, ctx["MEMORY_UPDATE_INTERVAL"] - 1
                    )
        except Exception as error:
            print(
                f"[ERRO] Echidna: etapa={stage} | "
                f"{type(error).__name__}: {str(error)[:450]}"
            )
            if not response_sent:
                try:
                    await message.channel.send(
                        "Echidna se distraiu com alguma coisa. Tente outra vez.",
                        allowed_mentions=discord.AllowedMentions.none(),
                    )
                except Exception as reply_error:
                    print("Erro ao enviar mensagem de erro da Echidna:",
                          str(reply_error)[:180])


