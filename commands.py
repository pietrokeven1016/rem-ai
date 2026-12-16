"""Comandos administrativos e de consulta pessoal, fora do núcleo dos bots."""
from __future__ import annotations

import os
import re
import discord


def _target_user_id(message, argument: str = ""):
    mentions = list(getattr(message, "mentions", []) or [])
    for member in mentions:
        if not getattr(member, "bot", False):
            return str(member.id), str(getattr(member, "display_name", member.name))
    match = re.search(r"\b(\d{15,22})\b", argument or "")
    if match:
        return match.group(1), match.group(1)
    return str(message.author.id), str(message.author.display_name)


# Somente este ID pode alterar relacionamentos manualmente.
RELATIONSHIP_ADMIN_ID = "928304614594449459"

_RELATIONSHIP_FIELDS = {
    "confianca": ("trust_score", "trust_delta", "Confiança"),
    "afinidade": ("affinity_score", "affinity_delta", "Afinidade"),
    "irritacao": ("irritation_score", "irritation_delta", "Irritação"),
    "irritação": ("irritation_score", "irritation_delta", "Irritação"),
}


async def _handle_relationship_adjustment(message, content, rem_memory, ram_memory):
    """Aplica um delta em uma relação, com autorização estrita por ID."""
    if not re.match(r"^!admin_relacoes\s+ajustar(?:\s|$)", content, re.IGNORECASE):
        return False

    if str(getattr(message.author, "id", "")) != RELATIONSHIP_ADMIN_ID:
        await message.reply(
            "Você não tem permissão para alterar relacionamentos. Este comando é exclusivo do proprietário.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        print(f"[ADMIN RELAÇÕES] Tentativa não autorizada por {getattr(message.author, 'id', 'desconhecido')}.")
        return True

    pattern = re.compile(
        r"^!admin_relacoes\s+ajustar\s+(<@!?\d{15,22}>|\d{15,22}|eu|self)\s+"
        r"(rem|ram)\s+(confianca|confiança|afinidade|irritacao|irritação)\s+([+-]\d{1,3})$",
        re.IGNORECASE,
    )
    match = pattern.fullmatch(content)
    if not match:
        await message.reply(
            "Uso: `!admin_relacoes ajustar @membro rem confianca +20`\n"
            "Personagem: `rem` ou `ram`. Atributo: `confianca`, `afinidade` ou `irritacao`. "
            "Use um valor com sinal, como `+15` ou `-10`. Também pode usar `eu` no lugar do membro.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        return True

    target_token, character, metric, delta_text = match.groups()
    if target_token.casefold() in {"eu", "self"}:
        target_id = str(message.author.id)
        target_name = str(getattr(message.author, "display_name", "Você"))
    else:
        mention_match = re.fullmatch(r"<@!?(\d{15,22})>", target_token)
        target_id = mention_match.group(1) if mention_match else target_token
        mentioned_member = next(
            (member for member in (getattr(message, "mentions", []) or [])
             if str(getattr(member, "id", "")) == target_id),
            None,
        )
        target_name = str(
            getattr(mentioned_member, "display_name", target_id)
        )

    delta = int(delta_text)
    if delta == 0:
        await message.reply("O ajuste precisa ser diferente de zero.", mention_author=False)
        return True

    field, delta_field, label = _RELATIONSHIP_FIELDS[metric.casefold()]
    memory_module = rem_memory if character.casefold() == "rem" else ram_memory
    try:
        current = await __import__("asyncio").to_thread(memory_module.get_relationship, target_id)
        before = int(current.get(field, 50 if field != "irritation_score" else 0))
        # O armazenamento central aplica o limite de 0 a 100 e persiste no Supabase.
        updated = await __import__("asyncio").to_thread(
            memory_module.update_relationship,
            target_id,
            **{delta_field: delta},
        )
        after = int(updated.get(field, before))
        await message.reply(
            f"**Relacionamento atualizado**\n"
            f"Personagem: **{character.title()}**\n"
            f"Membro: **{discord.utils.escape_markdown(target_name)}** (`{target_id}`)\n"
            f"{label}: `{before}` → `{after}` ({after - before:+d})",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        print(
            f"[ADMIN RELAÇÕES] {message.author.id} ajustou {character}/{target_id}: "
            f"{field} {before}->{after}."
        )
    except Exception as error:
        print(f"[ADMIN RELAÇÕES] Falha ao ajustar: {type(error).__name__}: {str(error)[:200]}")
        await message.reply(
            "Não consegui salvar o ajuste no banco de dados. Verifique a conexão com o Supabase e tente novamente.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
    return True


async def handle_admin_relations_command(message, rem_memory, ram_memory):
    content = str(message.content or "").strip()
    if not content.lower().startswith("!admin_relacoes"):
        return False
    if await _handle_relationship_adjustment(message, content, rem_memory, ram_memory):
        return True
    argument = content[len("!admin_relacoes"):].strip()
    target_id, target_name = _target_user_id(message, argument)
    try:
        rem = await __import__("asyncio").to_thread(rem_memory.get_relationship, target_id)
        ram = await __import__("asyncio").to_thread(ram_memory.get_relationship, target_id)
        def fmt(label, row):
            return (
                f"**{label}**\n"
                f"Confiança: `{row.get('trust_score', 50)}` · "
                f"Afinidade: `{row.get('affinity_score', 50)}` · "
                f"Irritação: `{row.get('irritation_score', 0)}`\n"
                f"Interações: `{row.get('interaction_count', 0)}` · "
                f"Nome salvo: `{str(row.get('display_name') or target_name)[:60]}`"
            )
        text = f"**Relacionamentos de {discord.utils.escape_markdown(target_name)}** (`{target_id}`)\n\n{fmt('Rem', rem)}\n\n{fmt('Ram', ram)}"
        try:
            await message.author.send(text[:1900])
            await message.reply(
                "Enviei os relacionamentos por mensagem direta para proteger os dados dos membros.",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        except discord.Forbidden:
            await message.reply(
                "Não consegui enviar os dados por mensagem direta. Ative as DMs deste servidor e tente novamente; não vou exibir pontuações de relacionamento no canal público.",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        print(f"[RELACOES] Consulta realizada por {message.author.id}: alvo={target_id}.")
    except Exception as error:
        print("[ADMIN] Falha ao consultar relações:", type(error).__name__, str(error)[:200])
        await message.reply("Não consegui consultar os relacionamentos agora.", mention_author=False, allowed_mentions=discord.AllowedMentions.none())
    return True


async def handle_my_promises_command(message, character: str, promise_module):
    key = str(character or "rem").casefold()
    expected_command = "!ram_minhas_promessas" if key == "ram" else "!minhas_promessas"
    if str(message.content or "").strip().lower() != expected_command:
        return False
    try:
        rows = await __import__("asyncio").to_thread(
            promise_module.list_user_promises, character, message.author.id, 8
        )
        if not rows:
            text = "Não há promessas pendentes registradas para você."
        else:
            lines = []
            for row in rows:
                due = str(row.get("due_at") or "sem prazo")[:16].replace("T", " ")
                lines.append(f"• {str(row.get('promise_text') or '')[:170]} (prazo: {due}; estado: {row.get('status')})")
            text = "**Promessas que ainda acompanho:**\n" + "\n".join(lines)
        await message.reply(text[:1800], mention_author=False, allowed_mentions=discord.AllowedMentions.none())
    except Exception as error:
        print(f"[PROMESSA] Falha ao listar promessas de {character}: {type(error).__name__}: {str(error)[:160]}")
        await message.reply("Não consegui consultar suas promessas agora.", mention_author=False, allowed_mentions=discord.AllowedMentions.none())
    return True


async def handle_admin_memory_panel(message, memory_module):
    """Abre o painel privado de memórias, restrito ao proprietário."""
    content = str(getattr(message, "content", "") or "").strip()
    if content.casefold() != "/painel":
        return False

    if str(getattr(getattr(message, "author", None), "id", "")) != RELATIONSHIP_ADMIN_ID:
        await message.reply(
            "Você não tem permissão para abrir o painel administrativo.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        print(f"[ADMIN MEMÓRIAS] Tentativa não autorizada por {getattr(message.author, 'id', 'desconhecido')}.")
        return True

    try:
        from admin_memory_panel import send_admin_memory_panel
        await send_admin_memory_panel(message, memory_module)
        print(f"[ADMIN MEMÓRIAS] Painel aberto por {message.author.id}.")
    except Exception as error:
        print(f"[ADMIN MEMÓRIAS] Falha ao abrir painel: {type(error).__name__}: {str(error)[:250]}")
        await message.reply(
            "Não consegui abrir o painel. Verifique se a versão instalada do discord.py é 2.7.1 e tente novamente.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
    return True
