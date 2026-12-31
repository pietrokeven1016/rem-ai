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

# A menção é inserida no texto da própria mensagem (content), nunca apenas
# dentro do embed: o Discord não dispara notificações por menções em embeds.
GREETINGS = {
    "rem": (
        "Feliz Ano Novo, {mention}! Sabe... fico muito feliz por ter você comigo. "
        "Espero que neste novo ano a gente ainda compartilhe muitos momentos, "
        "conversas e lembranças. Quero continuar vendo você sorrir. Cuide-se, "
        "está bem? Feliz 2027!"
    ),
    "ram": (
        "Feliz Ano Novo, {mention}. Ram não costuma admitir essas coisas, mas sua "
        "presença tornou meu ano um pouco mais interessante. Espero que continue "
        "por perto em 2027. E não pense que isso significa que vou deixar de "
        "implicar com você. ❤️"
    ),
    "echidna": (
        "Feliz Ano Novo, {mention}! Entre tantas descobertas deste ano, conhecer "
        "melhor você foi uma das experiências que guardarei com carinho. Espero "
        "que 2027 nos proporcione novas conversas e momentos agradáveis. Tenho "
        "curiosidade para descobrir o que ainda viveremos."
    ),
    "shaula": (
        "Feliz Ano Novoooo, {mention}! Sabe o que seria ainda melhor do que todas "
        "aquelas estrelas brilhando no céu? Ter você por perto em mais um ano! "
        "Espero que 2027 seja cheio de aventuras, momentos felizes e muitas "
        "visitas suas às Plêiades! 💜"
    ),
}

IMAGE_FILES = {
    "rem": "rem_ano_novo.png",
    "ram": "ram_ano_novo.png",
    "echidna": "echidna_ano_novo.png",
    "shaula": "shaula_ano_novo.png",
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
    """Monta a saudação com a menção real do membro no texto da mensagem.

    Sem um ID válido, não inventa um destinatário: o chamador deve cancelar o
    envio para não publicar uma saudação romântica sem a pessoa selecionada.
    """
    key = str(character or "").casefold()
    if key not in GREETINGS:
        raise ValueError(f"Personagem não suportada: {character}")
    valid_id = str(user_id or "").strip()
    if not valid_id.isdigit():
        return None, ""
    mention = f"<@{valid_id}>"
    return mention, GREETINGS[key].format(mention=mention)


def image_path_for(character: str, asset_directory: Path = ASSET_DIRECTORY) -> Path:
    """Resolve o PNG exato de cada personagem dentro de assets/romance."""
    key = str(character or "").casefold()
    if key not in IMAGE_FILES:
        raise ValueError(f"Personagem não suportada: {character}")
    return Path(asset_directory) / IMAGE_FILES[key]


def validate_image_assets(asset_directory: Path = ASSET_DIRECTORY) -> dict[str, bool]:
    """Verifica os quatro arquivos antes da virada e retorna o estado de cada um."""
    return {
        character: image_path_for(character, asset_directory).is_file()
        for character in IMAGE_FILES
    }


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
        return False

    mention, greeting = compose_greeting(character, user_id)
    if not mention:
        print(
            f"[ANO-NOVO] {character}: nenhum membro com interesse romântico positivo "
            "foi encontrado; envio cancelado para não marcar uma pessoa aleatória."
        )
        return False

    image_path = image_path_for(character, asset_directory)
    image_name = image_path.name
    if not image_path.is_file():
        print(
            f"[ANO-NOVO] {character}: imagem obrigatória não encontrada em "
            f"{image_path}; envio cancelado."
        )
        return False

    # O texto com <@id> fica em content (não só no embed), para o Discord
    # realmente notificar o membro. A lista permitida limita o ping a esse ID.
    embed = discord.Embed(color=discord.Color.blurple())
    embed.set_image(url=f"attachment://{image_name}")
    embed.set_footer(text=marker)
    file = discord.File(str(image_path), filename=image_name)

    allowed = discord.AllowedMentions(
        users=[discord.Object(id=int(user_id))] if user_id and user_id.isdigit() else [],
        roles=False, everyone=False, replied_user=False,
    )
    try:
        try:
            await asyncio.to_thread(_set_delivery, character, "sending", user_id=user_id)
        except Exception as error:
            print(f"[ANO-NOVO] {character}: não salvou estado 'sending': {type(error).__name__}")
        sent = await channel.send(
            content=greeting,
            embed=embed,
            file=file,
            allowed_mentions=allowed,
        )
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
    for character, found in validate_image_assets().items():
        image_path = image_path_for(character)
        if found:
            print(f"[ANO-NOVO] {character}: imagem pronta: {image_path}")
        else:
            print(f"[ANO-NOVO] ERRO: imagem obrigatória ausente: {image_path}")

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
