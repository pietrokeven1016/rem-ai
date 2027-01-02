"""Polimento de conversas: naturalidade, anti-repetição, ritmo e /ambas.

Sem chamadas de IA e sem estado persistente obrigatório: tudo é leve, rápido e
seguro para rodar nos 3 bots (Rem, Ram e Echidna).
"""
from __future__ import annotations

import asyncio
import difflib
import random
import re
import time
from collections import deque

# Histórico recente das últimas 5 falas por (character, user_id)
_RECENT_REPLIES: dict[tuple[str, str], deque[str]] = {}
# Última fala da Rem/Ram por canal (para reação cruzada no /ambas)
_LAST_SISTER_REPLY: dict[tuple[str, str], tuple[str, float]] = {}

_LAUGHTER_OR_EMOJI_RE = re.compile(
    r"^\s*(?:k{2,}|h(?:a|e|i)+h(?:a|e|i)*|rs(?:rs)+|lol|lmao|[\W_]+)\s*$",
    re.IGNORECASE,
)

_SHORT_ACK_RE = re.compile(
    r"^\s*(?:oi|ol[aá]|hey|opa|eai|e\s+a[ií]|bom\s+dia|boa\s+tarde|boa\s+noite|"
    r"blz|beleza|ok|okay|sim|n[aã]o|ss|nn|ata|aham|tendi|entendi|vlw|valeu|"
    r"obg|obrigad[oa]|tchau|flw|fmz|suave|de\s+boa)[.!?,👍✨💙🩷💜 ]*$",
    re.IGNORECASE,
)

_ASSISTANT_OPENERS = (
    r"^(?:entendi|compreendi|que legal|que bacana|que bom saber|com certeza|"
    r"claro|perfeito|ótimo|otimo|ótima pergunta|otima pergunta|excelente pergunta|"
    r"claro que sim|estou aqui para ajudar|como posso ajudar)"
    r"\s*[!.,:—-]+\s*",
)

_TOPIC_STOPWORDS = {
    "a", "o", "e", "de", "da", "do", "das", "dos", "que", "em", "um", "uma",
    "para", "pra", "com", "nao", "não", "se", "voce", "você", "vc", "eu", "me",
    "minha", "meu", "muito", "mais", "ja", "já", "por", "sobre", "como", "ele",
    "ela", "isso", "aqui", "la", "lá", "bem", "foi", "era", "tem", "ter", "vou",
    "estou", "ta", "tá", "mas", "entao", "então", "porque", "porquê",
}

_FEW_SHOT = {
    "rem": (
        "EXEMPLOS CURTOS DE VOZ (siga o tom e a concisão, não copie):\n"
        "- Membro: 'oi'\n  Rem: Olá. Que bom ver você por aqui.\n"
        "- Membro: 'kkkkk'\n  Rem: Gosto quando você ri assim.\n"
        "- Membro: 'blz'\n  Rem: Combinado. Estou por aqui se precisar.\n"
        "- Membro: 'tô meio cansado hoje'\n  Rem: Descanse um pouco então. Não precisa fazer tudo correndo."
    ),
    "ram": (
        "EXEMPLOS CURTOS DE VOZ (siga o tom e a concisão, não copie):\n"
        "- Membro: 'oi'\n  Ram: Hm. Chegou.\n"
        "- Membro: 'kkkkk'\n  Ram: Ao menos você se diverte fácil.\n"
        "- Membro: 'blz'\n  Ram: Ótimo. Não se atrase.\n"
        "- Membro: 'tô meio cansado hoje'\n  Ram: Parece mesmo. Pare de enrolar e vá descansar direito."
    ),
    "shaula": (
        "EXEMPLOS CURTOS DE VOZ (siga o tom, não copie; aqui a pessoa NÃO namora você):\n"
        "- Membro: 'oi'\n  Shaula: Eiii! Visita! Peraí, deixa eu cheirar... é, cê é novo.\n"
        "- Membro: 'blz'\n  Shaula: 'Blz'?! Só issooo? Eu esperei um tempão e cê me vem com 'blz'!\n"
        "- Membro: 'vou dormir'\n  Shaula: Jááá? ...Tá. Mas cê volta, né?\n"
        "- Membro: 'você é a Sábia?'\n  Shaula: Euzinha! Quer dizer... quem sabia das coisas era o Mestre."
    ),
    "echidna": (
        "EXEMPLOS CURTOS DE VOZ (siga o tom e a concisão, não copie):\n"
        "- Membro: 'oi'\n  Echidna: Ah, você veio. Sente-se, o chá já está servido.\n"
        "- Membro: 'kkkkk'\n  Echidna: Agora eu quero saber qual é a graça. Não me deixe de fora.\n"
        "- Membro: 'blz'\n  Echidna: Só isso? E eu aqui esperando a história toda.\n"
        "- Membro: 'tô meio cansado hoje'\n  Echidna: Então fique quieto aí um pouco. Hoje eu falo por nós dois, não me custa nada."
    ),
}


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", str(text or "").casefold()).strip()


def clean_assistant_tics(text: str) -> str:
    """Remove vícios de assistente e vazamentos técnicos de envelope."""
    cleaned = str(text or "").strip()
    if not cleaned:
        return ""
    # Remove qualquer sobra de envelope solto tipo use_sticker: false
    cleaned = re.sub(r"\s*,?\s*(?:use_sticker|sticker)\s*[:=]\s*(?:true|false|sim|nao|não|1|0)\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"^\s*message\s*[:=]\s*", "", cleaned, flags=re.I).strip()
    # Remove aspas externas envolventes
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()
    # Remove abertura robótica apenas se sobrar uma frase real depois
    for pat in _ASSISTANT_OPENERS:
        candidate = re.sub(pat, "", cleaned, count=1, flags=re.I).strip()
        if candidate and len(candidate) >= 8:
            cleaned = candidate[0].upper() + candidate[1:] if len(candidate) > 1 else candidate
            break
    # Remove chaves soltas no início/fim
    if cleaned.startswith("{") and cleaned.endswith("}"):
        cleaned = cleaned[1:-1].strip()
    return cleaned.strip()


def record_reply(character: str, user_id: str, text: str) -> None:
    key = (str(character or "").casefold(), str(user_id))
    bucket = _RECENT_REPLIES.setdefault(key, deque(maxlen=5))
    cleaned = str(text or "").strip()
    if cleaned:
        bucket.append(cleaned)


def recent_replies(character: str, user_id: str) -> list[str]:
    key = (str(character or "").casefold(), str(user_id))
    return list(_RECENT_REPLIES.get(key, ()))


def last_reply_ended_with_question(character: str, user_id: str) -> bool:
    replies = recent_replies(character, user_id)
    if not replies:
        return False
    return replies[-1].rstrip('"\' )').endswith("?")


def is_repetitive_reply(candidate: str, previous_lines: list[str], threshold: float = 0.72) -> bool:
    """Detecta repetição de frase inteira ou começo/ideia repetida."""
    cand_norm = _norm(candidate)
    if len(cand_norm) < 18 or not previous_lines:
        return False
    cand_words = set(cand_norm.split()) - _TOPIC_STOPWORDS
    for prev in previous_lines[-5:]:
        prev_norm = _norm(prev)
        if len(prev_norm) < 18:
            continue
        if difflib.SequenceMatcher(None, cand_norm, prev_norm).ratio() >= threshold:
            return True
        prev_words = set(prev_norm.split()) - _TOPIC_STOPWORDS
        if cand_words and prev_words and len(cand_words & prev_words) >= 3:
            overlap = len(cand_words & prev_words) / min(len(cand_words), len(prev_words))
            if overlap >= 0.75:
                return True
    return False


def strip_question_if_streak(text: str, forbidden: bool) -> str:
    """Se a última resposta já terminou com '?' e esta tiver afirmação + pergunta final, remove só a pergunta."""
    if not forbidden:
        return text
    stripped = str(text or "").strip()
    if not stripped.endswith("?"):
        return stripped
    # Divide em frases mantendo pontuação
    parts = re.split(r"(?<=[.!?])\s+", stripped)
    if len(parts) >= 2 and not parts[0].endswith("?"):
        kept = [p for p in parts[:-1] if p.strip()]
        if kept:
            return " ".join(kept).strip()
    return stripped


def record_sister_channel_reply(channel_id: str | int, character: str, text: str) -> None:
    if not channel_id or not text:
        return
    _LAST_SISTER_REPLY[(str(channel_id), str(character).casefold())] = (
        str(text).strip()[:320],
        time.monotonic(),
    )


def get_recent_sister_reply(channel_id: str | int, other_character: str, max_age_seconds: float = 25.0) -> str:
    item = _LAST_SISTER_REPLY.get((str(channel_id), str(other_character).casefold()))
    if not item:
        return ""
    text, ts = item
    if (time.monotonic() - ts) > max_age_seconds:
        return ""
    return text


def length_guidance(message: str) -> str:
    text = str(message or "").strip()
    if not text:
        return ""
    if _LAUGHTER_OR_EMOJI_RE.match(text):
        return (
            "TIPO DE MENSAGEM: apenas risada/emoji/reação leve. "
            "Responda de forma curta, leve e humana (1 frase curta). NÃO trate como pergunta séria."
        )
    if _SHORT_ACK_RE.match(text) or len(text) <= 15:
        return (
            "TAMANHO: a mensagem do membro é muito curta. "
            "Responda em 1 frase curta (ou poucas palavras). NÃO escreva um parágrafo."
        )
    return ""


def topic_shift_guidance(previous_user_msg: str, latest_user_msg: str) -> str:
    prev_words = set(_norm(previous_user_msg).split()) - _TOPIC_STOPWORDS
    curr_words = set(_norm(latest_user_msg).split()) - _TOPIC_STOPWORDS
    if len(prev_words) < 2 or len(curr_words) < 2:
        return ""
    if not (prev_words & curr_words):
        return (
            "MUDANÇA DE ASSUNTO: o membro mudou de tema. "
            "Encerre o assunto anterior e responda APENAS ao tema novo."
        )
    return ""


def mood_style_guidance(character: str, relationship: dict | None, ambient: dict | None = None) -> str:
    rel = relationship or {}
    irritation = int(rel.get("irritation_score") or 0)
    affinity = int(rel.get("affinity_score") or 50)
    status = str((ambient or {}).get("status") or "").casefold()
    activity = str((ambient or {}).get("activity") or "").casefold()
    if irritation >= 30:
        return "ESTILO DO HUMOR: mais fria, seca e breve (sem grosseria nem insultos)."
    if status == "idle" or "dormindo" in activity or "descansando" in activity or "insone" in activity:
        return "ESTILO DO HUMOR: um pouco sonolenta/tranquila; frases mais curtas e diretas."
    if affinity >= 75:
        return "ESTILO DO HUMOR: à vontade, mais leve e calorosa no jeito próprio da personagem."
    return ""


def maybe_recall_hint(gifts: list | None = None, rng: float | None = None) -> str:
    """Puxa 1 presente antigo apenas ~20% das vezes para parecer natural."""
    if not gifts:
        return ""
    roll = random.random() if rng is None else rng
    if roll >= 0.20:
        return ""
    item = str((gifts[0] or {}).get("item") or "").strip()[:60]
    if not item:
        return ""
    return (
        f"LEMBRANÇA SUTIL (opcional, só se combinar): você pode mencionar com naturalidade "
        f"o presente '{item}' que essa pessoa te deu antes."
    )


def build_turn_polish_block(
    character: str,
    user_id: str,
    latest_message: str,
    *,
    previous_user_message: str = "",
    relationship: dict | None = None,
    ambient: dict | None = None,
    channel_id: str | int | None = None,
    active_mode: str = "rem",
    gifts: list | None = None,
) -> str:
    char = str(character or "").casefold()
    blocks: list[str] = []

    few_shot = _FEW_SHOT.get(char)
    if few_shot:
        blocks.append(few_shot)

    lg = length_guidance(latest_message)
    if lg:
        blocks.append(lg)

    if last_reply_ended_with_question(char, user_id):
        blocks.append(
            "LIMITE DE PERGUNTAS: sua última resposta JÁ terminou com pergunta. "
            "PROIBIDO terminar esta resposta com '?' — apenas afirme, comente ou conclua."
        )

    ts = topic_shift_guidance(previous_user_message, latest_message)
    if ts:
        blocks.append(ts)

    ms = mood_style_guidance(char, relationship, ambient)
    if ms:
        blocks.append(ms)

    recall = maybe_recall_hint(gifts)
    if recall:
        blocks.append(recall)

    prev_replies = recent_replies(char, user_id)
    if prev_replies:
        last_snippets = " | ".join(r[:90].replace("\n", " ") for r in prev_replies[-3:])
        blocks.append(
            f"ANTI-REPETIÇÃO: não repita ideias, aberturas ou fatos das suas últimas falas ({last_snippets})."
        )

    if char == "ram" and active_mode == "ambas" and channel_id:
        rem_said = get_recent_sister_reply(channel_id, "rem")
        if rem_said:
            blocks.append(
                f"SUA IRMÃ REM ACABOU DE DIZER NO /ambas: \"{rem_said}\"\n"
                "Reaja de forma diferente ou comente rapidamente o que Rem disse — NÃO repita a mesma resposta."
            )

    blocks.append(
        "SEM VÍCIOS DE ASSISTENTE: nunca comece com 'Entendi!', 'Que legal!', 'Com certeza!' ou 'Como posso ajudar?'."
    )
    return "\n\n".join(blocks)


def reset_state() -> None:
    _RECENT_REPLIES.clear()
    _LAST_SISTER_REPLY.clear()


class BurstBuffer:
    """Agrupa mensagens picadas enviadas pelo mesmo membro em poucos segundos."""

    def __init__(self, delay_seconds: float = 1.8):
        self.delay_seconds = delay_seconds
        self._pending: dict[tuple[str, str, str], tuple[int, list[str]]] = {}

    async def coalesce(self, character: str, channel_id: str, user_id: str, content: str) -> str | None:
        key = (str(character), str(channel_id), str(user_id))
        seq, texts = self._pending.get(key, (0, []))
        seq += 1
        texts.append(str(content or "").strip())
        self._pending[key] = (seq, texts)
        await asyncio.sleep(self.delay_seconds)
        current_seq, current_texts = self._pending.get(key, (0, []))
        if current_seq != seq:
            return None
        self._pending.pop(key, None)
        return " ".join(t for t in current_texts if t).strip()
