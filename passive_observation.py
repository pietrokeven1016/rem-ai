"""Captura passiva e recuperação de conversas públicas entre membros para a Rem.

Os registros são salvos em uma tabela nova e separada. Este módulo nunca apaga,
reescreve ou consolida as memórias históricas já existentes.
"""
from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover - Python moderno já inclui zoneinfo
    ZoneInfo = None

# Evita persistir mensagens que parecem conter credenciais ou dados altamente
# sensíveis. As mensagens continuam no Discord; apenas não entram nessa memória.
_SENSITIVE_TEXT = re.compile(
    r"\b(?:senha|password|passcode|token|api\s*key|chave\s+de\s+api|"
    r"secret|segredo|cvv|cvc|cpf|cart[aã]o\s+de\s+cr[eé]dito)\b",
    re.IGNORECASE,
)


def _display_name(member) -> str:
    return str(
        getattr(member, "display_name", None)
        or getattr(member, "global_name", None)
        or getattr(member, "name", None)
        or "membro"
    ).strip()[:100] or "membro"


def _safe_text(value, limit=1200) -> str:
    text = str(value or "").strip()
    if not text or _SENSITIVE_TEXT.search(text):
        return ""
    return text[:limit]


async def observe_member_conversation(message, memory_module, *, interaction_kind: str) -> int:
    """Registra uma resposta/menção pública sem gerar resposta da personagem.

    Uma cópia por participante permite recuperar a conversa individualmente.
    Mensagens de bots, webhooks, DMs, comandos e conteúdo sensível são ignorados.
    """
    if interaction_kind not in {"reply", "mention"}:
        raise ValueError("interaction_kind precisa ser 'reply' ou 'mention'.")

    author = getattr(message, "author", None)
    guild = getattr(message, "guild", None)
    if author is None or getattr(author, "bot", False):
        return 0
    if getattr(message, "webhook_id", None) or guild is None:
        return 0

    content = _safe_text(getattr(message, "content", ""))
    if not content or content.startswith(("/", "!")):
        return 0

    participants = [{"id": str(author.id), "name": _display_name(author)}]
    reply_to_message_id = None
    reply_to_user_id = None
    reply_to_name = None
    reply_to_content = None

    if interaction_kind == "reply":
        reference = getattr(message, "reference", None)
        if reference is None:
            return 0
        parent = getattr(reference, "resolved", None)
        parent_id = getattr(reference, "message_id", None)
        if parent is None and parent_id is not None:
            try:
                parent = await message.channel.fetch_message(parent_id)
            except Exception as error:
                print(
                    "[OBSERVAÇÃO] Rem: não foi possível carregar a mensagem respondida: "
                    f"{type(error).__name__}"
                )
                return 0
        parent_author = getattr(parent, "author", None) if parent is not None else None
        if (
            parent_author is None
            or getattr(parent_author, "bot", False)
            or str(getattr(parent_author, "id", "")) == str(author.id)
        ):
            return 0
        reply_to_message_id = str(parent_id or getattr(parent, "id", "") or "") or None
        reply_to_user_id = str(parent_author.id)
        reply_to_name = _display_name(parent_author)
        parent_content = _safe_text(getattr(parent, "content", ""))
        # Se a mensagem original continha dado sensível, não armazena o trecho.
        reply_to_content = parent_content or None
        participants.append({"id": reply_to_user_id, "name": reply_to_name})

    else:  # mention
        for member in getattr(message, "mentions", []) or []:
            if getattr(member, "bot", False) or str(getattr(member, "id", "")) == str(author.id):
                continue
            participants.append({"id": str(member.id), "name": _display_name(member)})

    # Limite de participantes por mensagem para impedir expansão descontrolada.
    unique = {}
    for participant in participants:
        uid = str(participant.get("id") or "").strip()
        if uid:
            unique[uid] = participant
    participants = list(unique.values())[:5]
    if len(participants) < 2:
        return 0

    created_at = getattr(message, "created_at", None)
    if hasattr(created_at, "isoformat"):
        occurred_at = created_at.isoformat()
    else:
        occurred_at = datetime.now(timezone.utc).isoformat()

    message_id = str(getattr(message, "id", "") or "").strip()
    channel = getattr(message, "channel", None)
    channel_id = str(getattr(channel, "id", "") or "").strip()
    if not message_id or not channel_id:
        return 0

    saved = await asyncio.to_thread(
        memory_module.save_observed_conversation,
        message_id=message_id,
        guild_id=str(getattr(guild, "id", "") or "") or None,
        channel_id=channel_id,
        occurred_at=occurred_at,
        participants=participants,
        author_user_id=str(author.id),
        author_name=_display_name(author),
        content=content,
        interaction_kind=interaction_kind,
        reply_to_message_id=reply_to_message_id,
        reply_to_user_id=reply_to_user_id,
        reply_to_name=reply_to_name,
        reply_to_content=reply_to_content,
    )
    return int(saved or 0)


def format_observed_conversations(rows, *, limit=8) -> str:
    """Formata observações com autoria e data para o contexto da IA da Rem."""
    if not rows:
        return ""
    try:
        local_zone = ZoneInfo("America/Sao_Paulo") if ZoneInfo else None
    except Exception:
        local_zone = None

    lines = []
    # As consultas chegam do mais recente para o mais antigo; o prompt fica em ordem.
    for row in list(reversed(rows[-max(1, min(int(limit), 12)):])):
        try:
            stamp = datetime.fromisoformat(str(row.get("occurred_at") or "").replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            if local_zone:
                stamp = stamp.astimezone(local_zone)
            date_label = stamp.strftime("%d/%m/%Y %H:%M")
        except Exception:
            date_label = "data não registrada"

        author = str(row.get("author_name") or "membro")[:80]
        text = re.sub(r"\s+", " ", str(row.get("content") or "")).strip()[:320]
        if not text:
            continue
        lines.append(f"- {date_label} | **{author}**: {text}")
        reply_name = str(row.get("reply_to_name") or "").strip()
        reply_content = re.sub(r"\s+", " ", str(row.get("reply_to_content") or "")).strip()[:240]
        if reply_name and reply_content:
            lines.append(f"  Contexto da resposta: **{reply_name}** havia dito: {reply_content}")
    return "\n".join(lines)


_BACKFILL_DONE = False


async def backfill_recent_public_conversations(
    bot, channel_name, memory_module, *, days=2, limit=300
) -> int:
    """Importa uma janela curta do histórico do canal na primeira inicialização.

    A operação é idempotente: mensagens já observadas usam a mesma chave
    (personagem, membro, message_id) e não criam duplicatas. Não toca em tabelas
    nem em lembranças antigas. Exige permissão de leitura do histórico no canal.
    """
    global _BACKFILL_DONE
    if _BACKFILL_DONE:
        return 0

    from datetime import timedelta

    channel_name = str(channel_name or "").strip()
    if not channel_name:
        print("[OBSERVAÇÃO] Rem: canal não configurado; backfill ignorado.")
        _BACKFILL_DONE = True
        return 0

    channels = []
    for guild in getattr(bot, "guilds", []) or []:
        for channel in getattr(guild, "text_channels", []) or []:
            if str(getattr(channel, "name", "")) == channel_name:
                channels.append(channel)

    if not channels:
        print(f"[OBSERVAÇÃO] Rem: canal #{channel_name} não encontrado para backfill.")
        _BACKFILL_DONE = True
        return 0

    cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, min(int(days), 7)))
    max_messages = max(50, min(int(limit), 500))
    total_saved = 0
    for channel in channels:
        scanned = 0
        try:
            async for message in channel.history(
                limit=max_messages, after=cutoff, oldest_first=False
            ):
                scanned += 1
                if getattr(message, "author", None) is None or getattr(message.author, "bot", False):
                    continue
                if getattr(message, "reference", None) is not None:
                    total_saved += await observe_member_conversation(
                        message, memory_module, interaction_kind="reply"
                    )
                elif getattr(message, "mentions", None):
                    total_saved += await observe_member_conversation(
                        message, memory_module, interaction_kind="mention"
                    )
        except Exception as error:
            print(
                f"[OBSERVAÇÃO] Rem: backfill não conseguiu ler #{channel_name}: "
                f"{type(error).__name__}: {str(error)[:160]}. "
                "Confira a permissão Ver histórico de mensagens."
            )
            continue
        print(
            f"[OBSERVAÇÃO] Rem: backfill de #{channel_name} concluído "
            f"(mensagens verificadas={scanned}, registros associados={total_saved})."
        )

    _BACKFILL_DONE = True
    return total_saved
