"""Detecção e acompanhamento leve de promessas feitas por membros às personagens."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, time as dt_time
from zoneinfo import ZoneInfo

from presence_mood import DEFAULT_TIMEZONE
from memory import supabase

_COMMUNICATION = re.compile(
    r"\b(?:te conto|conto pra você|conto para você|vou te contar|"
    r"te aviso|vou te avisar|te falo|vou te falar|te digo|vou te dizer|"
    r"te mostro|vou te mostrar|te mando|vou te mandar|te envio|vou te enviar|"
    r"prometo que te|prometo contar|prometo mostrar)\b",
    re.IGNORECASE,
)
_PROMISE_HINTS = re.compile(
    r"\b(?:amanh[ãa]|depois de amanh[ãa]|semana que vem|em \d+ dias?|"
    r"m[eê]s que vem|depois|mais tarde|quando (?:sair|terminar|acabar|acontecer|eu voltar)|"
    r"assim que|quando eu)\b",
    re.IGNORECASE,
)
_SENSITIVE = re.compile(r"\b(?:diagn[oó]stico|doen[cç]a|terapia|rem[eé]dio|medica[cç][aã]o|senha|token|cpf|cart[aã]o|conta banc[aá]ria)\b", re.I)
_COMPLETION = re.compile(
    r"\b(?:já fiz|ja fiz|consegui|terminei|deu certo|deu errado|"
    r"foi bem|foi ótimo|foi otimo|foi ruim|passei|reprovei|"
    r"não consegui|nao consegui|não deu|nao deu|resultado saiu|"
    r"já te conto|ja te conto|a prova foi|a entrevista foi|o jogo foi)\b",
    re.IGNORECASE,
)


def parse_due_at(text: str, now=None):
    try:
        tz = ZoneInfo(DEFAULT_TIMEZONE)
    except Exception:
        tz = datetime.now().astimezone().tzinfo
    current = now.astimezone(tz) if now else datetime.now(tz)
    low = str(text or "").casefold()
    if re.search(r"\bdepois de amanh[ãa]\b", low):
        day = current.date() + timedelta(days=2)
    elif re.search(r"\bamanh[ãa]\b", low):
        day = current.date() + timedelta(days=1)
    elif re.search(r"\bem\s+(\d+)\s+dias?\b", low):
        match = re.search(r"\bem\s+(\d+)\s+dias?\b", low)
        day = current.date() + timedelta(days=max(1, min(int(match.group(1)), 90)))
    elif "semana que vem" in low:
        days_until_monday = (7 - current.weekday()) % 7 or 7
        day = current.date() + timedelta(days=days_until_monday)
    elif re.search(r"\bm[eê]s que vem\b", low):
        year = current.year + (1 if current.month == 12 else 0)
        month = 1 if current.month == 12 else current.month + 1
        day = current.date().replace(year=year, month=month, day=1)
    else:
        # Sem prazo explícito: usar uma janela modesta, sem fingir precisão.
        day = current.date() + timedelta(days=2)
    due = datetime.combine(day, dt_time(hour=10, minute=0), tzinfo=tz)
    return due.astimezone(ZoneInfo("UTC")).isoformat()


def detect_promise(message: str):
    text = str(message or "").strip()
    if len(text) < 12 or len(text) > 1000 or _SENSITIVE.search(text):
        return None
    if not _COMMUNICATION.search(text) or not _PROMISE_HINTS.search(text):
        return None
    # Não captura perguntas do tipo "você pode me contar?" como promessa do usuário.
    if re.search(r"\b(?:você|vc|tu)\s+(?:pode|vai|consegue)\b", text, re.IGNORECASE):
        return None
    due_at = parse_due_at(text)
    return {"promise_text": text[:500], "due_at": due_at}


def create_promise(character: str, user_id: str, user_name: str, promise_text: str, due_at: str):
    key = str(character).casefold()
    if key not in {"rem", "ram", "echidna"}:
        return None
    result = supabase.table("character_promises").insert({
        "character": key,
        "user_id": str(user_id),
        "user_name": str(user_name or "")[:100],
        "promise_text": str(promise_text or "")[:500],
        "due_at": due_at,
        "status": "pending",
    }).select("id").execute()
    rows = result.data or []
    return rows[0].get("id") if rows else None


def register_promise_from_message(character, user_id, user_name, message):
    detected = detect_promise(message)
    if not detected:
        return None
    try:
        promise_id = create_promise(
            character, user_id, user_name,
            detected["promise_text"], detected["due_at"],
        )
        if promise_id:
            print(f"[PROMESSA] {character.title()}: promessa {promise_id} registrada para {user_name}.")
        return promise_id
    except Exception as error:
        print(f"[PROMESSA] Falha ao registrar promessa de {character}: {type(error).__name__}: {str(error)[:180]}")
        return None


def get_due_promises(character, user_id, limit=3):
    key = str(character).casefold()
    now = datetime.now(ZoneInfo("UTC")).isoformat()
    result = (
        supabase.table("character_promises")
        .select("id, promise_text, due_at, user_name, status")
        .eq("character", key).eq("user_id", str(user_id))
        .eq("status", "pending").lte("due_at", now)
        .order("due_at", desc=False).limit(max(1, min(int(limit), 5))).execute()
    )
    return result.data or []


def mark_promises_reminded(promise_ids):
    for promise_id in promise_ids or []:
        supabase.table("character_promises").update({
            "status": "reminded", "reminded_at": datetime.now(ZoneInfo("UTC")).isoformat(),
            "updated_at": datetime.now(ZoneInfo("UTC")).isoformat(),
        }).eq("id", promise_id).eq("status", "pending").execute()


def _subject_tokens(value: str) -> set[str]:
    """Extrai termos simples do assunto para não resolver promessas alheias."""
    words = re.findall(r"[a-záàâãéêíóôõúç]{4,}", str(value or "").casefold())
    ignored = {
        "amanha", "amanhã", "depois", "conto", "contar", "avisar", "falar",
        "mostrar", "mandar", "enviar", "para", "você", "voce", "minha",
        "meu", "minhas", "meus", "quando", "assim", "terminar", "acabar",
        "acontecer", "voltar", "semana", "proxima", "próxima", "mês", "mes",
        "prometo", "disse", "falei", "sobre", "como", "foi", "estava",
    }
    return {word for word in words if word not in ignored}


def resolve_promises_from_reply(character, user_id, message):
    """Resolve apenas promessa claramente correspondente à resposta do membro.

    Se houver várias promessas pendentes, exige sobreposição de assunto. Se houver
    apenas uma, uma confirmação genérica pode resolvê-la. Falhas de tabela/migração
    não interrompem o tratamento normal da mensagem do Discord.
    """
    text = str(message or "")
    if not _COMPLETION.search(text):
        return 0
    try:
        result = (
            supabase.table("character_promises").select("id, promise_text")
            .eq("character", str(character).casefold())
            .eq("user_id", str(user_id)).in_("status", ["pending", "reminded"])
            .order("due_at", desc=False).limit(10).execute()
        )
        rows = result.data or []
        if not rows:
            return 0
        message_terms = _subject_tokens(text)
        if len(rows) == 1:
            matched_rows = rows
        else:
            matched_rows = []
            for row in rows:
                promise_terms = _subject_tokens(row.get("promise_text", ""))
                if promise_terms and message_terms.intersection(promise_terms):
                    matched_rows.append(row)
        if not matched_rows:
            print(f"[PROMESSA] {character.title()}: conclusão ambígua; nenhuma promessa foi marcada.")
            return 0
        now = datetime.now(ZoneInfo("UTC")).isoformat()
        for row in matched_rows:
            supabase.table("character_promises").update({
                "status": "resolved", "resolved_at": now, "updated_at": now,
            }).eq("id", row["id"]).execute()
        print(f"[PROMESSA] {character.title()}: {len(matched_rows)} promessa(s) marcada(s) como concluída(s).")
        return len(matched_rows)
    except Exception as error:
        print(f"[PROMESSA] Falha ao resolver promessas de {character}: {type(error).__name__}: {str(error)[:160]}")
        return 0



def get_due_candidates(character: str, limit=20):
    """Retorna promessas vencidas ainda não lembradas, para o agendador espontâneo."""
    key = str(character).casefold()
    if key not in {"rem", "ram", "echidna"}:
        return []
    now = datetime.now(ZoneInfo("UTC")).isoformat()
    result = (
        supabase.table("character_promises")
        .select("id, user_id, user_name, promise_text, due_at, status")
        .eq("character", key).eq("status", "pending").lte("due_at", now)
        .order("due_at", desc=False).limit(max(1, min(int(limit), 50))).execute()
    )
    return result.data or []


def format_followup(character: str, promise_text: str) -> str:
    """Gera um lembrete curto sem chamada de IA e sem expor a tabela ao membro."""
    key = str(character).casefold()
    text = str(promise_text or "").strip()
    detail = text
    patterns = (
        r"^.*?\b(?:amanh[ãa]|depois de amanh[ãa]|em \d+ dias?|semana que vem)\b[, ]*",
        r"^.*?\b(?:eu )?(?:te conto|vou te contar|conto pra você|conto para você|te aviso|vou te avisar|te falo|vou te falar|te mostro|vou te mostrar)\b[, ]*",
    )
    for pattern in patterns:
        detail = re.sub(pattern, "", detail, flags=re.IGNORECASE).strip(" .,!?:;- ")
    if not detail or detail.casefold() == text.casefold():
        detail = "como foi aquilo que você comentou"
    if key == "rem":
        return f"Você tinha dito que me contaria {detail}. Quando puder, Rem gostaria de saber como foi."
    if key == "ram":
        return f"Você disse que me contaria {detail}. Então, como foi? Ram ainda está esperando a resposta."
    if key == "echidna":
        return (f"Você mencionou que me contaria {detail}. Já se passou tempo suficiente "
                "para eu me perguntar se você realmente ia contar. ...Foi?")
    raise ValueError("Personagem inválida")


def list_user_promises(character, user_id, limit=5):
    result = (
        supabase.table("character_promises")
        .select("promise_text, due_at, status")
        .eq("character", str(character).casefold())
        .eq("user_id", str(user_id))
        .in_("status", ["pending", "reminded"])
        .order("due_at", desc=False).limit(max(1, min(int(limit), 10))).execute()
    )
    return result.data or []


def build_promise_context(character, rows):
    if not rows:
        return ""
    name = {"rem": "Rem", "ram": "Ram", "echidna": "Echidna"}.get(
        character.casefold(), character.title())
    lines = [f"PROMESSA(S) DO MEMBRO QUE JÁ ESTÁ(ÃO) NO PRAZO — {name}:"]
    for row in rows[:3]:
        lines.append(f"- O membro disse: {str(row.get('promise_text') or '')[:300]}")
    lines.append(
        "Se o assunto atual permitir, pergunte de maneira leve como isso aconteceu. "
        "Não cobre, não pressione e não repita a pergunta em toda conversa. "
        "Não diga que a pessoa esqueceu; apenas demonstre que você se lembrou."
    )
    return "\n".join(lines)


def clear_user_promises(character: str, user_id: str):
    """Remove promessas de um usuário somente para a personagem solicitada."""
    key = str(character).casefold()
    if key not in {"rem", "ram", "echidna"}:
        return 0
    try:
        result = supabase.table("character_promises").delete().eq("character", key).eq("user_id", str(user_id)).execute()
        return len(result.data or [])
    except Exception as error:
        print(f"[PROMESSA] Não foi possível limpar promessas de {key}: {type(error).__name__}: {str(error)[:160]}")
        return 0
