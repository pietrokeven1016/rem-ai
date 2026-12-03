"""Comandos administrativos e de consulta pessoal, fora do núcleo dos bots."""
from __future__ import annotations

import os
import re
import discord


def _configured_admin_ids():
    raw = os.getenv("ADMIN_USER_IDS", "")
    return {part.strip() for part in raw.split(",") if part.strip().isdigit()}


def _is_admin(message):
    user_id = str(getattr(getattr(message, "author", None), "id", ""))
    configured = _configured_admin_ids()
    if configured:
        return user_id in configured
    permissions = getattr(message.author, "guild_permissions", None)
    return bool(permissions and getattr(permissions, "administrator", False))


def _target_user_id(message, argument: str = ""):
    mentions = list(getattr(message, "mentions", []) or [])
    for member in mentions:
        if not getattr(member, "bot", False):
            return str(member.id), str(getattr(member, "display_name", member.name))
    match = re.search(r"\b(\d{15,22})\b", argument or "")
    if match:
        return match.group(1), match.group(1)
    return str(message.author.id), str(message.author.display_name)


async def handle_admin_relations_command(message, rem_memory, ram_memory):
    content = str(message.content or "").strip()
    if not content.lower().startswith("!admin_relacoes"):
        return False
    if not _is_admin(message):
        await message.reply(
            "Esse comando é restrito à administração do servidor.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        print(f"[ADMIN] Tentativa não autorizada de !admin_relacoes por {message.author.id}.")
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
        print(f"[ADMIN] Relações consultadas por administrador: alvo={target_id}.")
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
