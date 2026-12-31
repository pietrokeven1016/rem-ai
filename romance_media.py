"""Mídia e embeds exclusivos para encontros e surpresas de Rem e Ram."""
from __future__ import annotations

from pathlib import Path
import discord

ASSETS_DIR = Path(__file__).resolve().parent / "assets" / "romance"

_COLORS = {
    "rem": 0x4A90E2,
    "ram": 0xF06292,
    "shaula": 0xC62828,
    "echidna": 0x8E44AD,
}

_TITLES = {
    ("rem", "encontro"): "💙 Encontro com a Rem",
    ("shaula", "encontro"): "🦂 Encontro com a Shaula",
    ("shaula", "surpresa"): "🎁 Surpresa da Shaula",
    ("shaula", "beijar"): "🦂 Beijo com a Shaula",
    ("shaula", "abracar"): "🦂 Abraço com a Shaula",
    ("ram", "encontro"): "🩷 Encontro com a Ram",
    ("echidna", "encontro"): "💜 Encontro com a Echidna",
    ("rem", "surpresa"): "🎁 Surpresa da Rem",
    ("ram", "surpresa"): "🎁 Surpresa da Ram",
    ("echidna", "surpresa"): "🎁 Surpresa da Echidna",
    ("rem", "beijar"): "💙 Beijo com a Rem",
    ("ram", "beijar"): "🩷 Beijo com a Ram",
    ("echidna", "beijar"): "💜 Beijo com a Echidna",
    ("rem", "abracar"): "💙 Abraço com a Rem",
    ("ram", "abracar"): "🩷 Abraço com a Ram",
    ("echidna", "abracar"): "💜 Abraço com a Echidna",
}


def image_path_for(character: str, kind: str) -> Path | None:
    """Retorna o caminho da imagem local para (personagem, tipo), se existir."""
    char = str(character or "").strip().casefold()
    action = str(kind or "").strip().casefold()
    if char not in {"rem", "ram", "echidna", "shaula"} or action not in {"encontro", "surpresa", "beijar", "abracar"}:
        print(f"[MEDIA] Combinação inválida: character={char!r}, kind={action!r}")
        return None
    candidates = [ASSETS_DIR / f"{action}_{char}{ext}" for ext in (".png", ".jpg", ".jpeg", ".webp")]
    path = next((p for p in candidates if p.is_file()), candidates[0])
    if path.is_file():
        print(f"[MEDIA] Imagem encontrada: {path} ({path.stat().st_size} bytes)")
        return path
    print(f"[MEDIA] Imagem NÃO encontrada: {path} (ASSETS_DIR existe={ASSETS_DIR.is_dir()})")
    if ASSETS_DIR.is_dir():
        found = sorted(p.name for p in ASSETS_DIR.iterdir())
        print(f"[MEDIA] Arquivos em {ASSETS_DIR}: {found}")
    return None


def build_romance_embed(
    character: str,
    kind: str,
    description: str,
    *,
    footer: str = "",
) -> tuple[discord.Embed, discord.File | None]:
    """Monta um Embed temático com a imagem exclusiva anexada, se disponível."""
    char = str(character or "").strip().casefold()
    action = str(kind or "").strip().casefold()
    color = _COLORS.get(char, 0x9B59B6)
    title = _TITLES.get((char, action), f"{char.title()} — {action.title()}")
    embed = discord.Embed(
        title=title,
        description=str(description or "")[:4000],
        color=color,
    )
    if footer:
        embed.set_footer(text=footer[:2048])

    img_path = image_path_for(char, action)
    if img_path is None:
        print(f"[MEDIA] Embed {char}/{action} montado SEM imagem.")
        return embed, None

    attachment_name = img_path.name
    embed.set_image(url=f"attachment://{attachment_name}")
    print(f"[MEDIA] Embed {char}/{action} montado COM imagem: {attachment_name}")
    return embed, discord.File(str(img_path), filename=attachment_name)


_MILESTONE_ICONS = {
    "inicio_namoro": "💞",
    "encontro": "💙",
    "primeiro_encontro": "✨",
    "surpresa": "🎁",
    "beijo": "💋",
    "abraco": "🤗",
    "presente": "🎀",
    "carta": "💌",
    "primeira_carta": "💌",
    "apelido": "🏷️",
    "aniversario": "🎉",
}


def build_album_cards(
    character: str,
    memories: list[dict],
    *,
    max_cards: int = 8,
) -> tuple[list[discord.Embed], list[discord.File]]:
    """Transforma cada marco do casal em um cartão visual (Embed) com imagem, data, título e descrição."""
    char = str(character or "").strip().casefold()
    color = _COLORS.get(char, 0x9B59B6)
    label = {"rem": "Rem", "ram": "Ram", "echidna": "Echidna", "shaula": "Shaula"}.get(char, char.title())
    embeds: list[discord.Embed] = []
    files: list[discord.File] = []
    attached_kinds: set[str] = set()

    for memory in (memories or [])[: max(1, min(int(max_cards), 10))]:
        kind = str(memory.get("kind") or "momento").strip().casefold()
        icon = _MILESTONE_ICONS.get(kind, "📖")
        raw_title = str(memory.get("title") or "Marco do casal").strip()[:200]
        description = str(
            memory.get("context")
            or memory.get("content")
            or memory.get("summary")
            or ""
        ).strip()[:1000]
        raw_date = str(
            memory.get("created_at")
            or memory.get("occurred_at")
            or memory.get("happened_at")
            or ""
        )[:10]
        date_text = raw_date
        if len(raw_date) == 10 and raw_date[4] == "-" and raw_date[7] == "-":
            y, m, d = raw_date.split("-")
            date_text = f"{d}/{m}/{y}"

        embed = discord.Embed(
            title=f"{icon} {raw_title}",
            description=description or "_Sem detalhes adicionais._",
            color=color,
        )
        embed.set_footer(text=f"Álbum com a {label}" + (f" • {date_text}" if date_text else ""))

        media_kind = None
        if kind in {"encontro", "primeiro_encontro"}:
            media_kind = "encontro"
        elif kind == "surpresa":
            media_kind = "surpresa"
        elif kind == "beijo":
            media_kind = "beijar"
        elif kind == "abraco":
            media_kind = "abracar"

        if media_kind and media_kind not in attached_kinds:
            img_path = image_path_for(char, media_kind)
            if img_path is not None:
                files.append(discord.File(str(img_path), filename=img_path.name))
                attached_kinds.add(media_kind)
                embed.set_image(url=f"attachment://{img_path.name}")

        embeds.append(embed)

    return embeds, files
