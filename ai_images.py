"""Geração rara e silenciosa de imagens de cena com IA (Cloudflare Workers AI).

Regras:
- Só dispara em momentos visualmente marcantes e com cooldown/limite diário.
- Nunca envia mensagem de erro ou código de erro para o Discord em conversas
  normais: falhas ou cota esgotada vão apenas para o log do FadeHost.
- O comando `/admin_testar_imagem` (somente dono) permite testar um contexto
  livre a qualquer momento.
"""
from __future__ import annotations

import asyncio
import base64
import io
import os
import random
import threading
import time
from datetime import date

import discord
import httpx

CLOUDFLARE_IMAGE_MODEL = os.getenv(
    "CLOUDFLARE_IMAGE_MODEL",
    "@cf/black-forest-labs/flux-1-schnell",
).strip()

_CHARACTER_DESCRIPTORS = {
    "rem": (
        "Rem from Re:Zero, anime style, short light sky-blue hair covering her right eye, "
        "large gentle bright blue eyes, white frilly maid headband with small pink ribbons "
        "and flower clip on the left side, classic black and white maid outfit, "
        "high quality anime illustration, detailed lighting, expressive face"
    ),
    "ram": (
        "Ram from Re:Zero, anime style, short pastel pink hair covering her left eye, "
        "sharp expressive pink-red eyes, white frilly maid headband with small light-blue ribbons "
        "on the right side, classic black and white maid outfit, "
        "high quality anime illustration, detailed lighting, expressive face"
    ),
}

_VISUAL_CUES = (
    "abraç", "abrac", "colar", "flor", "presente", "buqu", "anel", "corou", "corada",
    "vergonh", "sorri", "brav", "raiva", "tapa", "furios", "olhou feio", "irritad",
    "lágrim", "lagrim", "chor", "triste", "susto", "assust", "surpres", "chá", "cha ",
    "bolo", "biscoito", "estrel", "lua", "pôr do sol", "por do sol", "jardim", "neve",
    "chuva", "lanterna", "beij", "mão", "mao", "ombro", "cafuné", "cafune", "rir", "gargalh",
    "orgulhos", "batata-doce", "batata doce", "ciúm", "cium", "fofa", "linda",
)

_COLORS = {"rem": 0x4A90E2, "ram": 0xF06292}

_lock = threading.Lock()
_usage_day = ""
_daily_used = 0
_last_sent_by_char: dict[str, float] = {}


def _flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not str(raw).strip():
        return default
    return str(raw).strip().casefold() in {"1", "true", "sim", "yes", "on", "ligado"}


def _int_env(name: str, default: int, minimum: int = 0) -> int:
    raw = os.getenv(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        return default


def enabled() -> bool:
    return _flag("IMAGE_GEN_ENABLED", True)


def is_configured() -> bool:
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    return bool(token and account_id)


def _roll_day_locked(today: str | None = None) -> None:
    global _usage_day, _daily_used
    current = today or date.today().isoformat()
    if _usage_day != current:
        _usage_day = current
        _daily_used = 0


def daily_usage(today: str | None = None) -> tuple[int, int]:
    limit = _int_env("IMAGE_GEN_DAILY_LIMIT", 8, minimum=0)
    with _lock:
        _roll_day_locked(today)
        return _daily_used, limit


def _consume_quota(today: str | None = None) -> bool:
    global _daily_used
    limit = _int_env("IMAGE_GEN_DAILY_LIMIT", 8, minimum=0)
    with _lock:
        _roll_day_locked(today)
        if _daily_used >= limit:
            return False
        _daily_used += 1
        return True


def _cooldown_ready(character: str, now_ts: float | None = None) -> bool:
    cooldown = _int_env("IMAGE_GEN_COOLDOWN_SECONDS", 1800, minimum=0)
    now = time.monotonic() if now_ts is None else now_ts
    with _lock:
        last = _last_sent_by_char.get(character, 0.0)
        return last == 0.0 or (now - last) >= cooldown


def _mark_sent(character: str, now_ts: float | None = None) -> None:
    now = time.monotonic() if now_ts is None else now_ts
    with _lock:
        _last_sent_by_char[character] = now


def is_visually_striking_moment(user_message: str, assistant_reply: str) -> bool:
    """Identifica se a interação tem apelo visual claro para virar cena."""
    combined = f"{user_message or ''} {assistant_reply or ''}".casefold()
    hits = sum(1 for cue in _VISUAL_CUES if cue in combined)
    return hits >= 1


def should_trigger_rare_image(
    character: str,
    user_message: str,
    assistant_reply: str,
    *,
    rng: float | None = None,
    now_ts: float | None = None,
    today: str | None = None,
) -> bool:
    """Decide de forma conservadora (rara) se vale gerar uma imagem neste turno."""
    char = str(character or "").strip().casefold()
    if char not in _CHARACTER_DESCRIPTORS:
        return False
    if not enabled() or not is_configured():
        return False
    used, limit = daily_usage(today)
    if used >= limit:
        return False
    if not _cooldown_ready(char, now_ts):
        return False
    if not is_visually_striking_moment(user_message, assistant_reply):
        return False
    chance = float(os.getenv("IMAGE_GEN_CHANCE", "0.22") or "0.22")
    chance = max(0.0, min(1.0, chance))
    roll = random.random() if rng is None else rng
    return roll < chance


def build_image_prompt(character: str, context: str) -> str:
    """Monta um prompt detalhado preservando o visual canônico da personagem."""
    char = str(character or "").strip().casefold()
    descriptor = _CHARACTER_DESCRIPTORS.get(char, _CHARACTER_DESCRIPTORS["rem"])
    scene = str(context or "").strip()[:360]
    translated = _translate_scene_to_english(char, scene)
    return (
        f"{descriptor}. Scene: {translated}. "
        "Clean anime art style, vibrant colors, cinematic soft lighting, no text, no watermark, no speech bubbles."
    )


def _translate_scene_to_english(character: str, context: str) -> str:
    """Tenta resumir/traduzir o contexto para inglês usando a IA já configurada."""
    if not context:
        return "smiling softly in a bright Victorian mansion hallway"
    keys = ("GEMINI_API_KEY", "GROQ_API_KEY", "CLOUDFLARE_API_TOKEN", "OPENROUTER_API_KEY")
    if not any(os.getenv(k, "").strip() for k in keys):
        return context
    try:
        import providers
        name = "Rem" if character == "rem" else "Ram"
        system = (
            "Convert the Portuguese scene description into a short, vivid English image-generation "
            f"prompt focusing on {name}'s facial expression, pose, object, and background. "
            "Output ONLY the short English scene description (max 35 words). No quotes, no explanations."
        )
        result = providers.call_ai(
            system,
            context,
            temperature=0.4,
            max_output_tokens=80,
            feature="stories",
            difficulty="simple",
        )
        cleaned = str(result or "").strip().strip('"').strip()
        if cleaned:
            return cleaned[:320]
    except Exception as error:
        print(f"[IMAGEM-IA] Tradução de cena falhou (usando contexto direto): {type(error).__name__}")
    return context


def _extract_image_bytes(response: httpx.Response) -> bytes | None:
    content_type = str(response.headers.get("content-type", "")).casefold()
    if content_type.startswith("image/"):
        return response.content or None
    try:
        payload = response.json()
    except Exception:
        return None
    if isinstance(payload, dict):
        result = payload.get("result")
        b64 = ""
        if isinstance(result, dict):
            b64 = str(result.get("image") or "")
        elif isinstance(payload.get("image"), str):
            b64 = str(payload.get("image") or "")
        if b64:
            if "," in b64 and b64.lstrip().startswith("data:"):
                b64 = b64.split(",", 1)[1]
            try:
                return base64.b64decode(b64)
            except Exception:
                return None
    return None


def generate_scene_image(
    character: str,
    context: str,
    *,
    bypass_limits: bool = False,
    http_post=None,
) -> tuple[bytes | None, str]:
    """Gera a imagem via Cloudflare Workers AI.

    Retorna `(png_bytes, status_msg)`. Em caso de erro, nunca levanta exceção
    nem expõe erro no Discord — apenas registra no log.
    """
    char = str(character or "").strip().casefold()
    if char not in _CHARACTER_DESCRIPTORS:
        return None, "invalid_character"
    if not enabled() and not bypass_limits:
        return None, "disabled"

    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    if not token or not account_id:
        print("[IMAGEM-IA] CLOUDFLARE_API_TOKEN ou CLOUDFLARE_ACCOUNT_ID ausente.")
        return None, "not_configured"

    if not bypass_limits and not _consume_quota():
        used, limit = daily_usage()
        print(f"[IMAGEM-IA] Limite diário atingido ({used}/{limit}). Conversa segue normal.")
        return None, "quota_exceeded"

    prompt = build_image_prompt(char, context)
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{CLOUDFLARE_IMAGE_MODEL}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    if "flux" in CLOUDFLARE_IMAGE_MODEL.casefold():
        body = {"prompt": prompt, "steps": 4}
    else:
        body = {"prompt": prompt, "num_steps": 4}

    poster = http_post or httpx.post
    started = time.monotonic()
    try:
        print(f"[IMAGEM-IA] Gerando imagem para {char} (modelo={CLOUDFLARE_IMAGE_MODEL})...")
        resp = poster(url, headers=headers, json=body, timeout=45.0)
        elapsed = time.monotonic() - started
        if resp.status_code != 200:
            print(
                f"[IMAGEM-IA] Falha HTTP {resp.status_code} após {elapsed:.2f}s: "
                f"{str(getattr(resp, 'text', ''))[:240]}"
            )
            return None, f"http_{resp.status_code}"
        img_bytes = _extract_image_bytes(resp)
        if not img_bytes:
            print(f"[IMAGEM-IA] Resposta sem imagem após {elapsed:.2f}s.")
            return None, "empty_image"
        _mark_sent(char)
        print(f"[IMAGEM-IA] Imagem gerada para {char} ({len(img_bytes)} bytes, {elapsed:.2f}s).")
        return img_bytes, "ok"
    except Exception as error:
        elapsed = time.monotonic() - started
        print(f"[IMAGEM-IA] Erro ao gerar imagem ({elapsed:.2f}s): {type(error).__name__}: {str(error)[:200]}")
        return None, type(error).__name__


def build_scene_embed(
    character: str,
    image_bytes: bytes,
    caption: str = "",
) -> tuple[discord.Embed, discord.File]:
    char = str(character or "").strip().casefold()
    label = "Rem" if char == "rem" else "Ram"
    emoji = "💙" if char == "rem" else "🩷"
    embed = discord.Embed(
        title=f"{emoji} Momento com a {label}",
        description=str(caption or "")[:400],
        color=_COLORS.get(char, 0x9B59B6),
    )
    filename = f"{char}_cena.png"
    embed.set_image(url=f"attachment://{filename}")
    return embed, discord.File(io.BytesIO(image_bytes), filename=filename)


async def maybe_send_scene_image(
    message,
    character: str,
    user_message: str,
    assistant_reply: str,
) -> bool:
    """Dispara geração rara após a resposta normal. Nunca manda erro no Discord."""
    try:
        if not should_trigger_rare_image(character, user_message, assistant_reply):
            return False
        context = f"Usuário disse: {str(user_message)[:140]}. Resposta de {character}: {str(assistant_reply)[:180]}."
        img_bytes, status = await asyncio.to_thread(generate_scene_image, character, context)
        if not img_bytes or status != "ok":
            return False
        embed, file = build_scene_embed(character, img_bytes)
        await message.channel.send(embed=embed, file=file, allowed_mentions=discord.AllowedMentions.none())
        return True
    except Exception as error:
        print(f"[IMAGEM-IA] Falha silenciosa ao enviar imagem no Discord: {type(error).__name__}: {str(error)[:180]}")
        return False


def reset_state() -> None:
    """Limpa contadores em memória (útil para testes)."""
    global _usage_day, _daily_used
    with _lock:
        _usage_day = ""
        _daily_used = 0
        _last_sent_by_char.clear()
