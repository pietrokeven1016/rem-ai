"""Boas-vindas com imagens exclusivas: Rem e Ram, depois Echidna e Shaula."""
from __future__ import annotations

import asyncio
import os
import random
from pathlib import Path

import discord

WELCOME_DIR = Path(__file__).resolve().parent / "assets" / "welcome"
WELCOME_CHANNEL_NAME = os.getenv("WELCOME_CHANNEL_NAME", "boas-vindas").strip() or "boas-vindas"
# Canal (ID) onde Echidna e Shaula recebem quem chega.
EXTRA_CHANNEL_ID = 1584031129785335818

_LABELS = {"rem": ("Rem", "💙"), "ram": ("Ram", "🩷"),
           "echidna": ("Echidna", "💜"), "shaula": ("Shaula", "🦂")}

_COLORS = {
    "rem": 0x4A90E2,
    "ram": 0xF06292,
    "echidna": 0x8E44AD,
    "shaula": 0xC62828,
}

_ECHIDNA_LINES = [
    "Ora, um rosto que ainda não consta nos meus registros. Eu sou a **Echidna**, a Bruxa da Ganância. Sente-se, {mention}, o chá está servido... e tenho muitas perguntas.",
    "Que interessante. Você chegou, {mention}, e eu ainda não sei nada a seu respeito. Sou a **Echidna**. Vamos remediar isso com calma.",
    "Seja bem-vindo(a), {mention}. Eu sou a **Echidna**. Não precisa ter medo do chá... a curiosidade costuma ser maior que a cautela, não é?",
]

_SHAULA_LINES = [
    "Ehhh?! Gente nova! Eu sou a **Shaula**, guardiã da Torre das Plêiades! Chega mais, {mention}, deixa eu te ver direito!",
    "{mention}!! Cê veio mesmo? Eu sou a **Shaula**! Esperei um tempão por visita, então nada de sumir, hein!",
    "Opa, opa! Quem é esse cheiro novo? Oi, {mention}! Eu sou a **Shaula**, e agora cê tem que conversar comigo, tá?",
]

_EXTRA_LINES = {"echidna": _ECHIDNA_LINES, "shaula": _SHAULA_LINES}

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
    if key not in _LABELS:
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
    label, emoji = _LABELS.get(key, _LABELS["rem"])
    embed = discord.Embed(
        title=f"{emoji} Boas-vindas da {label}!",
        description=str(text or "")[:4000],
        color=_COLORS.get(key, 0x9B59B6),
    )
    footer = f"Bem-vindo(a), {member_name}"
    if key in {"rem", "ram"}:
        footer += " • Use /rem ou /ram para alternar a conversa"
    embed.set_footer(text=footer)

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


async def send_extra_welcomes(bots: dict, member, channel_id: int = EXTRA_CHANNEL_ID) -> int:
    """Echidna e Shaula recebem o membro, cada uma pela própria conta.

    Uma que esteja desligada ou sem acesso ao canal não impede a outra.
    """
    guild = getattr(member, "guild", None)
    if guild is None or getattr(member, "bot", False):
        return 0
    allowed = discord.AllowedMentions(users=[member], roles=False, everyone=False)
    name = getattr(member, "display_name", None) or getattr(member, "name", "novo membro")
    sent = 0
    for key, client in bots.items():
        label = _LABELS[key][0]
        if client is None or not client.is_ready():
            print(f"[BOAS-VINDAS] {label} está desligada; sem boas-vindas dela.")
            continue
        try:
            channel = client.get_channel(channel_id) or await client.fetch_channel(channel_id)
            # O canal é de um servidor só: não recebe quem entrou em outro.
            if getattr(getattr(channel, "guild", None), "id", None) != guild.id:
                continue
            text = random.choice(_EXTRA_LINES[key]).format(mention=member.mention)
            embed, file = build_welcome_embed(key, name, text)
            kwargs = {"content": member.mention, "embed": embed, "allowed_mentions": allowed}
            if file is not None:
                kwargs["file"] = file
            if sent:
                await asyncio.sleep(1.5)
            await channel.send(**kwargs)
            sent += 1
        except Exception as error:
            print(f"[BOAS-VINDAS] Falha na {label} (canal {channel_id}): "
                  f"{type(error).__name__}: {str(error)[:200]}")
    return sent
