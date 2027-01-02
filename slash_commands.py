"""Comandos de barra (slash) das personagens e da administração.

Cada personagem tem seu próprio `CommandTree`, preso à sua conta: quem responde
a `/perfil` no bot da Rem é a Rem, e assim por diante. A administração fica em
uma árvore separada, com os comandos de dono.

Regra de acesso:
- comandos das personagens: qualquer pessoa do servidor;
- comandos de administração: só quem está em ADMIN_USER_IDS.
"""
from __future__ import annotations

import asyncio
import functools
import re
import time

import discord

import ui

import interactions
from commands import ADMIN_USER_IDS, is_admin_user

# Nomes das personagens tratadas por este módulo (sem acento, minúsculo).
CHARACTER_LABELS = {
    "rem": "Rem",
    "ram": "Ram",
    "beatrice": "Beatrice",
    "echidna": "Echidna",
    "shaula": "Shaula",
}

CLEAR_CONFIRMATION_SECONDS = 120


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _label(character: str) -> str:
    return CHARACTER_LABELS.get(str(character).casefold(), str(character).title())


def _memory_for(character: str, ctx: dict):
    key = str(character).casefold()
    if key == "ram":
        return ctx.get("memory_ram")
    if key == "beatrice":
        return ctx.get("memory_beatrice")
    if key == "echidna":
        return ctx.get("memory_echidna")
    if key == "shaula":
        return ctx.get("memory_shaula")
    return ctx.get("memory")


def _pending_clears(ctx: dict, character: str) -> dict:
    key = str(character).casefold()
    if key == "ram":
        return ctx.setdefault("ram_pending_memory_clears", {})
    if key == "beatrice":
        return ctx.setdefault("beatrice_pending_memory_clears", {})
    if key == "echidna":
        return ctx.setdefault("echidna_pending_memory_clears", {})
    if key == "shaula":
        return ctx.setdefault("shaula_pending_memory_clears", {})
    return ctx.setdefault("pending_memory_clears", {})


def _counts(ctx: dict, character: str) -> dict:
    key = str(character).casefold()
    if key == "ram":
        return ctx.setdefault("ram_message_counts", {})
    if key == "beatrice":
        return ctx.setdefault("beatrice_message_counts", {})
    if key == "echidna":
        return ctx.setdefault("echidna_message_counts", {})
    if key == "shaula":
        return ctx.setdefault("shaula_message_counts", {})
    return ctx.setdefault("message_counts", {})


def _display(user) -> str:
    name = getattr(user, "display_name", None) or getattr(user, "name", "membro")
    return discord.utils.escape_markdown(str(name))


# ---------------------------------------------------------------------------
# Corpos dos comandos (testáveis sem Discord)
# ---------------------------------------------------------------------------

def reset_conversation(memory_module, counts: dict, user_id: str, character: str) -> str:
    """Apaga o histórico recente e mantém memórias permanentes e relação."""
    memory_module.clear_conversation_history(user_id)
    counts[user_id] = 0
    return (
        f"Pronto. Apaguei apenas o histórico recente das nossas conversas com a "
        f"**{_label(character)}**. As lembranças permanentes e a nossa relação continuam guardadas."
    )


def start_memory_clear(pending: dict, user_id: str, character: str) -> str:
    pending[user_id] = time.monotonic() + CLEAR_CONFIRMATION_SECONDS
    label = _label(character)
    return (
        f"Você está prestes a apagar tudo o que a **{label}** guardou sobre você: "
        f"histórico, lembranças pessoais e os dados da relação.\n\n"
        f"Confirme em até **2 minutos**. Se não confirmar, nada é apagado."
    )


def cancel_memory_clear(pending: dict, user_id: str, character: str) -> str:
    if pending.pop(user_id, None) is not None:
        return "A limpeza foi cancelada. Suas lembranças continuam guardadas."
    return f"Não há nenhuma limpeza da {_label(character)} aguardando confirmação."


def confirm_memory_clear(pending: dict, user_id: str, character: str,
                         memory_module, promises_module, counts: dict,
                         clear_shared=None) -> str:
    expires = pending.get(user_id)
    label = _label(character)
    if expires is None:
        return f"Não há limpeza aguardando confirmação. Use `/limpar_memoria` primeiro."
    if time.monotonic() > expires:
        pending.pop(user_id, None)
        return "O prazo de confirmação expirou. Se ainda quiser apagar tudo, inicie novamente."

    pending.pop(user_id, None)
    memory_module.clear_user_data(user_id)
    if str(character).casefold() in {"rem", "ram", "echidna", "shaula"}:
        try:
            import romance
            romance.clear_user_romance_data(character, user_id)
        except Exception as error:
            print(f"[MEMÓRIA] Falha ao apagar romance de {character}: {type(error).__name__}")
    try:
        promises_module.clear_user_promises(character, user_id)
    except Exception:
        pass
    if clear_shared is not None:
        try:
            clear_shared(user_id)
        except Exception:
            pass
    counts[user_id] = 0
    return (
        f"Pronto. Apaguei o histórico, as lembranças pessoais, os registros românticos e os dados da relação com a **{label}**. "
        "Registros compartilhados antigos sem identificação de autor podem permanecer "
        "para não apagar informações de outros membros."
    )


def set_mentions(memory_module, user_id: str, character: str, allowed: bool) -> str:
    memory_module.set_ping_opt_out(user_id, not allowed)
    label = _label(character)
    if allowed:
        return f"Certo. A **{label}** poderá marcar você ocasionalmente quando sentir vontade de conversar."
    return (
        f"Entendido. A **{label}** não vai mais marcar você para iniciar conversas. "
        "Você continua podendo falar com ela normalmente."
    )


def _romance_ai_fn():
    """Retorna providers.call_ai se houver alguma chave de IA configurada no ambiente."""
    import os
    keys = ("GEMINI_API_KEY", "GROQ_API_KEY", "CLOUDFLARE_API_TOKEN", "OPENROUTER_API_KEY")
    if not any(os.getenv(k, "").strip() for k in keys):
        return None
    try:
        import providers
        return providers.call_ai
    except Exception:
        return None


def list_promises(promises_module, character: str, user_id: str) -> str:
    rows = promises_module.list_user_promises(character, user_id, 10)
    label = _label(character)
    if not rows:
        return f"A **{label}** não está acompanhando nenhuma promessa sua."
    lines = []
    for row in rows:
        due = str(row.get("due_at") or "sem prazo")[:16].replace("T", " ")
        status = str(row.get("status") or "pendente")
        text = ui.cortar(row.get("promise_text") or "", 170)
        lines.append(f"• {text}\n  └ prazo: `{due}` · estado: `{status}`")
    return f"**Promessas que a {label} acompanha para você:**\n" + "\n".join(lines)


def relationship_report(rem_memory, ram_memory, target_id: str, target_name: str,
                        include_beatrice=None, include_echidna=None,
                        include_shaula=None) -> str:
    def fmt(label, row):
        return (
            f"**{label}**\n"
            f"Confiança `{row.get('trust_score', 50)}` · "
            f"Afinidade `{row.get('affinity_score', 50)}` · "
            f"Irritação `{row.get('irritation_score', 0)}`\n"
            f"Interações `{row.get('interaction_count', 0)}`"
        )

    blocks = [fmt("Rem", rem_memory.get_relationship(target_id)),
              fmt("Ram", ram_memory.get_relationship(target_id))]
    if include_echidna is not None:
        try:
            blocks.append(fmt("Echidna", include_echidna.get_relationship(target_id)))
        except Exception:
            pass
    if include_shaula is not None:
        try:
            blocks.append(fmt("Shaula", include_shaula.get_relationship(target_id)))
        except Exception:
            pass
    if include_beatrice is not None:
        try:
            blocks.append(fmt("Beatrice", include_beatrice.get_relationship(target_id)))
        except Exception:
            pass
    return (f"**Relacionamentos de {discord.utils.escape_markdown(target_name)}** "
            f"(`{target_id}`)\n\n" + "\n\n".join(blocks))


def _relationship_attribute_block(relationship: dict | None) -> str:
    """Renderiza os seis atributos em uma coluna larga e legível no Discord."""
    row = relationship or {}
    attributes = (
        ("🛡️", "Confiança", "trust_score", 50, "Quanto confia em você"),
        ("💙", "Afinidade", "affinity_score", 50, "Quanto gosta da convivência"),
        ("🤝", "Respeito", "respect_score", 50, "Quanto valoriza suas atitudes e opiniões"),
        ("🌿", "Intimidade", "intimacy_score", 20, "Conforto para conversar e compartilhar assuntos pessoais"),
        ("🌧️", "Irritação", "irritation_score", 0, "Incômodo recente; pode diminuir com o tempo"),
        ("✨", "Admiração", "admiration_score", 0, "Quanto valoriza suas qualidades e conquistas"),
    )
    lines = []
    for emoji, title, key, default, explanation in attributes:
        try:
            raw = row.get(key, default)
            value = max(0, min(100, int(raw if raw is not None else default)))
        except (TypeError, ValueError):
            value = default
        filled = max(0, min(10, round(value / 10)))
        # Os blocos █/░ são legíveis na fonte padrão do Discord; os símbolos
        # ▰/▱ eram renderizados como caixinhas em alguns clientes.
        bar = "█" * filled + "░" * (10 - filled)
        lines.append(
            f"{emoji} **{title}** · `{value}/100`  `{bar}`\n"
            f"_{explanation}_"
        )
    return "\n\n".join(lines)


def _memory_date_label(value) -> str:
    try:
        from datetime import datetime
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return stamp.strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return "data não registrada"


def relationship_dashboard_embed(character: str, relationship: dict,
                                  memories=None, consequences=None):
    """Painel de vínculo compacto, organizado em seções de largura total."""
    import relationship_engine

    label = _label(character)
    row = relationship or {}
    memory_rows = list(memories or [])
    consequence_rows = list(consequences or [])
    positive_memory_kinds = {
        "afeto", "ajuda", "promessa_cumprida", "interesse",
        "conversa_marcante", "vulnerabilidade", "orgulho", "desculpa",
    }
    positive_memory_count = sum(
        1 for item in memory_rows
        if str(item.get("kind") or "").casefold() in positive_memory_kinds
    )
    stage = relationship_engine.relationship_stage(
        row, memory_count=positive_memory_count
    )
    interactions_count = max(0, int(row.get("interaction_count") or 0))
    description = (
        f"**{stage}**  ·  {interactions_count} interação(ões) registradas\n"
        "O vínculo é construído por atitudes e acontecimentos; mensagens neutras não somam pontos."
    )
    embed = discord.Embed(
        title=f"Vínculo com {label}",
        description=description,
        color=discord.Color.from_rgb(142, 110, 190),
    )
    embed.add_field(
        name="Como está a convivência",
        value=_relationship_attribute_block(row),
        inline=False,
    )

    memory_lines = []
    kind_labels = {
        "afeto": "Momento positivo", "ajuda": "Ajuda oferecida",
        "promessa_cumprida": "Promessa cumprida", "interesse": "Atenção a uma preferência",
        "conversa_marcante": "Conversa marcante", "vulnerabilidade": "Confiança compartilhada",
        "decepcao": "Decepção", "desculpa": "Pedido de desculpas",
        "orgulho": "Conquista compartilhada", "ofensa": "Atrito",
        "brincadeira": "Brincadeira",
    }
    for item in memory_rows[:4]:
        kind = kind_labels.get(str(item.get("kind") or "").casefold(), "Lembrança")
        summary = ui.cortar(re.sub(r"\s+", " ", str(item.get("summary") or "")), 135)
        if summary:
            date_label = _memory_date_label(item.get("created_at"))
            memory_lines.append(f"• **{kind}** · `{date_label}`\n  {summary}")
    embed.add_field(
        name="Lembranças que ficaram",
        value="\n".join(memory_lines) if memory_lines else "Ainda não há lembranças marcantes registradas.",
        inline=False,
    )

    consequence_lines = []
    for item in consequence_rows[:3]:
        text = ui.cortar(re.sub(r"\s+", " ", str(item.get("consequence") or "")), 180)
        if text:
            consequence_lines.append(f"• {text}")
    if consequence_lines:
        embed.add_field(
            name="O que ficou marcado",
            value="\n".join(consequence_lines),
            inline=False,
        )

    embed.set_footer(
        text="Intimidade é conforto para conversar — não é proximidade física nem obrigação de compartilhar algo."
    )
    return embed


def _profile_dashboard_embed(character: str, target, memory_module):
    """Perfil legível do que a personagem lembra sobre um membro."""
    user_id = str(target.id)
    relationship = memory_module.get_relationship(user_id) or {}
    memories = memory_module.get_emotional_memories_layered(
        character, user_id, recent_days=365, recent_limit=5,
        strong_limit=4, strong_min_intensity=3,
    ) or []
    consequences = memory_module.get_lasting_consequences(character, user_id, 4) or []
    threads = memory_module.get_open_threads(character, user_id, 4) or []
    user_memory = str(memory_module.get_user_memory(user_id) or "").strip()

    embed = relationship_dashboard_embed(character, relationship, memories, consequences)
    label = _label(character)
    embed.title = f"O que {label} lembra"
    embed.description = f"**Perfil de {discord.utils.escape_markdown(_display(target))}**\nResumo da convivência e dos assuntos que vocês compartilharam."
    avatar = getattr(getattr(target, "display_avatar", None), "url", None)
    embed.set_author(name=f"{_display(target)} · memória individual", icon_url=avatar)

    if user_memory:
        embed.add_field(
            name="Memória pessoal",
            value=ui.cortar(user_memory, 950),
            inline=False,
        )
    if threads:
        thread_lines = []
        for item in threads[:4]:
            topic = ui.cortar(re.sub(r"\s+", " ", str(item.get("topic") or "")), 150)
            detail = ui.cortar(re.sub(r"\s+", " ", str(item.get("detail") or "")), 170)
            if topic:
                thread_lines.append(f"• **{topic}**" + (f"\n  {detail}" if detail else ""))
        if thread_lines:
            embed.add_field(name="Assuntos em aberto", value=ui.cortar("\n".join(thread_lines), 1000), inline=False)
    embed.set_footer(text="Informações registradas nas conversas; lembranças podem estar incompletas.")
    return embed


# ---------------------------------------------------------------------------
# Montagem dos comandos
# ---------------------------------------------------------------------------

async def _run_ai_command(interaction, ctx: dict, character: str, command: str,
                          pergunta: str) -> str:
    """Comandos que gastam IA: freio por pessoa e degradação gentil."""
    label = _label(character)
    memory = _memory_for(character, ctx)
    user_id = str(interaction.user.id)

    try:
        remaining = await asyncio.to_thread(
            memory.get_command_cooldown, user_id, command, character
        )
    except Exception:
        remaining = 0
    if remaining > 0:
        return (f"Calma. Esse comando libera de novo em "
                f"**{remaining // 60}min {remaining % 60}s**.")

    persona = ""
    try:
        from character_voice import character_personality
        persona = character_personality(character)[:1500]
    except Exception:
        pass

    if command == "carta":
        topic = str(pergunta or "").strip()[:300]
        prompt = (
            "Escreva uma carta pessoal e curta (até 5 frases) para esta pessoa. "
            "Comece com um vocativo e termine com uma despedida, na voz da personagem. "
            "Use detalhes reais do vínculo apenas se estiverem no contexto/persona; "
            "não invente acontecimentos. Sem listas ou explicações."
            + (f"\nTema opcional: {topic}" if topic else "")
        )
        temperature = 0.85
    else:
        prompt = (
            f"Pergunta do membro: {pergunta[:300]}\n\n"
            f"Responda em no máximo 3 frases, na voz de {label}. "
            "Não diga que é uma IA. Não peça permissão."
        )
        temperature = 0.9

    from providers import call_ai
    try:
        answer = await asyncio.to_thread(
            call_ai, persona, prompt, temperature, 500
        )
    except Exception as error:
        print(f"[SLASH] {command} {character} falhou: {type(error).__name__}")
        answer = ""

    if not answer:
        return "Não consegui falar agora. Tente de novo em alguns minutos."

    try:
        await asyncio.to_thread(memory.mark_command_used, user_id, command, character)
    except Exception:
        pass
    return ui.fechar_frase(answer)


def _build_character_commands(character: str, ctx: dict) -> list:
    """Devolve as funções de callback dos comandos de uma personagem."""
    label = _label(character)

    async def resetar_conversa(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        memory = _memory_for(character, ctx)
        try:
            text = await asyncio.to_thread(
                reset_conversation, memory, _counts(ctx, character),
                str(interaction.user.id), character,
            )
        except Exception as error:
            print(f"[SLASH] {character} reset falhou: {type(error).__name__}")
            text = "Não consegui limpar o histórico agora. Suas memórias permanentes não foram alteradas."
        await ui.enviar(interaction.followup.send, character, "resetar_conversa", text, interaction=interaction, ephemeral=True)

    async def limpar_memoria(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        text = start_memory_clear(
            _pending_clears(ctx, character), str(interaction.user.id), character
        )
        await ui.enviar(interaction.followup.send, character, "limpar_memoria", text, interaction=interaction, ephemeral=True)

    async def confirmar_limpeza(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            text = await asyncio.to_thread(
                confirm_memory_clear,
                _pending_clears(ctx, character), str(interaction.user.id), character,
                _memory_for(character, ctx), ctx["promises"], _counts(ctx, character),
                ctx.get("clear_shared_user_contributions"),
            )
        except Exception as error:
            print(f"[SLASH] {character} limpeza falhou: {type(error).__name__}")
            text = "Não consegui concluir a limpeza agora. Tente novamente mais tarde."
        await ui.enviar(interaction.followup.send, character, "confirmar_limpeza", text, interaction=interaction, ephemeral=True)

    async def cancelar_limpeza(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        text = cancel_memory_clear(
            _pending_clears(ctx, character), str(interaction.user.id), character
        )
        await ui.enviar(interaction.followup.send, character, "cancelar_limpeza", text, interaction=interaction, ephemeral=True)

    async def sem_mencoes(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            text = await asyncio.to_thread(
                set_mentions, _memory_for(character, ctx), str(interaction.user.id),
                character, False,
            )
        except Exception:
            text = "Não consegui salvar essa preferência agora."
        await ui.enviar(interaction.followup.send, character, "sem_mencoes", text, interaction=interaction, ephemeral=True)

    async def aceitar_mencoes(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            text = await asyncio.to_thread(
                set_mentions, _memory_for(character, ctx), str(interaction.user.id),
                character, True,
            )
        except Exception:
            text = "Não consegui salvar essa preferência agora."
        await ui.enviar(interaction.followup.send, character, "aceitar_mencoes", text, interaction=interaction, ephemeral=True)

    async def minhas_promessas(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        try:
            text = await asyncio.to_thread(
                list_promises, ctx["promises"], character, str(interaction.user.id)
            )
        except Exception as error:
            print(f"[SLASH] promessas {character}: {type(error).__name__}")
            text = "Não consegui consultar suas promessas agora."
        await ui.enviar(interaction.followup.send, character, "minhas_promessas", text, interaction=interaction, ephemeral=False)

    async def perfil(interaction: discord.Interaction, membro: discord.Member | None = None):
        await interaction.response.defer(ephemeral=False)
        target = membro or interaction.user
        try:
            embed = await asyncio.to_thread(
                _profile_dashboard_embed, character, target, _memory_for(character, ctx)
            )
        except Exception as error:
            print(f"[SLASH] perfil {character}: {type(error).__name__}: {str(error)[:160]}")
            embed = discord.Embed(
                title=f"O que {label} lembra",
                description="Não consegui montar o perfil agora. Verifique os logs e tente novamente.",
                color=discord.Color.orange(),
            )
            embed.set_author(name=_display(target))
        await interaction.followup.send(embed=ui.vestir(embed, character, interaction), ephemeral=False)

    async def diario(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        from datetime import date, timedelta
        try:
            import diary
            row = await asyncio.to_thread(diary.get_entry, character, date.today())
            if not row:
                row = await asyncio.to_thread(
                    diary.get_entry, character, date.today() - timedelta(days=1)
                )
        except Exception as error:
            print(f"[SLASH] diario {character}: {type(error).__name__}")
            row = None
        if not row:
            text = f"A **{label}** ainda não escreveu nada."
        else:
            text = (f"**Diário da {label} — {str(row.get('entry_date'))[:10]}**\n\n"
                    f"{ui.cortar(row.get('entry_text') or '', 3500)}")
        await ui.enviar(interaction.followup.send, character, "diario", text, interaction=interaction, ephemeral=False)

    async def humor(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        try:
            import presence_mood
            ambient = await asyncio.to_thread(presence_mood.character_ambient, character)
            text = interactions.mood_report(character, ambient)
        except Exception as error:
            print(f"[SLASH] humor {character}: {type(error).__name__}")
            text = f"Não consegui consultar o estado da {label} agora."
        await ui.enviar(interaction.followup.send, character, "humor", text, interaction=interaction, ephemeral=False)

    async def relacionamento(interaction: discord.Interaction):
        """Comando público: todos no canal podem ver o vínculo do autor com a personagem."""
        # Sem owner_only/checks: qualquer membro pode executar e a resposta
        # aparece publicamente no canal, visível para todos os participantes.
        await interaction.response.defer(ephemeral=False)
        memory = _memory_for(character, ctx)
        user_id = str(interaction.user.id)
        try:
            relationship, memories, consequences = await asyncio.gather(
                asyncio.to_thread(memory.get_relationship, user_id),
                asyncio.to_thread(memory.get_emotional_memories_layered,
                                  character, user_id, recent_days=365,
                                  recent_limit=5, strong_limit=5,
                                  strong_min_intensity=3),
                asyncio.to_thread(memory.get_lasting_consequences,
                                  character, user_id, 5),
            )
            embed = relationship_dashboard_embed(
                character, relationship, memories, consequences
            )
            avatar = getattr(getattr(interaction.user, "display_avatar", None), "url", None)
            embed.set_author(
                name=f"{interaction.user.display_name} · vínculo individual",
                icon_url=avatar,
            )
        except Exception as error:
            print(f"[SLASH] relacionamento {character}: {type(error).__name__}: {str(error)[:160]}")
            embed = discord.Embed(
                title=f"Relacionamento com {label}",
                description="Não consegui carregar o painel agora. Tente novamente daqui a pouco.",
                color=discord.Color.orange(),
            )
        await interaction.followup.send(embed=ui.vestir(embed, character, interaction), ephemeral=False)

    async def progresso(interaction: discord.Interaction,
                        membro: discord.Member = None):
        """Só o dono: progresso de qualquer pessoa, em resposta privada."""
        if not is_admin_user(interaction.user):
            await ui.enviar(interaction.response.send_message, character, "progresso", "Este comando é exclusivo do proprietário do bot.", interaction=interaction, ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        target = membro or interaction.user
        try:
            import romance
            relationship = await asyncio.to_thread(
                _memory_for(character, ctx).get_relationship, str(target.id))
            body = await asyncio.to_thread(
                romance.progress_text, character, str(target.id), relationship)
            text = f"**{label}** → **{_display(target)}**\n{body}"
        except Exception as error:
            print(f"[SLASH] {character} progresso falhou: {type(error).__name__}")
            text = "Não consegui carregar o progresso agora."
        await ui.enviar(interaction.followup.send, character, "progresso", text, interaction=interaction, ephemeral=True)

    async def admin_relacionamento(interaction: discord.Interaction,
                                   membro: discord.Member):
        """Painel individual da personagem para administração, com o visual de /relacionamento."""
        if not is_admin_user(interaction.user):
            await ui.enviar(interaction.response.send_message, character, "admin_relacionamento", "Este comando é exclusivo do proprietário do bot.", interaction=interaction, ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        memory = _memory_for(character, ctx)
        target_id = str(membro.id)
        try:
            relationship, memories, consequences = await asyncio.gather(
                asyncio.to_thread(memory.get_relationship, target_id),
                asyncio.to_thread(
                    memory.get_emotional_memories_layered, character, target_id,
                    recent_days=365, recent_limit=5, strong_limit=5,
                    strong_min_intensity=3,
                ),
                asyncio.to_thread(memory.get_lasting_consequences,
                                  character, target_id, 5),
            )
            embed = relationship_dashboard_embed(
                character, relationship, memories, consequences
            )
            avatar = getattr(getattr(membro, "display_avatar", None), "url", None)
            embed.set_author(
                name=f"{_display(membro)} · consulta administrativa",
                icon_url=avatar,
            )
        except Exception as error:
            print(
                f"[SLASH] admin_relacionamento {character}: "
                f"{type(error).__name__}: {str(error)[:160]}"
            )
            embed = discord.Embed(
                title=f"Relacionamento com {label}",
                description=(
                    f"Não consegui carregar o vínculo de **{_display(membro)}**. "
                    "Verifique os logs e tente novamente."
                ),
                color=discord.Color.orange(),
            )
        await interaction.followup.send(embed=ui.vestir(embed, character, interaction), ephemeral=True)

    async def consequencias(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        try:
            rows = await asyncio.to_thread(
                _memory_for(character, ctx).get_lasting_consequences,
                character, str(interaction.user.id), 10,
            )
            text = interactions.consequences_report(character, rows)
        except Exception as error:
            print(f"[SLASH] consequencias {character}: {type(error).__name__}")
            text = "Não consegui consultar agora."
        await ui.enviar(interaction.followup.send, character, "consequencias", text, interaction=interaction, ephemeral=False)

    async def assuntos(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        try:
            rows = await asyncio.to_thread(
                _memory_for(character, ctx).get_open_threads,
                character, str(interaction.user.id), 10,
            )
            text = interactions.threads_report(character, rows)
        except Exception as error:
            print(f"[SLASH] assuntos {character}: {type(error).__name__}")
            text = "Não consegui consultar agora."
        await ui.enviar(interaction.followup.send, character, "assuntos", text, interaction=interaction, ephemeral=False)

    async def timeline(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        memory = _memory_for(character, ctx)
        user_id = str(interaction.user.id)
        try:
            memories = await asyncio.to_thread(
                memory.get_emotional_memories_layered, character, user_id)
            consequences = await asyncio.to_thread(
                memory.get_lasting_consequences, character, user_id, 15)
            threads = await asyncio.to_thread(
                memory.get_open_threads, character, user_id, 15)
            text = interactions.timeline_report(character, memories, consequences, threads)
        except Exception as error:
            print(f"[SLASH] timeline {character}: {type(error).__name__}")
            text = "Não consegui montar a linha do tempo agora."
        await ui.enviar(interaction.followup.send, character, "timeline", text, interaction=interaction, ephemeral=False)

    async def ranking(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        try:
            rows = await asyncio.to_thread(_memory_for(character, ctx).get_ranking, 10)
            text = interactions.ranking_report(character, rows)
        except Exception as error:
            print(f"[SLASH] ranking {character}: {type(error).__name__}")
            text = "Não consegui montar o ranking agora."
        await ui.enviar(interaction.followup.send, character, "ranking", text, interaction=interaction, ephemeral=False)

    async def ranking_afinidade(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        try:
            rows = await asyncio.to_thread(
                _memory_for(character, ctx).get_affinity_ranking, 25
            )
            text = interactions.affinity_ranking_report(character, rows)
        except Exception as error:
            print(f"[SLASH] ranking_afinidade {character}: {type(error).__name__}")
            text = "Não consegui montar o ranking de afinidade agora."
        await ui.enviar(interaction.followup.send, character, "ranking_afinidade", text, interaction=interaction, ephemeral=False)

    async def rem(interaction: discord.Interaction):
        import routing
        routing.set_active_character(interaction.channel_id, interaction.user.id, "rem")
        await ui.enviar(interaction.response.send_message, character, "rem", "Conversa alternada para a **Rem** neste canal. "
            "Agora você pode falar normalmente sem precisar marcar ela. "
            "Use `/ram` quando quiser alternar para a **Ram**.", interaction=interaction, ephemeral=True)

    async def ram(interaction: discord.Interaction):
        import routing
        routing.set_active_character(interaction.channel_id, interaction.user.id, "ram")
        await ui.enviar(interaction.response.send_message, character, "ram", "Conversa alternada para a **Ram** neste canal. "
            "Agora você pode falar normalmente sem precisar marcar ela. "
            "Use `/rem` para voltar para a **Rem** ou `/ambas` para falar com as duas.", interaction=interaction, ephemeral=True)

    async def ambas(interaction: discord.Interaction):
        import routing
        routing.set_active_character(interaction.channel_id, interaction.user.id, "ambas")
        await ui.enviar(interaction.response.send_message, character, "ambas", "Modo **Rem + Ram** ativado neste canal! "
            "Agora as duas respondem às suas mensagens sem precisar marcar. "
            "Use `/rem`, `/ram` ou `/silencio` quando quiser mudar.", interaction=interaction, ephemeral=True)

    async def silencio(interaction: discord.Interaction):
        import routing
        if character in {"shaula", "echidna"}:
            key = (interaction.channel_id, interaction.user.id)
            quiet = routing.get_active_character(*key) == "nenhuma"
            routing.set_active_character(*key, "rem" if quiet else "nenhuma")
            if character == "echidna":
                message = (
                    "Voltei a responder neste canal."
                    if quiet else
                    "Está bem, vou deixar você conversar em paz. "
                    "Uma menção direta a mim ainda chama minha atenção; "
                    "use `/silencio` novamente quando quiser reativar minhas respostas."
                )
            else:
                message = (
                    "Voltei a te responder!" if quiet else
                    "Tá bom, fico quieta... Me marca ou usa `/silencio` de novo."
                )
            await ui.enviar(interaction.response.send_message, character, "silencio", message, interaction=interaction, ephemeral=True)
            return
        routing.set_active_character(interaction.channel_id, interaction.user.id, "nenhuma")
        await ui.enviar(interaction.response.send_message, character, "silencio", "Modo **silêncio** ativado neste canal! "
            "Você pode falar qualquer coisa normalmente sem que **Rem** ou **Ram** respondam "
            "(a menos que você marque ou chame uma delas pelo nome). "
            "Use `/rem`, `/ram` ou `/ambas` para voltar.", interaction=interaction, ephemeral=True)

    async def aniversario(interaction: discord.Interaction, data: str | None = None):
        await interaction.response.defer(ephemeral=False)
        memory = _memory_for(character, ctx)
        user_id = str(interaction.user.id)
        if not data:
            try:
                relationship = await asyncio.to_thread(memory.get_relationship, user_id)
                text = interactions.birthday_report(
                    character, relationship.get("birthday_month"),
                    relationship.get("birthday_day"),
                )
            except Exception:
                text = "Não consegui consultar seu aniversário agora."
            await ui.enviar(interaction.followup.send, character, "aniversario", text, interaction=interaction, ephemeral=False)
            return
        parsed = interactions.parse_birthday(data)
        if not parsed:
            await ui.enviar(interaction.followup.send, character, "aniversario", "Não entendi a data. Use `DD/MM`, como `25/12`.", interaction=interaction, ephemeral=False)
            return
        month, day = parsed
        try:
            await asyncio.to_thread(memory.set_birthday, user_id, month, day)
            # Marca afetiva: o aniversário entra no que a personagem sente
            # pela pessoa, não só numa coluna do banco.
            try:
                await asyncio.to_thread(
                    memory.save_emotional_memory, character, user_id,
                    interaction.user.display_name, "afeto",
                    f"Contou que faz aniversário em "
                    f"{interactions.birthday_text(month, day)}, e eu prometi não esquecer.",
                    3, None, None,
                )
            except Exception as error:
                print(f"[SLASH] aniversario/marca {character}: {type(error).__name__}")
            text = interactions.birthday_saved(
                character, month, day, interaction.user.mention
            )
        except Exception as error:
            print(f"[SLASH] aniversario {character}: {type(error).__name__}")
            text = "Não consegui salvar seu aniversário agora."
        await ui.enviar(interaction.followup.send, character, "aniversario", text, interaction=interaction, ephemeral=False)

    async def presente(interaction: discord.Interaction, item: str):
        await interaction.response.defer(ephemeral=False)
        memory = _memory_for(character, ctx)
        user_id = str(interaction.user.id)
        try:
            await asyncio.to_thread(memory.save_gift, character, user_id, item)
            text = interactions.gift_reaction(character, item)
            if str(character).casefold() in {"rem", "ram", "echidna", "shaula"}:
                try:
                    import romance
                    await asyncio.to_thread(romance.register_gift, character, user_id, item)
                except Exception as romance_error:
                    print(f"[ROMANCE] presente {character}: {type(romance_error).__name__}")
        except Exception as error:
            print(f"[SLASH] presente {character}: {type(error).__name__}")
            text = "Não consegui registrar o presente agora."
        await ui.enviar(interaction.followup.send, character, "presente", text, interaction=interaction, ephemeral=False)

    async def carta(interaction: discord.Interaction, tema: str = ""):
        """A personagem escreve uma carta pessoal para quem executou o comando."""
        await interaction.response.defer(ephemeral=False)
        text = await _run_ai_command(interaction, ctx, character, "carta", tema)
        if text and not text.startswith(("Não consegui", "Calma.")):
            try:
                import romance
                await asyncio.to_thread(
                    romance.register_letter, character, str(interaction.user.id)
                )
            except Exception as error:
                print(f"[ROMANCE] carta {character}: {type(error).__name__}")
            if str(character).casefold() == "echidna":
                try:
                    await asyncio.to_thread(
                        _memory_for(character, ctx).save_letter,
                        str(interaction.user.id), text,
                    )
                except Exception as error:
                    print(f"[CARTA] Echidna: falha ao guardar: {type(error).__name__}")
        await ui.enviar(interaction.followup.send, character, "carta", text, interaction=interaction, ephemeral=False)

    async def fofoca(interaction: discord.Interaction, membro: discord.Member):
        await interaction.response.defer(ephemeral=False)
        try:
            import relationship_engine
            memory = _memory_for(character, ctx)
            relationship = await asyncio.to_thread(memory.get_relationship, str(membro.id))
            band = relationship_engine.relationship_band(relationship)
            try:
                memories = await asyncio.to_thread(
                    memory.get_emotional_memories_layered, character, str(membro.id)
                )
            except Exception:
                memories = []
            name = getattr(membro, "display_name", str(membro.id))
            text = interactions.gossip_report(
                character, name, relationship, band, memories
            )
        except Exception as error:
            print(f"[SLASH] fofoca {character}: {type(error).__name__}")
            text = "Não consegui comentar agora."
        await ui.enviar(interaction.followup.send, character, "fofoca", text, interaction=interaction, ephemeral=False)

    async def laboratorio(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        import echidna_lore
        periodo = echidna_lore.castle_period()
        texto = (
            f"**O laboratório de Echidna**\n\n"
            f"{echidna_lore.CASTLE_ATMOSPHERE.get(periodo, '')}\n\n"
            f"{echidna_lore.CASTLE_MOOD.get(periodo, '')}\n\n"
            f"_O que você trouxe para eu examinar?_"
        )
        await ui.enviar(interaction.followup.send, character, "laboratorio", texto, interaction=interaction)

    callbacks = {
        "resetar_conversa": resetar_conversa,
        "limpar_memoria": limpar_memoria,
        "confirmar_limpeza": confirmar_limpeza,
        "cancelar_limpeza": cancelar_limpeza,
        "sem_mencoes": sem_mencoes,
        "aceitar_mencoes": aceitar_mencoes,
        "minhas_promessas": minhas_promessas,
        "perfil": perfil,
        "diario": diario,
        "humor": humor,
        "relacionamento": relacionamento,
        "admin_relacionamento": admin_relacionamento,
        "progresso": progresso,
        "consequencias": consequencias,
        "assuntos": assuntos,
        "timeline": timeline,
        "ranking": ranking,
        "ranking_afinidade": ranking_afinidade,
        "aniversario": aniversario,
        "presente": presente,
        "carta": carta,
        "fofoca": fofoca,
    }
    if character in {"shaula", "echidna"}:
        callbacks["silencio"] = silencio

    if character in {"rem", "ram"}:
        callbacks["rem"] = rem
        callbacks["ram"] = ram
        callbacks["ambas"] = ambas
        callbacks["silencio"] = silencio
    async def carta_echidna(interaction: discord.Interaction,
                            tema: str = ""):
        """A carta dela: sem despedida afetuosa, assinada 'E.'"""
        await interaction.response.defer(ephemeral=False)
        import echidna_lore
        try:
            memory = _memory_for(character, ctx)
            observacoes = await asyncio.to_thread(
                memory.get_observations, str(interaction.user.id), 5
            )
            texto = await asyncio.to_thread(
                memory.get_user_memory, str(interaction.user.id)
            )
            corpo = echidna_lore.letter_body(
                _display(interaction.user), tema,
                [str(r.get("observation") or "") for r in observacoes],
            )
            await asyncio.to_thread(memory.save_letter, str(interaction.user.id), corpo)
        except Exception as error:
            print(f"[SLASH] echidna carta: {type(error).__name__}")
            corpo = "Não consegui escrever a carta agora. O Castelo está gelado."
        await ui.enviar(interaction.followup.send, character, "carta_echidna", corpo, interaction=interaction, ephemeral=False)

    async def experimento(interaction: discord.Interaction):
        """O que ela concluiu sobre o servidor."""
        await interaction.response.defer(ephemeral=False)
        import echidna_lore
        try:
            memory = _memory_for(character, ctx)
            respostas = await asyncio.to_thread(
                memory.get_answered_experiments, str(interaction.user.id), 8
            )
            texto = echidna_lore.experiment_report(respostas)
        except Exception as error:
            print(f"[SLASH] echidna experimento: {type(error).__name__}")
            texto = "Não consegui abrir os experimentos agora."
        await ui.enviar(interaction.followup.send, character, "experimento", texto, interaction=interaction, ephemeral=False)

    async def _consultar_bruxa(interaction: discord.Interaction, bruxa: str,
                               pergunta: str, ja_respondido: bool = False):
        """O corpo do /conselho, compartilhado com os atalhos /satella etc.

        `ja_respondido=True` quando quem chamou já deu defer no clique do
        menu. Dar defer duas vezes levanta InteractionResponded, a exceção é
        engolida pelo on_error da View e o clique parece não fazer nada.
        """
        if not ja_respondido:
            await interaction.response.defer(ephemeral=False)
        import echidna_lore

        escolhida = echidna_lore.resolve_witch(bruxa)
        if not escolhida:
            opcoes = ", ".join(echidna_lore.witch_choices())
            await ui.enviar(interaction.followup.send, character, "conselho", f"Essa não é uma das bruxas que eu conheço. Tente: {opcoes}.", interaction=interaction, ephemeral=False)
            return
        if not str(pergunta or "").strip():
            await ui.enviar(interaction.followup.send, character, "conselho", "Faça uma pergunta de verdade. Elas não gostam de ser convocadas "
                "para nada.", interaction=interaction, ephemeral=False)
            return

        # Freio próprio por pessoa e por bruxa: são seis, e cada uma gasta IA.
        memory = _memory_for(character, ctx)
        user_id = str(interaction.user.id)
        comando = f"conselho_{escolhida}"
        try:
            restante = await asyncio.to_thread(
                memory.get_command_cooldown, user_id, comando, character
            )
            # Freio geral: consultar as seis em sequência gastaria seis
            # chamadas de IA de uma vez.
            geral = await asyncio.to_thread(
                memory.get_command_cooldown, user_id, "conselho", character
            )
        except Exception:
            restante = 0
            geral = 0
        if restante > 0:
            await ui.enviar(interaction.followup.send, character, "conselho", f"{echidna_lore.WITCHES[escolhida]['name']} ainda não quer falar "
                f"com você. Volte em **{restante // 60}min {restante % 60}s**.", interaction=interaction, ephemeral=False)
            return
        if geral > 0:
            await ui.enviar(interaction.followup.send, character, "conselho", "Uma bruxa por vez. Elas se cansam — e você também deveria. "
                f"Volte em **{geral // 60}min {geral % 60}s**.", interaction=interaction, ephemeral=False)
            return

        from providers import call_ai
        try:
            resposta = await asyncio.to_thread(
                call_ai,
                echidna_lore.witch_persona(escolhida),
                echidna_lore.witch_prompt(
                    escolhida, pergunta, _display(interaction.user)
                ),
                0.9,
                500,
            )
        except Exception as error:
            # Sem o tipo do erro o log não diz nada: "RuntimeError" tanto pode
            # ser chave faltando quanto provedor fora do ar.
            print(f"[CONSELHO] {escolhida} falhou: {type(error).__name__}: "
                  f"{str(error)[:200]}")
            resposta = ""

        if not resposta:
            await ui.enviar(interaction.followup.send, character, "conselho", "Nenhuma delas respondeu agora. O Castelo está longe hoje.", interaction=interaction, ephemeral=False)
            return

        try:
            await asyncio.to_thread(memory.mark_command_used, user_id, comando, character)
            await asyncio.to_thread(memory.mark_command_used, user_id, "conselho", character)
        except Exception:
            pass

        await ui.enviar(interaction.followup.send, character, "conselho", echidna_lore.format_witch_reply(escolhida, ui.fechar_frase(resposta)), interaction=interaction, ephemeral=False)

    async def reler_carta(interaction: discord.Interaction):
        """A última carta que ela escreveu para você. Sem IA: é leitura."""
        await interaction.response.defer(ephemeral=False)
        memory = _memory_for(character, ctx)
        user_id = str(interaction.user.id)
        try:
            row = await asyncio.to_thread(memory.get_last_letter, user_id)
        except Exception as error:
            print(f"[SLASH] reler_carta {character}: {type(error).__name__}")
            row = None
        if not row:
            await ui.enviar(interaction.followup.send, character, "reler_carta", "Eu não escrevi nenhuma carta para você. Ainda.", interaction=interaction, ephemeral=False)
            return
        data = str(row.get("created_at") or "")[:10]
        corpo = ui.cortar(row.get("body") or "", 3400)
        await ui.enviar(interaction.followup.send, character, "reler_carta", f"**Carta** — {data}\n\n{corpo}", interaction=interaction, ephemeral=False)

    async def conselho_todas(interaction: discord.Interaction, tema: str | None = None):
        """As seis bruxas de uma vez, sem IA. É o `council()` pronto."""
        await interaction.response.defer(ephemeral=False)
        import echidna_lore

        escolhido = str(tema or "").strip().casefold()
        if escolhido and escolhido not in echidna_lore.council_topics():
            await ui.enviar(interaction.followup.send, character, "conselho_todas", "Elas só discutem quatro coisas: "
                + ", ".join(f"`{t}`" for t in echidna_lore.council_topics())
                + ".", interaction=interaction, ephemeral=False)
            return
        try:
            texto = echidna_lore.council(tema=escolhido)
        except Exception as error:
            print(f"[CONSELHO] todas: {type(error).__name__}")
            texto = ""
        if not texto:
            texto = "Nenhuma delas quis falar hoje. Isso também é uma resposta."
        await ui.enviar(interaction.followup.send, character, "conselho_todas", texto, interaction=interaction, ephemeral=False)

    async def conselho(interaction: discord.Interaction, pergunta: str = ""):
        """Abre o menu das seis bruxas — escolher, não digitar."""
        await interaction.response.defer(ephemeral=False)
        import echidna_lore

        opcoes = [
            discord.SelectOption(
                label=data["name"],
                value=key,
                description=data["title"],
            )
            for key, data in echidna_lore.WITCHES.items()
        ]
        seletor = discord.ui.Select(
            placeholder="Qual bruxa você quer consultar?",
            min_values=1,
            max_values=1,
            options=opcoes,
        )

        async def _escolhida(select_interaction: discord.Interaction):
            escolha = (select_interaction.data.get("values") or [""])[0]
            print(f"[CONSELHO] menu: escolheram {escolha!r}.")
            await select_interaction.response.defer(ephemeral=False)
            nome = echidna_lore.WITCHES.get(escolha, {}).get("name", "?")
            if not str(pergunta or "").strip():
                await ui.enviar(select_interaction.followup.send, character, "_escolhida", f"**{nome}** está aqui. Mas você não perguntou nada — fale "
                    f"de novo com `/conselho pergunta:...` e me escolha.", interaction=select_interaction, ephemeral=False)
                return
            await _consultar_bruxa(
                select_interaction, escolha, pergunta, ja_respondido=True
            )

        seletor.callback = _escolhida

        class _ConselhoView(discord.ui.View):
            """Sem isto, qualquer erro no clique morre em silêncio: o on_error
            padrão da View não imprime nada."""

            async def on_error(self, interaction, error, item):
                print(f"[CONSELHO] erro no clique: {type(error).__name__}: "
                      f"{str(error)[:300]}")
                try:
                    if not interaction.response.is_done():
                        await interaction.response.defer(ephemeral=False)
                    await ui.enviar(interaction.followup.send, character, "on_error", "Alguma coisa deu errado do meu lado. Tente de novo.", interaction=interaction, ephemeral=False)
                except Exception:
                    pass

        vista = _ConselhoView(timeout=180)
        vista.add_item(seletor)

        texto = "**Quem você quer consultar?**"
        if str(pergunta or "").strip():
            texto += f"\n> {ui.cortar(pergunta, 200)}"
        await ui.enviar(interaction.followup.send, character, "conselho", texto, interaction=interaction, view=vista, ephemeral=False)

    # Atalhos: /satella, /minerva, /daphne, /typhon, /carmilla, /sekhmet.
    # Um comando por bruxa porque o Discord não deixa escolher em menu antes
    # de digitar a pergunta.
    def _atalho_de(bruxa: str):
        async def _callback(interaction: discord.Interaction, pergunta: str = ""):
            await _consultar_bruxa(interaction, bruxa, pergunta)
        _callback.__name__ = bruxa
        return _callback

    async def questionar(interaction: discord.Interaction):
        """Ela faz uma pergunta de Re:Zero até o arco 6 e espera a resposta."""
        await interaction.response.defer(ephemeral=False)
        import echidna_quiz

        memory = _memory_for(character, ctx)
        user_id = str(interaction.user.id)
        try:
            estado = await asyncio.to_thread(memory.get_quiz, user_id)
        except Exception as error:
            print(f"[QUIZ] Echidna: falha ao carregar placar: {type(error).__name__}")
            await ui.enviar(interaction.followup.send, character, "questionar", "Meu caderno de perguntas se perdeu. Tente de novo depois.", interaction=interaction, ephemeral=False)
            return

        dificuldade = str(estado.get("difficulty") or "facil")
        vistas = list(estado.get("seen") or [])
        pergunta = echidna_quiz.pick_question(dificuldade, vistas)

        # Esgotou o nível: sobe, ou avisa que acabou.
        if pergunta is None:
            subiu = echidna_quiz.next_difficulty(dificuldade, 99)
            if subiu != dificuldade:
                dificuldade = subiu
                vistas = []
                pergunta = echidna_quiz.pick_question(dificuldade, vistas)
            if pergunta is None:
                await ui.enviar(interaction.followup.send, character, "questionar", "Você respondeu tudo o que eu tinha. Não sobrou pergunta "
                    "neste nível — e eu não vou inventar.", interaction=interaction, ephemeral=False)
                return

        try:
            await asyncio.to_thread(
                memory.save_quiz, user_id,
                difficulty=dificuldade, asked_question=pergunta[0],
            )
        except Exception as error:
            print(f"[QUIZ] Echidna: falha ao salvar pergunta: {type(error).__name__}")

        total = int(estado.get("correct") or 0) + int(estado.get("wrong") or 0) + 1
        texto = echidna_quiz.format_question(dificuldade, pergunta, total)
        texto += (
            "\n\n_Responda com o número, aqui no canal. A sessão continua "
            "sozinha até você parar._"
        )

        class _QuizView(discord.ui.View):
            """O botão de parar. Sem ele, sair exigiria digitar 'parar'."""

            def __init__(self):
                super().__init__(timeout=1800)
                self.dono = str(interaction.user.id)

            @discord.ui.button(label="Parar", style=discord.ButtonStyle.secondary,
                               emoji="\u23f9")
            async def parar(self, button_interaction: discord.Interaction,
                            button: discord.ui.Button):
                if str(button_interaction.user.id) != self.dono:
                    await ui.enviar(button_interaction.response.send_message, character, "parar", "A sessão é de outra pessoa.", interaction=button_interaction, ephemeral=True)
                    return
                await button_interaction.response.defer(ephemeral=False)
                try:
                    atual = await asyncio.to_thread(memory.get_quiz, self.dono)
                    await asyncio.to_thread(
                        memory.save_quiz, self.dono, asked_question=""
                    )
                    placar = echidna_quiz.score_line(
                        str(atual.get("difficulty") or "facil"),
                        int(atual.get("correct") or 0),
                        int(atual.get("wrong") or 0),
                        int(atual.get("streak") or 0),
                    )
                except Exception as error:
                    print(f"[QUIZ] parar: {type(error).__name__}")
                    placar = "Sessão encerrada."
                self.stop()
                await ui.enviar(button_interaction.followup.send, character, "parar", f"Encerramos. {placar}\n\n_Quando quiser voltar, `/questionar`._", interaction=button_interaction, ephemeral=False)

        await ui.enviar(interaction.followup.send, character, "questionar", texto, interaction=interaction, view=_QuizView(), ephemeral=False)

    async def observacoes(interaction: discord.Interaction):
        """O que ela já concluiu sobre você."""
        await interaction.response.defer(ephemeral=False)
        try:
            memory = _memory_for(character, ctx)
            rows = await asyncio.to_thread(
                memory.get_observations, str(interaction.user.id), 8
            )
            if not rows:
                texto = ("**Observações**\n\nAinda não concluí nada sobre você. "
                         "Fale mais e eu volto a olhar.")
            else:
                linhas = ["**O que eu já concluí sobre você**", ""]
                for row in rows:
                    linhas.append(f"- {ui.cortar(row.get('observation') or '', 240)}")
                linhas.append("")
                linhas.append("_Não são lembranças do que você disse. São as minhas "
                              "conclusões._")
                texto = "\n".join(linhas)
        except Exception as error:
            print(f"[SLASH] echidna observacoes: {type(error).__name__}")
            texto = "Não consegui abrir as observações agora."
        await ui.enviar(interaction.followup.send, character, "observacoes", texto, interaction=interaction, ephemeral=False)

    async def surpreender(interaction: discord.Interaction, gesto: str = ""):
        """O membro faz uma surpresa para a personagem."""
        await interaction.response.defer(ephemeral=False)
        uid = str(interaction.user.id)
        name = getattr(interaction.user, "display_name", None) or "membro"
        try:
            import romance
            if not (romance.enabled() and romance.supports(character)):
                text = "O romance está desligado no momento."
            else:
                relationship = await asyncio.to_thread(
                    _memory_for(character, ctx).get_relationship, uid)
                _ok, text = await asyncio.to_thread(
                    romance.user_surprise, character, uid, name, gesto,
                    relationship=relationship)
        except Exception as error:
            print(f"[SLASH] surpreender {character}: {type(error).__name__}: {str(error)[:160]}")
            text = "Não consegui fazer isso agora. Tente de novo mais tarde."
        await ui.enviar(interaction.followup.send, character, "surpreender", text, interaction=interaction, ephemeral=False, allowed_mentions=discord.AllowedMentions.none())

    async def namorar(interaction: discord.Interaction):
        """Pedido de namoro: ela aceita ou recusa (regras locais, sem IA)."""
        await interaction.response.defer(ephemeral=False)
        uid = str(interaction.user.id)
        name = getattr(interaction.user, "display_name", None) or "membro"
        try:
            import romance
            relationship = await asyncio.to_thread(
                _memory_for(character, ctx).get_relationship, uid)
            text, _accepted = await asyncio.to_thread(
                romance.request_dating, character, uid, name, relationship)
        except Exception as error:
            print(f"[SLASH] namorar {character}: {type(error).__name__}: {str(error)[:160]}")
            text = "Não consegui responder agora. Tente de novo mais tarde."
        await ui.enviar(interaction.followup.send, character, "namorar", discord.utils.escape_markdown(text), interaction=interaction, ephemeral=False, allowed_mentions=discord.AllowedMentions.none())

    async def terminar(interaction: discord.Interaction):
        """O membro termina o namoro."""
        await interaction.response.defer(ephemeral=False)
        uid = str(interaction.user.id)
        name = getattr(interaction.user, "display_name", None) or "membro"
        try:
            import romance
            text, _ = await asyncio.to_thread(
                romance.end_relationship, character, uid, name, reason="membro")
        except Exception as error:
            print(f"[SLASH] terminar {character}: {type(error).__name__}: {str(error)[:160]}")
            text = "Não consegui concluir isso agora. Nada foi alterado."
        await ui.enviar(interaction.followup.send, character, "terminar", discord.utils.escape_markdown(text), interaction=interaction, ephemeral=False, allowed_mentions=discord.AllowedMentions.none())

    async def status_namoro(interaction: discord.Interaction):
        """Como ela se sente em relação a você (só você vê, sem números)."""
        await interaction.response.defer(ephemeral=True)
        uid = str(interaction.user.id)
        name = getattr(interaction.user, "display_name", None) or "membro"
        try:
            import romance
            row = await asyncio.to_thread(romance.get_row, character, uid)
            text = romance.status_text(character, row, name)
            if row.get("status") != "dating" and is_admin_user(interaction.user):
                occupied = await asyncio.to_thread(
                    romance.world_occupied_by_other, character, uid, name)
                if occupied:
                    text += ("\n\n*Dono:* a Continuidade Global diz que ela já namora, "
                             "mas não consegui ligar isso a você. Se o namoro é seu, use "
                             "`/admin_romance` com a ação **Proteger**. Isso não altera "
                             "nenhuma memória.")
        except Exception as error:
            print(f"[SLASH] status_namoro {character}: {type(error).__name__}: {str(error)[:160]}")
            text = "Não consegui consultar agora."
        await ui.enviar(interaction.followup.send, character, "status_namoro", text, interaction=interaction, ephemeral=True)

    async def nosso_resumo(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            import romance
            text = await asyncio.to_thread(romance.couple_summary, character, str(interaction.user.id))
        except Exception as error:
            print(f"[SLASH] nosso_resumo {character}: {type(error).__name__}")
            text = "Não consegui montar a retrospectiva agora."
        await ui.enviar(interaction.followup.send, character, "nosso_resumo", text, interaction=interaction, ephemeral=True)

    async def album(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            import romance
            import romance_media
            uid = str(interaction.user.id)
            row = await asyncio.to_thread(romance.get_row, character, uid)
            if row.get("status") in {"dating", "ended"}:
                memories = await asyncio.to_thread(romance.get_romantic_memories, character, uid, 8)
                if memories:
                    embeds, files = romance_media.build_album_cards(character, memories, max_cards=8)
                    kwargs = {"embeds": embeds, "ephemeral": True}
                    if files:
                        kwargs["files"] = files
                    await interaction.followup.send(**kwargs)
                    return
            text = await asyncio.to_thread(romance.album_text, character, uid)
        except Exception as error:
            print(f"[SLASH] album {character}: {type(error).__name__}: {str(error)[:200]}")
            text = "Não consegui abrir o álbum agora."
        print(f"[SLASH] album {character}: enviando fallback texto (sem cards).")
        await ui.enviar(interaction.followup.send, character, "album", text, interaction=interaction, ephemeral=True)

    async def apelido(interaction: discord.Interaction, apelido: str | None = None):
        await interaction.response.defer(ephemeral=True)
        try:
            import romance
            if apelido is None:
                row = await asyncio.to_thread(romance.get_row, character, str(interaction.user.id))
                current = str(row.get("nickname") or "")
                text = f"O apelido atual do casal é **{current}**." if current else "Vocês ainda não escolheram um apelido. Informe um para definir."
            else:
                value = "" if apelido.strip().casefold() in {"remover", "limpar", "apagar"} else apelido
                _, text = await asyncio.to_thread(romance.set_nickname, character, str(interaction.user.id), value)
        except Exception as error:
            print(f"[SLASH] apelido {character}: {type(error).__name__}")
            text = "Não consegui atualizar o apelido agora."
        await ui.enviar(interaction.followup.send, character, "apelido", text, interaction=interaction, ephemeral=True)

    async def surpresa(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        ok = False
        try:
            import romance
            import romance_media
            ai_fn = _romance_ai_fn()
            text, ok = await asyncio.to_thread(
                romance.trigger_surprise,
                character,
                str(interaction.user.id),
                user_name=_display(interaction.user),
                ai_generator=ai_fn,
                return_status=True,
            )
        except Exception as error:
            print(f"[SLASH] surpresa {character}: {type(error).__name__}: {str(error)[:200]}")
            text = "Não consegui preparar uma surpresa agora."
        print(f"[SLASH] surpresa {character}: ok={ok}, user={interaction.user.id}")
        if ok:
            embed, file = romance_media.build_romance_embed(
                character, "surpresa", text, footer=f"Para {_display(interaction.user)}"
            )
            kwargs = {"embed": embed, "ephemeral": False}
            if file is not None:
                kwargs["file"] = file
            print(f"[SLASH] surpresa {character}: enviando embed (com_arquivo={file is not None}).")
            await interaction.followup.send(**kwargs)
            return
        print(f"[SLASH] surpresa {character}: enviando apenas texto (ok=False).")
        await ui.enviar(interaction.followup.send, character, "surpresa", text, interaction=interaction, ephemeral=False)

    async def reconciliar(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            import romance
            text = await asyncio.to_thread(romance.start_reconciliation, character, str(interaction.user.id))
        except Exception as error:
            print(f"[SLASH] reconciliar {character}: {type(error).__name__}")
            text = "Não consegui iniciar essa conversa agora."
        await ui.enviar(interaction.followup.send, character, "reconciliar", text, interaction=interaction, ephemeral=True)

    async def preferencias_casal(interaction: discord.Interaction, preferencia: str | None = None):
        await interaction.response.defer(ephemeral=True)
        try:
            import romance
            if preferencia:
                _, text = await asyncio.to_thread(romance.set_preference, character, str(interaction.user.id), preferencia)
            else:
                text = await asyncio.to_thread(romance.preferences_text, character, str(interaction.user.id))
        except Exception as error:
            print(f"[SLASH] preferencias_casal {character}: {type(error).__name__}")
            text = "Não consegui consultar as preferências agora."
        await ui.enviar(interaction.followup.send, character, "preferencias_casal", text, interaction=interaction, ephemeral=True)

    async def primeiras_vezes(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            import romance
            text = await asyncio.to_thread(romance.album_text, character, str(interaction.user.id), firsts_only=True)
        except Exception as error:
            print(f"[SLASH] primeiras_vezes {character}: {type(error).__name__}")
            text = "Não consegui consultar as primeiras vezes agora."
        await ui.enviar(interaction.followup.send, character, "primeiras_vezes", text, interaction=interaction, ephemeral=True)

    async def tempo_juntos(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            import romance
            text = await asyncio.to_thread(romance.time_together_text, character, str(interaction.user.id))
        except Exception as error:
            print(f"[SLASH] tempo_juntos {character}: {type(error).__name__}")
            text = "Não consegui calcular o tempo de vocês agora."
        await ui.enviar(interaction.followup.send, character, "tempo_juntos", text, interaction=interaction, ephemeral=True)

    async def encontro(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        ok = False
        try:
            import romance
            import romance_media
            ai_fn = _romance_ai_fn()
            text, ok = await asyncio.to_thread(
                romance.create_date,
                character,
                str(interaction.user.id),
                _display(interaction.user),
                ai_generator=ai_fn,
                return_status=True,
            )
        except Exception as error:
            print(f"[SLASH] encontro {character}: {type(error).__name__}: {str(error)[:200]}")
            text = "Não consegui organizar o encontro agora."
        print(f"[SLASH] encontro {character}: ok={ok}, user={interaction.user.id}")
        if ok:
            embed, file = romance_media.build_romance_embed(
                character, "encontro", text, footer=f"Com {_display(interaction.user)}"
            )
            kwargs = {"embed": embed, "ephemeral": False}
            if file is not None:
                kwargs["file"] = file
            print(f"[SLASH] encontro {character}: enviando embed (com_arquivo={file is not None}).")
            await interaction.followup.send(**kwargs)
            return
        print(f"[SLASH] encontro {character}: enviando apenas texto (ok=False).")
        await ui.enviar(interaction.followup.send, character, "encontro", text, interaction=interaction, ephemeral=False)

    async def beijar(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        ok = False
        try:
            import romance
            import romance_media
            text, ok = await asyncio.to_thread(
                romance.create_kiss, character, str(interaction.user.id),
                _display(interaction.user), return_status=True,
            )
        except Exception as error:
            print(f"[SLASH] beijar {character}: {type(error).__name__}: {str(error)[:200]}")
            text = "Não consegui fazer isso agora."
        if ok:
            embed, file = romance_media.build_romance_embed(
                character, "beijar", text, footer=f"Com {_display(interaction.user)}"
            )
            kwargs = {"embed": embed, "ephemeral": False}
            if file is not None:
                kwargs["file"] = file
            await interaction.followup.send(**kwargs)
            return
        await ui.enviar(interaction.followup.send, character, "beijar", text, interaction=interaction, ephemeral=False)

    async def abracar(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        ok = False
        try:
            import romance
            import romance_media
            text, ok = await asyncio.to_thread(
                romance.create_hug, character, str(interaction.user.id),
                _display(interaction.user), return_status=True,
            )
        except Exception as error:
            print(f"[SLASH] abracar {character}: {type(error).__name__}: {str(error)[:200]}")
            text = "Não consegui fazer isso agora."
        if ok:
            embed, file = romance_media.build_romance_embed(
                character, "abracar", text, footer=f"Com {_display(interaction.user)}"
            )
            kwargs = {"embed": embed, "ephemeral": False}
            if file is not None:
                kwargs["file"] = file
            await interaction.followup.send(**kwargs)
            return
        await ui.enviar(interaction.followup.send, character, "abracar", text, interaction=interaction, ephemeral=False)

    if str(character).casefold() in {"rem", "ram", "echidna", "shaula"}:
        for removed in (
            "assuntos",
            "consequencias",
            "diario",
            "humor",
            "minhas_promessas",
            "timeline",
        ):
            callbacks.pop(removed, None)
        callbacks["namorar"] = namorar
        callbacks["terminar"] = terminar
        callbacks["status_namoro"] = status_namoro
        callbacks["album"] = album
        callbacks["apelido"] = apelido
        callbacks["surpresa"] = surpresa
        callbacks["surpreender"] = surpreender
        callbacks["reconciliar"] = reconciliar
        callbacks["primeiras_vezes"] = primeiras_vezes
        callbacks["tempo_juntos"] = tempo_juntos
        callbacks["encontro"] = encontro
        callbacks["beijar"] = beijar
        callbacks["abracar"] = abracar

    if str(character).casefold() in {"rem", "ram", "shaula"}:
        for removed in (
            "sem_mencoes",
            "resetar_conversa",
        ):
            callbacks.pop(removed, None)

    return callbacks


def _profile_text(character: str, user_id: str, memory_module) -> str:
    """Resumo do que a personagem lembra de alguém, para o /perfil."""
    relationship = memory_module.get_relationship(user_id) or {}
    memories = memory_module.get_emotional_memories_layered(character, user_id) or []
    threads = memory_module.get_open_threads(character, user_id, 5) or []
    consequences = memory_module.get_lasting_consequences(character, user_id, 5) or []
    user_memory = memory_module.get_user_memory(user_id) or ""

    lines = [
        f"Confiança `{relationship.get('trust_score', 50)}` · "
        f"Afinidade `{relationship.get('affinity_score', 50)}` · "
        f"Irritação `{relationship.get('irritation_score', 0)}` · "
        f"{relationship.get('interaction_count', 0)} interação(ões)"
    ]
    if user_memory:
        lines.append(f"\n**Memória pessoal:** {ui.cortar(user_memory, 300)}")
    if memories:
        lines.append("\n**Marcas emocionais:**")
        for row in memories[:5]:
            when = str(row.get("created_at") or "")[:10]
            lines.append(f"- {when} · {row.get('kind')} ({row.get('intensity')}): "
                         f"{ui.cortar(row.get('summary') or '', 120)}")
    if consequences:
        lines.append("\n**Consequências duradouras:**")
        for row in consequences[:5]:
            lines.append(f"- {ui.cortar(row.get('consequence') or '', 150)}")
    if threads:
        lines.append("\n**Assuntos em andamento:**")
        for row in threads[:5]:
            lines.append(f"- {ui.cortar(row.get('topic') or '', 140)}")
    if len(lines) == 1:
        lines.append("\n_Nada registrado sobre esta pessoa ainda._")
    return "\n".join(lines)


DESCRIPTIONS = {
    "diario": "Mostra o diário privado da personagem",
    "humor": "O que a personagem está fazendo agora",
    "relacionamento": "Mostra no canal seu vínculo com a personagem, atributos e memórias marcantes",
    "progresso": "[Dono] Ver o progresso de qualquer pessoa até o namoro",
    "admin_relacionamento": "[Dono] Abre o painel privado do vínculo de um membro com esta personagem",
    "consequencias": "O que ficou marcado na relação com você",
    "assuntos": "Assuntos que ficaram em aberto entre vocês",
    "timeline": "A história de vocês em ordem",
    "ranking": "Quem mais conversa com a personagem",
    "ranking_afinidade": "Quem tem maior afinidade com a personagem",
    "rem": "Alterna a conversa neste canal para a Rem (sem precisar marcar)",
    "ram": "Alterna a conversa neste canal para a Ram (sem precisar marcar)",
    "ambas": "Ativa conversa simultânea com Rem e Ram neste canal",
    "silencio": "Pausa ou reativa as respostas automáticas desta personagem neste canal",
    "aniversario": "Registra ou consulta o seu aniversário (DD/MM)",
    "presente": "Dá um presente à personagem",
    "carta": "A personagem escreve uma carta curta para você",
    "fofoca": "Ela comenta outro membro do servidor na frente de todos",
    "laboratorio": "Onde a Echidna está e o que ela estava fazendo",
    "experimento": "As perguntas que a Echidna fez e o que você respondeu",
    "observacoes": "O que a Echidna já concluiu sobre você",
    "conselho": "Escolha uma das outras bruxas para consultar",
    "conselho_todas": "As seis bruxas de uma vez sobre amor, medo, morte ou poder (sem IA)",
    "reler_carta": "Relê a última carta que ela escreveu para você",
    "questionar": "A Echidna faz uma pergunta de Re:Zero — e fica mais difícil",
    "satella": "Pergunte à Satella, a Bruxa da Inveja",
    "minerva": "Pergunte à Minerva, a Bruxa da Ira",
    "daphne": "Pergunte à Daphne, a Bruxa da Gula",
    "typhon": "Pergunte à Typhon, a Bruxa do Orgulho",
    "carmilla": "Pergunte à Carmilla, a Bruxa da Luxúria",
    "sekhmet": "Pergunte à Sekhmet, a Bruxa da Preguiça",
    "resetar_conversa": "Apaga o histórico recente, mantendo memórias permanentes e relação",
    "limpar_memoria": "Inicia a limpeza de tudo o que a personagem sabe sobre você",
    "confirmar_limpeza": "Confirma a limpeza iniciada (vale por 2 minutos)",
    "cancelar_limpeza": "Cancela uma limpeza aguardando confirmação",
    "sem_mencoes": "Impede que a personagem marque você para puxar conversa",
    "aceitar_mencoes": "Permite que a personagem volte a marcar você",
    "minhas_promessas": "Mostra as promessas que a personagem acompanha para você",
    "perfil": "Mostra o que a personagem lembra de um membro",
    "namorar": "Pede a personagem em namoro (ela aceita ou recusa)",
    "terminar": "Termina o namoro com a personagem",
    "status_namoro": "Como a personagem se sente em relação a você (só você vê)",
    "nosso_resumo": "Retrospectiva da história do casal",
    "album": "Mostra os momentos importantes do namoro",
    "apelido": "Consulta ou altera o apelido carinhoso do casal",
    "surpresa": "A personagem prepara uma surpresa romântica",
    "surpreender": "Você faz uma surpresa para a personagem",
    "reconciliar": "Abre espaço para resolver uma mágoa",
    "preferencias_casal": "Consulta ou registra preferências afetivas",
    "primeiras_vezes": "Mostra os primeiros marcos do relacionamento",
    "tempo_juntos": "Mostra o tempo de namoro e o próximo marco",
    "encontro": "Vive uma cena curta a dois e guarda a lembrança",
    "beijar": "Dá um beijo em quem você está namorando (com imagem)",
    "abracar": "Dá um abraço em quem você está namorando (com imagem)",
}


def register_character_commands(tree: discord.app_commands.CommandTree,
                                character: str, ctx: dict) -> None:
    """Registra os comandos disponíveis para uma personagem na árvore dela."""
    callbacks = _build_character_commands(character, ctx)
    label = _label(character)

    member_option = discord.app_commands.describe(
        membro="De quem ver (padrão: você)"
    )
    for name, callback in callbacks.items():
        description = DESCRIPTIONS[name]
        command = tree.command(name=name, description=description)(callback)
        if name == "perfil":
            member_option(callback)
        elif name == "progresso":
            discord.app_commands.describe(membro="De quem ver (padrão: você)")(callback)
        elif name == "admin_relacionamento":
            discord.app_commands.describe(
                membro="Membro cujo vínculo você deseja consultar"
            )(callback)

    discord.app_commands.describe(
        data="Seu aniversário, como 25/12 (deixe vazio para consultar)"
    )(callbacks["aniversario"])
    discord.app_commands.describe(
        item="O que você está dando"
    )(callbacks["presente"])
    discord.app_commands.describe(
        membro="Quem ela deve comentar"
    )(callbacks["fofoca"])
    if "conselho_todas" in callbacks:
        discord.app_commands.describe(
            tema="Amor, medo, morte ou poder. Sem tema, elas escolhem."
        )(callbacks["conselho_todas"])
    if "conselho" in callbacks:
        discord.app_commands.describe(
            pergunta="O que você quer perguntar (escolha a bruxa no menu)"
        )(callbacks["conselho"])
        for _bruxa in ("satella", "minerva", "daphne", "typhon", "carmilla", "sekhmet"):
            if _bruxa in callbacks:
                discord.app_commands.describe(
                    pergunta="O que você quer perguntar a ela"
                )(callbacks[_bruxa])

    if "carta" in callbacks:
        discord.app_commands.describe(
            tema="Do que a carta trata (opcional)"
        )(callbacks["carta"])
    if "surpreender" in callbacks:
        discord.app_commands.describe(
            gesto="O que você vai fazer para ela (opcional)"
        )(callbacks["surpreender"])
    if "apelido" in callbacks:
        discord.app_commands.describe(
            apelido="Novo apelido (omita para consultar; use 'remover' para apagar)"
        )(callbacks["apelido"])
    if "preferencias_casal" in callbacks:
        discord.app_commands.describe(
            preferencia="Como você prefere receber carinho (omita para consultar)"
        )(callbacks["preferencias_casal"])

    print(f"[SLASH] {len(callbacks)} comandos registrados para {label}.")


def register_admin_commands(tree: discord.app_commands.CommandTree, ctx: dict) -> None:
    """Comandos de administração: só quem está em ADMIN_USER_IDS."""

    def owner_only():
        """Restringe o comando a ADMIN_USER_IDS.

        A recusa acontece DENTRO do comando, não como `app_commands.check`:
        quando um check levanta CheckFailure, o discord.py deixa a interação
        sem resposta e o Discord mostra "O aplicativo não respondeu".
        """
        def decorator(func):
            @functools.wraps(func)
            async def wrapper(interaction: discord.Interaction, *args, **kwargs):
                if is_admin_user(interaction.user):
                    return await func(interaction, *args, **kwargs)
                if not interaction.response.is_done():
                    await interaction.response.send_message(
                        "Este comando é exclusivo do proprietário do bot.",
                        ephemeral=True,
                    )
                return None
            return wrapper
        return decorator

    @tree.command(name="admin_ajustar_relacao",
                  description="[Dono] Ajusta um dos seis atributos do relacionamento")
    @owner_only()
    @discord.app_commands.describe(
        personagem="Qual personagem",
        membro="De quem é a relação",
        atributo="O que ajustar",
        valor="Valor com sinal, como +15 ou -10",
    )
    @discord.app_commands.choices(
        personagem=[
            discord.app_commands.Choice(name="Rem", value="rem"),
            discord.app_commands.Choice(name="Ram", value="ram"),
            discord.app_commands.Choice(name="Echidna", value="echidna"),
            discord.app_commands.Choice(name="Shaula", value="shaula"),
        ],
        atributo=[
            discord.app_commands.Choice(name="Confiança", value="trust"),
            discord.app_commands.Choice(name="Afinidade", value="affinity"),
            discord.app_commands.Choice(name="Respeito", value="respect"),
            discord.app_commands.Choice(name="Intimidade", value="intimacy"),
            discord.app_commands.Choice(name="Irritação", value="irritation"),
            discord.app_commands.Choice(name="Admiração", value="admiration"),
        ],
    )
    async def admin_ajustar_relacao(interaction: discord.Interaction,
                                    personagem: discord.app_commands.Choice[str],
                                    membro: discord.Member,
                                    atributo: discord.app_commands.Choice[str],
                                    valor: int):
        await interaction.response.defer(ephemeral=True)
        memory = _memory_for(personagem.value, ctx)
        if memory is None:
            await interaction.followup.send(
                f"A {_label(personagem.value)} não está ativa.", ephemeral=True
            )
            return
        adjustment_fields = {
            "trust": ("trust_delta", "trust_score"),
            "affinity": ("affinity_delta", "affinity_score"),
            "respect": ("respect_delta", "respect_score"),
            "intimacy": ("intimacy_delta", "intimacy_score"),
            "irritation": ("irritation_delta", "irritation_score"),
            "admiration": ("admiration_delta", "admiration_score"),
        }
        delta_field, score_field = adjustment_fields[atributo.value]
        try:
            before_row = await asyncio.to_thread(memory.get_relationship, str(membro.id))
            before = int(before_row.get(score_field, 0) or 0)
            updated = await asyncio.to_thread(
                memory.update_relationship, str(membro.id), **{delta_field: int(valor)}
            )
            after = int(updated.get(score_field, before) or 0)
            text = (f"**{_label(personagem.value)}** → **{_display(membro)}**\n"
                    f"{atributo.name}: `{before}` → `{after}` ({after - before:+d})")
        except Exception as error:
            print(f"[SLASH] admin_ajustar_relacao: {type(error).__name__}")
            text = "Não consegui salvar o ajuste agora."
        await interaction.followup.send(text, ephemeral=True)

    @tree.command(name="admin_romance",
                  description="[Dono] Ver, proteger, ajustar ou terminar um namoro")
    @owner_only()
    @discord.app_commands.describe(
        personagem="Qual personagem",
        membro="Quem é o par dela",
        acao="O que fazer",
        valor="Só para Ajustar interesse: valor com sinal, como +10 ou -5",
    )
    @discord.app_commands.choices(
        personagem=[
            discord.app_commands.Choice(name="Rem", value="rem"),
            discord.app_commands.Choice(name="Ram", value="ram"),
            discord.app_commands.Choice(name="Echidna", value="echidna"),
            discord.app_commands.Choice(name="Shaula", value="shaula"),
        ],
        acao=[
            discord.app_commands.Choice(name="Ver", value="ver"),
            discord.app_commands.Choice(name="Proteger (nunca termina sozinho)", value="proteger"),
            discord.app_commands.Choice(name="Tirar a proteção", value="desproteger"),
            discord.app_commands.Choice(name="Terminar agora", value="terminar"),
            discord.app_commands.Choice(name="Ajustar interesse", value="interesse"),
        ],
    )
    async def admin_romance(interaction: discord.Interaction,
                            personagem: discord.app_commands.Choice[str],
                            membro: discord.Member,
                            acao: discord.app_commands.Choice[str],
                            valor: int = 0):
        await interaction.response.defer(ephemeral=True)
        import romance
        char, uid = personagem.value, str(membro.id)
        name = getattr(membro, "display_name", uid)
        who = f"**{_label(char)}** e **{_display(membro)}**"
        try:
            if acao.value == "ver":
                row = await asyncio.to_thread(romance.get_row, char, uid)
                text = (f"{who}\n"
                        f"Estado: `{row.get('status')}` | Protegido: `{bool(row.get('protected'))}`\n"
                        f"Interesse: `{row.get('interest')}` | Felicidade: `{row.get('happiness')}` "
                        f"| Estágio de aviso: `{row.get('warning_stage')}`")
            elif acao.value in {"proteger", "desproteger"}:
                flag = acao.value == "proteger"
                await asyncio.to_thread(romance.set_protected, char, uid, name, flag)
                text = (f"{who}: namoro **{'protegido' if flag else 'sem proteção'}**. "
                        "Nenhuma memória foi alterada.")
            elif acao.value == "terminar":
                _, ended = await asyncio.to_thread(
                    romance.end_relationship, char, uid, name, reason="dono")
                text = (f"{who}: namoro encerrado." if ended
                        else f"{who}: não havia namoro para encerrar.")
            else:
                row = await asyncio.to_thread(romance.adjust_interest, char, uid, name, int(valor))
                text = f"{who}: interesse agora em `{row.get('interest')}` ({int(valor):+d})."
        except Exception as error:
            print(f"[SLASH] admin_romance: {type(error).__name__}: {str(error)[:160]}")
            text = "Não consegui fazer isso agora. Nada foi alterado."
        await interaction.followup.send(ui.cortar(text, 1900), ephemeral=True)

    @tree.command(name="admin_painel",
                  description="[Dono] Abre o painel administrativo de memórias")
    @owner_only()
    async def admin_painel(interaction: discord.Interaction):
        # Responde primeiro: se a montagem do embed falhar, o Discord já tem
        # uma resposta e o usuário recebe o aviso pelo followup.
        await interaction.response.defer(ephemeral=True)
        try:
            from admin_memory_panel import create_admin_memory_panel
            embed, view = create_admin_memory_panel(
                interaction.user.id, ctx["memory_ram"], interaction.user
            )
            await interaction.followup.send(embed=embed, view=view, ephemeral=True)
        except Exception as error:
            print(f"[SLASH] admin_painel: {type(error).__name__}: {str(error)[:250]}")
            await interaction.followup.send(
                f"Não consegui abrir o painel agora (`{type(error).__name__}`).",
                ephemeral=True,
            )

    @tree.command(name="admin_esquecer_membro",
                  description="[Dono] Apaga tudo o que as personagens sabem de um membro")
    @owner_only()
    async def admin_esquecer_membro(interaction: discord.Interaction,
                                    membro: discord.Member,
                                    confirmar: bool):
        if not confirmar:
            await interaction.response.send_message(
                "Nada foi apagado. Rode de novo com `confirmar: True` se for isso mesmo.",
                ephemeral=True,
            )
            return
        await interaction.response.defer(ephemeral=True)
        erased = []
        for key, memory in (("rem", ctx.get("memory")), ("ram", ctx.get("memory_ram")),
                            ("beatrice", ctx.get("memory_beatrice")),
                            ("echidna", ctx.get("memory_echidna")),
                            ("shaula", ctx.get("memory_shaula"))):
            if memory is None:
                continue
            try:
                await asyncio.to_thread(memory.clear_user_data, str(membro.id))
                erased.append(_label(key))
            except Exception as error:
                print(f"[SLASH] esquecer {key}: {type(error).__name__}")
                continue
            try:
                import romance
                await asyncio.to_thread(romance.clear_user_romance_data, key, str(membro.id))
                if ctx.get("promises") is not None:
                    await asyncio.to_thread(
                        ctx["promises"].clear_user_promises, key, str(membro.id))
            except Exception as error:
                print(f"[SLASH] esquecer extras {key}: {type(error).__name__}")
        if ctx.get("clear_shared_user_contributions") is not None:
            try:
                await asyncio.to_thread(
                    ctx["clear_shared_user_contributions"], str(membro.id))
            except Exception as error:
                print(f"[SLASH] esquecer compartilhado: {type(error).__name__}")
        await interaction.followup.send(
            f"Apagado o que {', '.join(erased) or 'nenhuma personagem'} sabia sobre "
            f"**{_display(membro)}**.",
            ephemeral=True,
        )

    @tree.command(name="admin_status",
                  description="[Dono] Latência, cache e contagem de memórias")
    @owner_only()
    async def admin_status(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        lines = [f"**Latência:** `{round(interaction.client.latency * 1000)} ms`"]
        try:
            from context_cache import context_cache
            stats = context_cache.stats()
            lines.append(f"**Cache:** `{stats['hits']}` acertos / `{stats['misses']}` erros "
                         f"(`{stats['size']}` entradas)")
        except Exception:
            pass
        for key, memory in (("Rem", ctx.get("memory")), ("Ram", ctx.get("memory_ram")),
                            ("Echidna", ctx.get("memory_echidna")),
                            ("Shaula", ctx.get("memory_shaula"))):
            if memory is None:
                continue
            try:
                count = await asyncio.to_thread(memory.count_rows)
                lines.append(f"**{key}:** `{count}` linhas de memória")
            except Exception:
                lines.append(f"**{key}:** indisponível")
        await interaction.followup.send("\n".join(lines), ephemeral=True)


# ---------------------------------------------------------------------------
# Provações da Echidna e títulos
# ---------------------------------------------------------------------------
#
# O sistema inteiro mora em módulos próprios:
#   provas_conteudo.py   o texto das nove etapas (enigma, resposta, dicas)
#   provas_dialogo.py    a voz da Echidna
#   provas_validacao.py  certo/errado
#   provas_memoria.py    persistência (Supabase)
#   provas_engine.py     o fluxo (resposta -> progresso -> próxima etapa)
#   provas_view.py       botões, modal e embeds
#   provas_acesso.py     quem pode usar (hoje: só o proprietário)
#   titulos.py           o título equipado, compartilhado pelos bots
#
# Aqui ficam só os comandos: /provacoes, /titulos e /provas_admin.

def _provas_deps():
    """Importa os módulos das provações sob demanda.

    Fica dentro da função para que importar `slash_commands` não arraste o
    Supabase (os testes dos comandos não precisam dele).
    """
    import provas_acesso
    import provas_conteudo
    import provas_dialogo
    import provas_engine
    import provas_memoria
    import provas_view
    import titulos
    return {
        "acesso": provas_acesso,
        "conteudo": provas_conteudo,
        "dialogo": provas_dialogo,
        "motor": provas_engine,
        "memoria": provas_memoria,
        "view": provas_view,
        "titulos": titulos,
    }


def register_trial_commands(tree: discord.app_commands.CommandTree, ctx: dict) -> None:
    """Registra /provacoes, /titulos e /provas_admin.

    Fica na árvore da Echidna porque é ela quem conduz as provações. O
    `/titulos` é o único público — e mesmo ele só funciona para quem pode
    usar o sistema enquanto ele estiver em modo exclusivo.
    """

    @tree.command(name="provacoes",
                  description="As três provações da Echidna: passado, presente e futuro")
    async def provacoes(interaction: discord.Interaction):
        deps = _provas_deps()
        if not await deps["acesso"].guard(interaction):
            return

        await interaction.response.defer(ephemeral=False)
        uid = str(interaction.user.id)
        in_dm = isinstance(interaction.channel, discord.DMChannel)
        try:
            estado = await asyncio.to_thread(deps["motor"].state, uid)
            if estado.get("kind") == "concluido":
                if in_dm:
                    await ui.enviar(interaction.followup.send, "echidna", "provacoes", deps["dialogo"].ALREADY_DONE, interaction=interaction, ephemeral=False)
                else:
                    await ui.enviar(interaction.followup.send, "echidna", "provacoes", f"{interaction.user.mention} já concluiu todas as Provações da Echidna. "
                        "O título conquistado está disponível em `/titulos`.", interaction=interaction, ephemeral=False)
                return

            iniciou_agora = estado.get("kind") == "novo"
            if iniciou_agora:
                resultado = await asyncio.to_thread(deps["motor"].start, uid)
            else:
                resultado = await asyncio.to_thread(deps["motor"].resume, uid)

            texto = ui.cortar(resultado.get("text") or "", 1900)
            if in_dm:
                await deps["view"].send_stage_prompt(
                    functools.partial(interaction.followup.send, ephemeral=False),
                    uid,
                    intro_text=texto,
                )
                return

            try:
                await deps["view"].send_stage_prompt(
                    interaction.user.send,
                    uid,
                    intro_text=texto,
                )
            except discord.Forbidden:
                await ui.enviar(interaction.followup.send, "echidna", "provacoes", f"{interaction.user.mention}, não consegui enviar mensagem no seu privado (PV). "
                    "Habilite mensagens diretas de membros do servidor e execute `/provacoes` novamente.", interaction=interaction, ephemeral=True)
                return

            aviso = (
                f"{interaction.user.mention} iniciou as Provações da Echidna. "
                "Os enigmas foram enviados no seu privado."
                if iniciou_agora
                else f"{interaction.user.mention} retomou a provação no seu privado."
            )
            await ui.enviar(interaction.followup.send, "echidna", "provacoes", aviso, interaction=interaction, ephemeral=False)
        except Exception as error:
            print(f"[PROVAÇÃO] /provacoes: {type(error).__name__}: {str(error)[:200]}")
            await ui.enviar(interaction.followup.send, "echidna", "provacoes", "O arquivo não abriu agora. Tente outra vez em um instante.", interaction=interaction, ephemeral=True)

    @tree.command(name="titulos",
                  description="Abre o painel interativo dos seus títulos")
    async def titulos_cmd(interaction: discord.Interaction):
        deps = _provas_deps()
        if not await deps["acesso"].guard(interaction):
            return

        await interaction.response.defer(ephemeral=False)
        uid = str(interaction.user.id)
        nome = _display(interaction.user)
        try:
            itens, cat = await asyncio.to_thread(
                deps["view"]._titles_data, uid
            )
            embed = deps["view"].titulos_panel_embed(
                uid,
                nome,
                modo="listar",
                lista_titulos=itens,
                catalogo=cat,
            )
            view = deps["view"].TitulosView(
                uid,
                nome,
                modo="listar",
                lista_titulos=itens,
                catalogo=cat,
            )
            await interaction.followup.send(
                embed=ui.vestir(embed, "echidna", interaction), view=view, ephemeral=False
            )
        except Exception as error:
            print(f"[TÍTULOS] /titulos: {type(error).__name__}: {str(error)[:200]}")
            await ui.enviar(interaction.followup.send, "echidna", "titulos", "Não consegui abrir os títulos agora.", interaction=interaction, ephemeral=True)

    # -----------------------------------------------------------------
    # Administração das provações
    # -----------------------------------------------------------------

    grupo = discord.app_commands.Group(
        name="provas_admin",
        description="[Dono] Manutenção do sistema de provações",
    )

    def _uid_de(entrada: str) -> str:
        """Aceita um ID ou uma menção <@123>."""
        bruto = str(entrada or "").strip()
        if bruto.startswith("<@") and bruto.endswith(">"):
            bruto = bruto.strip("<@!>")
        return bruto

    @grupo.command(name="consultar", description="[Dono] Progresso de um jogador")
    @discord.app_commands.describe(jogador="ID ou menção do jogador")
    async def provas_admin_consultar(interaction: discord.Interaction, jogador: str):
        deps = _provas_deps()
        if not await deps["acesso"].guard_admin(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        uid = _uid_de(jogador)
        try:
            texto = await asyncio.to_thread(deps["motor"].admin_consultar, uid)
            await interaction.followup.send(texto[:1900], ephemeral=True)
        except Exception as error:
            print(f"[PROVAÇÃO] admin consultar: {type(error).__name__}")
            await interaction.followup.send("Falha ao consultar.", ephemeral=True)

    @grupo.command(name="reiniciar", description="[Dono] Reinicia o progresso de um jogador")
    @discord.app_commands.describe(jogador="ID ou menção do jogador")
    async def provas_admin_reiniciar(interaction: discord.Interaction, jogador: str):
        deps = _provas_deps()
        if not await deps["acesso"].guard_admin(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        uid = _uid_de(jogador)

        # Reiniciar apaga progresso de verdade: exige confirmação.
        class _Confirmar(discord.ui.View):
            def __init__(self):
                super().__init__(timeout=120)
                self.dono = str(interaction.user.id)

            @discord.ui.button(label="Confirmar", style=discord.ButtonStyle.danger)
            async def confirmar(self, button_interaction: discord.Interaction,
                                button: discord.ui.Button):
                if str(button_interaction.user.id) != self.dono:
                    await button_interaction.response.send_message(
                        "Só quem pediu pode confirmar.", ephemeral=True
                    )
                    return
                await button_interaction.response.defer(ephemeral=True)
                try:
                    texto = await asyncio.to_thread(
                        deps["motor"].admin_reiniciar, uid
                    )
                except Exception as error:
                    print(f"[PROVAÇÃO] admin reiniciar: {type(error).__name__}")
                    texto = "Falha ao reiniciar."
                self.stop()
                await button_interaction.followup.send(texto, ephemeral=True)

            @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
            async def cancelar(self, button_interaction: discord.Interaction,
                               button: discord.ui.Button):
                if str(button_interaction.user.id) != self.dono:
                    return
                self.stop()
                await button_interaction.response.send_message(
                    "Cancelado. Nada foi apagado.", ephemeral=True
                )

        await interaction.followup.send(
            f"Isso apaga **todo** o progresso de `{uid}`: etapas, dicas, "
            "tentativas e títulos. Confirma?",
            view=_Confirmar(), ephemeral=True,
        )

    @grupo.command(name="concluir", description="[Dono] Marca a etapa atual como concluída")
    @discord.app_commands.describe(
        jogador="ID ou menção do jogador",
        etapa="Qual etapa (P1, P2, P3, PR1… F3)",
    )
    async def provas_admin_concluir(interaction: discord.Interaction,
                                    jogador: str, etapa: str):
        deps = _provas_deps()
        if not await deps["acesso"].guard_admin(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        uid = _uid_de(jogador)
        try:
            texto = await asyncio.to_thread(
                deps["motor"].admin_concluir, uid, etapa
            )
        except Exception as error:
            print(f"[PROVAÇÃO] admin concluir: {type(error).__name__}")
            texto = "Falha ao concluir."
        await interaction.followup.send(texto[:1900], ephemeral=True)

    @grupo.command(name="titulo", description="[Dono] Concede ou retira o título final")
    @discord.app_commands.describe(
        jogador="ID ou menção do jogador",
        acao="conceder ou retirar",
    )
    @discord.app_commands.choices(acao=[
        discord.app_commands.Choice(name="conceder", value="conceder"),
        discord.app_commands.Choice(name="retirar", value="retirar"),
    ])
    async def provas_admin_titulo(interaction: discord.Interaction,
                                  jogador: str, acao: str = "conceder"):
        deps = _provas_deps()
        if not await deps["acesso"].guard_admin(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        uid = _uid_de(jogador)
        try:
            texto = await asyncio.to_thread(
                deps["motor"].admin_titulo, uid, acao == "conceder"
            )
        except Exception as error:
            print(f"[PROVAÇÃO] admin titulo: {type(error).__name__}")
            texto = "Falha ao alterar o título."
        await interaction.followup.send(texto[:1900], ephemeral=True)

    @grupo.command(name="estatisticas", description="[Dono] Números gerais do sistema")
    async def provas_admin_estatisticas(interaction: discord.Interaction):
        deps = _provas_deps()
        if not await deps["acesso"].guard_admin(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        try:
            texto = await asyncio.to_thread(deps["motor"].admin_estatisticas)
        except Exception as error:
            print(f"[PROVAÇÃO] admin estatisticas: {type(error).__name__}")
            texto = "Falha ao ler as estatísticas."
        await interaction.followup.send(texto[:1900], ephemeral=True)

    tree.add_command(grupo)
    print("[SLASH] provacoes, titulos e provas_admin registrados.")
