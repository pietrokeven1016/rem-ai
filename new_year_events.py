"""Saudação única de Ano Novo de 2027 para os quatro bots.

O agendamento usa America/Sao_Paulo e um registro persistente no Supabase para
não repetir uma saudação se o processo reiniciar depois do envio.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

EVENT_KEY = "new_year_2027"
CHANNEL_ID = 1550869391233781893
TIMEZONE = ZoneInfo("America/Sao_Paulo")
TARGET_AT = datetime(2027, 1, 1, 0, 0, tzinfo=TIMEZONE)
MAX_CATCH_UP = timedelta(hours=6)
DELIVERY_TABLE = "scheduled_event_deliveries"
ASSET_DIRECTORY = Path(__file__).resolve().parent / "assets" / "romance"

GREETINGS = {
    "rem": (
        "Feliz Ano Novo! Espero que 2027 traga muitos momentos tranquilos, "
        "alegria e motivos para sorrir. Obrigada por ter feito parte do meu ano. — Rem"
    ),
    "ram": (
        "Feliz Ano Novo. Hmph... espero que 2027 seja um bom ano para você. "
        "Não se acostume com tanta gentileza da Ram. — Ram"
    ),
    "echidna": (
        "Feliz Ano Novo! Estou curiosa para descobrir quais possibilidades "
        "e acontecimentos 2027 reservará. Que seja um ano interessante. — Echidna"
    ),
    "shaula": (
        "Mestre, feliz Ano Novoooo! Que 2027 venha brilhando, cheio de estrelas, "
        "aventuras e coisas boas para você! — Shaula"
    ),
}

_LOCAL_DELIVERED: set[str] = set()


def normalize_now(value: datetime | None = None) -> datetime:
    """Normaliza o relógio para o fuso local do evento."""
    current = value or datetime.now(TIMEZONE)
    if current.tzinfo is None:
        return current.replace(tzinfo=TIMEZONE)
    return current.astimezone(TIMEZONE)


def seconds_until_target(now: datetime | None = None) -> float:
    """Segundos até 01/01/2027 00:00 em America/Sao_Paulo (zero se já passou)."""
    current = normalize_now(now)
    return max(0.0, (TARGET_AT - current).total_seconds())


def is_within_delivery_window(now: datetime | None = None) -> bool:
    """Permite disparo pontual e recuperação de reinício por até seis horas."""
    current = normalize_now(now)
    return TARGET_AT <= current <= TARGET_AT + MAX_CATCH_UP


def compose_greeting(character: str, user_id: str | None) -> tuple[str | None, str]:
    """Devolve o conteúdo da menção (se houver) e a saudação da personagem."""
    key = str(character or "").casefold()
    if key not in GREETINGS:
        raise ValueError(f"Personagem não suportada: {character}")
    valid_id = str(user_id or "").strip()
    mention = f"<@{valid_id}>" if valid_id.isdigit() else None
    return mention, GREETINGS[key]


def _get_delivery(character: str) -> dict | None:
    import romance

    result = (
        romance._db().table(DELIVERY_TABLE).select("*")
        .eq("event_key", EVENT_KEY).eq("character", character)
        .limit(1).execute()
    )
    return dict(result.data[0]) if result.data else None


def _set_delivery(character: str, status: str, *, user_id=None,
                  message_id=None, error=None) -> None:
    import romance

    payload = {
        "event_key": EVENT_KEY,
        "character": character,
        "status": status,
        "user_id": str(user_id) if user_id else None,
        "discord_message_id": str(message_id) if message_id else None,
        "last_error": str(error or "")[:300],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if status == "sent":
        payload["sent_at"] = datetime.now(timezone.utc).isoformat()
    if status == "sending":
        payload["claimed_at"] = datetime.now(timezone.utc).isoformat()
    romance._db().table(DELIVERY_TABLE).upsert(
        payload, on_conflict="event_key,character"
    ).execute()


async def _find_previously_sent(channel, client, marker: str):
    """Procura o rodapé de evento no histórico para recuperar após reinício."""
    try:
        async for message in channel.history(limit=40):
            if getattr(getattr(message, "author", None), "id", None) != getattr(client.user, "id", None):
                continue
            for embed in getattr(message, "embeds", []) or []:
                footer = getattr(getattr(embed, "footer", None), "text", "") or ""
                if marker == footer:
                    return message
    except Exception as error:
        print(f"[ANO-NOVO] Não foi possível conferir histórico ({type(error).__name__}).")
    return None


async def _send_character(character: str, client, *, asset_directory: Path = ASSET_DIRECTORY) -> bool:
    import discord
    import romance

    if client is None:
        print(f"[ANO-NOVO] {character}: cliente não configurado; envio ignorado.")
        return False
    if not client.is_ready():
        try:
            await asyncio.wait_for(client.wait_until_ready(), timeout=180)
        except asyncio.TimeoutError:
            print(f"[ANO-NOVO] {character}: bot não ficou pronto a tempo.")
            return False

    try:
        channel = client.get_channel(CHANNEL_ID)
        if channel is None:
            channel = await client.fetch_channel(CHANNEL_ID)
    except Exception as error:
        print(f"[ANO-NOVO] {character}: não acessou o canal {CHANNEL_ID}: {type(error).__name__}: {str(error)[:180]}")
        return False

    try:
        delivery = await asyncio.to_thread(_get_delivery, character)
    except Exception as error:
        # Não bloqueia a saudação por indisponibilidade temporária do marcador;
        # ainda existe proteção local durante esta execução.
        print(f"[ANO-NOVO] {character}: tabela de entregas indisponível: {type(error).__name__}: {str(error)[:180]}")
        delivery = None

    if delivery and delivery.get("status") == "sent":
        print(f"[ANO-NOVO] {character}: saudação já enviada; sem duplicar.")
        _LOCAL_DELIVERED.add(character)
        return True
    if character in _LOCAL_DELIVERED:
        return True

    marker = f"{EVENT_KEY}:{character}"
    if delivery and delivery.get("status") == "sending":
        existing = await _find_previously_sent(channel, client, marker)
        if existing:
            try:
                await asyncio.to_thread(
                    _set_delivery, character, "sent",
                    user_id=delivery.get("user_id"), message_id=existing.id,
                )
            except Exception as error:
                print(f"[ANO-NOVO] {character}: falha ao confirmar recuperação: {type(error).__name__}")
            _LOCAL_DELIVERED.add(character)
            print(f"[ANO-NOVO] {character}: envio anterior recuperado pelo histórico.")
            return True

    try:
        interest_row = await asyncio.to_thread(romance.get_top_romantic_interest, character)
        user_id = str((interest_row or {}).get("user_id") or "") or None
    except Exception as error:
        print(f"[ANO-NOVO] {character}: falha ao consultar maior interesse: {type(error).__name__}: {str(error)[:180]}")
        user_id = None

    mention, greeting = compose_greeting(character, user_id)
    content = mention or "Feliz Ano Novo a todos!"
    embed = discord.Embed(description=greeting, color=discord.Color.blurple())
    embed.set_footer(text=marker)

    image_path = Path(asset_directory) / f"{character}_ano_novo.png"
    file = None
    if image_path.is_file():
        file = discord.File(str(image_path), filename=image_path.name)
        embed.set_image(url=f"attachment://{image_path.name}")
    else:
        print(f"[ANO-NOVO] {character}: imagem não encontrada em {image_path}; enviando saudação sem imagem.")

    allowed = discord.AllowedMentions(
        users=[discord.Object(id=int(user_id))] if user_id and user_id.isdigit() else [],
        roles=False, everyone=False, replied_user=False,
    )
    try:
        try:
            await asyncio.to_thread(_set_delivery, character, "sending", user_id=user_id)
        except Exception as error:
            print(f"[ANO-NOVO] {character}: não salvou estado 'sending': {type(error).__name__}")
        kwargs = {"content": content, "embed": embed, "allowed_mentions": allowed}
        if file is not None:
            kwargs["file"] = file
        sent = await channel.send(**kwargs)
        _LOCAL_DELIVERED.add(character)
        try:
            await asyncio.to_thread(
                _set_delivery, character, "sent", user_id=user_id, message_id=sent.id
            )
        except Exception as error:
            print(f"[ANO-NOVO] {character}: mensagem enviada, mas o marcador falhou: {type(error).__name__}")
        print(f"[ANO-NOVO] {character}: saudação enviada no canal {CHANNEL_ID}.")
        return True
    except Exception as error:
        if file is not None and not getattr(file, "closed", False):
            file.close()
        try:
            await asyncio.to_thread(
                _set_delivery, character, "failed", user_id=user_id,
                error=f"{type(error).__name__}: {str(error)[:200]}",
            )
        except Exception:
            pass
        print(f"[ANO-NOVO] {character}: falha no envio: {type(error).__name__}: {str(error)[:200]}")
        return False


async def schedule_new_year_2027(clients: dict[str, object]) -> None:
    """Aguarda a virada e envia uma saudação por conta de personagem."""
    now = normalize_now()
    if now > TARGET_AT + MAX_CATCH_UP:
        print("[ANO-NOVO] Janela de envio encerrada; não vou enviar uma saudação atrasada.")
        return

    delay = seconds_until_target(now)
    if delay > 0:
        print(f"[ANO-NOVO] Agendado para 01/01/2027 00:00 (São Paulo); aguardando {delay:.0f}s.")
        await asyncio.sleep(delay)

    if not is_within_delivery_window():
        print("[ANO-NOVO] Fora da janela de envio. Nada foi enviado.")
        return

    characters = ("rem", "ram", "echidna", "shaula")
    for character in characters:
        client = clients.get(character)
        if client is None:
            print(f"[ANO-NOVO] {character}: token/cliente não configurado; sem envio.")
            continue
        # Uma falha individual não impede que as outras três enviem.
        delivered = await _send_character(character, client)
        if not delivered:
            # Uma segunda tentativa curta cobre erros transitórios de conexão.
            await asyncio.sleep(8)
            await _send_character(character, client)
