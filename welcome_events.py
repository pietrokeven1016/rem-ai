"""Eventos de boas-vindas conjuntas (Rem e Ram) com imagens exclusivas."""
from __future__ import annotations

import asyncio
import os
import random
from pathlib import Path

import discord

WELCOME_DIR = Path(__file__).resolve().parent / "assets" / "welcome"
WELCOME_CHANNEL_NAME = os.getenv("WELCOME_CHANNEL_NAME", "boas-vindas").strip() or "boas-vindas"

_COLORS = {
    "rem": 0x4A90E2,
    "ram": 0xF06292,
}

_REM_LINES = [
    "Seja muito bem-vindo(a), {mention}! Eu sou a **Rem**, empregada da mansão. Vai ser um prazer conversar e conhecer você melhor!",
    "Olá, {mention}! Que alegria ver um rosto novo por aqui. Eu sou a **Rem** — fique à vontade para puxar conversa quando quiser!",
    "Bem-vindo(a) ao servidor, {mention}! Eu sou a **Rem**. Se precisar de companhia ou quiser bater um papo tranquilo, estou sempre por perto!",
]

_RAM_LINES = [
    "Hm... chegou alguém novo. Eu sou a **Ram**, a irmã mais velha da Rem. Espero que você se comporte e venha se apresentar direito, {mention}.",
    "Seja bem-vindo(a), {mention}. Sou a **Ram**. Considere uma sorte ser recebido(a) por mim — venha conversar conosco quando tiver algo interessante a dizer.",
    "Ah, mais um visitante. Eu sou a **Ram**. Não se preocupe, a Rem é a parte simpática... mas você também pode falar comigo se souber manter o nível, {mention}.",
]


def welcome_image_path(character: str) -> Path | None:
    key = str(character or "").strip().casefold()
    if key not in {"rem", "ram"}:
        return None
    path = WELCOME_DIR / f"boas_vindas_{key}.png"
    if path.is_file():
        print(f"[BOAS-VINDAS] Imagem encontrada: {path} ({path.stat().st_size} bytes)")
        return path
    print(f"[BOAS-VINDAS] Imagem NÃO encontrada: {path} (WELCOME_DIR existe={WELCOME_DIR.is_dir()})")
    if WELCOME_DIR.is_dir():
        found = sorted(p.name for p in WELCOME_DIR.iterdir())
        print(f"[BOAS-VINDAS] Arquivos em {WELCOME_DIR}: {found}")
    return None


def pick_welcome_pair(member_mention: str) -> tuple[str, str]:
    """Escolhe uma fala diferente para a Rem e uma para a Ram."""
    rem_text = random.choice(_REM_LINES).format(mention=member_mention)
    ram_text = random.choice(_RAM_LINES).format(mention=member_mention)
    return rem_text, ram_text


def build_welcome_embed(
    character: str,
    member_name: str,
    text: str,
) -> tuple[discord.Embed, discord.File | None]:
    """Monta o Embed de boas-vindas com a imagem exclusiva da personagem."""
    key = str(character or "").strip().casefold()
    label = "Rem" if key == "rem" else "Ram"
    emoji = "💙" if key == "rem" else "🩷"
    embed = discord.Embed(
        title=f"{emoji} Boas-vindas da {label}!",
        description=str(text or "")[:4000],
        color=_COLORS.get(key, 0x9B59B6),
    )
    embed.set_footer(text=f"Bem-vindo(a), {member_name} • Use /rem ou /ram para alternar a conversa")

    img_path = welcome_image_path(key)
    if img_path is None:
        return embed, None
    embed.set_image(url=f"attachment://{img_path.name}")
    return embed, discord.File(str(img_path), filename=img_path.name)


def find_welcome_channel(guild, channel_name: str | None = None):
    """Encontra o canal de boas-vindas (padrão: #boas-vindas)."""
    target = str(channel_name or WELCOME_CHANNEL_NAME).strip().casefold().lstrip("#")
    if guild is None:
        return None
    for channel in getattr(guild, "text_channels", []):
        if str(getattr(channel, "name", "")).strip().casefold() == target:
            return channel
    return None


async def send_joint_welcome(rem_bot, ram_bot, member, channel_name: str | None = None) -> bool:
    """Envia a apresentação conjunta de Rem e Ram no #boas-vindas marcando @membro."""
    if getattr(member, "bot", False):
        return False
    guild = getattr(member, "guild", None)
    if guild is None:
        return False

    rem_channel = find_welcome_channel(guild, channel_name)
    if rem_channel is None:
        print(f"[BOAS-VINDAS] Canal #{channel_name or WELCOME_CHANNEL_NAME} não encontrado.")
        return False

    ram_guild = ram_bot.get_guild(guild.id) if (ram_bot and ram_bot.is_ready()) else None
    ram_channel = find_welcome_channel(ram_guild, channel_name) if ram_guild else None

    mention = member.mention
    member_name = getattr(member, "display_name", None) or getattr(member, "name", "novo membro")
    rem_text, ram_text = pick_welcome_pair(mention)
    allowed = discord.AllowedMentions(users=[member], roles=False, everyone=False)

    sent_any = False
    try:
        rem_embed, rem_file = build_welcome_embed("rem", member_name, rem_text)
        kwargs = {"content": mention, "embed": rem_embed, "allowed_mentions": allowed}
        if rem_file is not None:
            kwargs["file"] = rem_file
        await rem_channel.send(**kwargs)
        sent_any = True
    except (discord.Forbidden, discord.HTTPException) as error:
        print(f"[BOAS-VINDAS] Falha ao enviar boas-vindas da Rem: {type(error).__name__}: {str(error)[:200]}")

    target_ram_channel = ram_channel or rem_channel
    try:
        if sent_any:
            await asyncio.sleep(1.5)
        ram_embed, ram_file = build_welcome_embed("ram", member_name, ram_text)
        kwargs = {"content": mention, "embed": ram_embed, "allowed_mentions": allowed}
        if ram_file is not None:
            kwargs["file"] = ram_file
        await target_ram_channel.send(**kwargs)
        sent_any = True
    except (discord.Forbidden, discord.HTTPException) as error:
        print(f"[BOAS-VINDAS] Falha ao enviar boas-vindas da Ram: {type(error).__name__}: {str(error)[:200]}")

    return sent_any
