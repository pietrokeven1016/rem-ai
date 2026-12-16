"""Interações divertidas: diário, humor, ranking, linha do tempo, presentes.

Tudo aqui é lógica pura: recebe os módulos de memória e devolve texto. Assim os
comandos de barra ficam finos e os testes rodam sem Discord.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

CHARACTER_LABELS = {"rem": "Rem", "ram": "Ram", "beatrice": "Beatrice", "echidna": "Echidna"}

BAND_LABELS = {
    "hostile": ("hostis", "⛔"),
    "strained": ("desgastadas", "🟠"),
    "neutral": ("neutras", "⚪"),
    "friendly": ("próximas", "🟢"),
    "close": ("muito próximas", "💜"),
}


def _label(character: str) -> str:
    return CHARACTER_LABELS.get(str(character).casefold(), str(character).title())


# ---------------------------------------------------------------------------
# /humor
# ---------------------------------------------------------------------------

def mood_report(character: str, ambient: dict) -> str:
    """O que a personagem está fazendo agora, a partir do humor por horário."""
    label = _label(character)
    return (
        f"**{label} agora**\n"
        f"Atividade: {ambient.get('activity', '—')}\n"
        f"Horário: `{ambient.get('local_time', '—')}`\n\n"
        f"_{ambient.get('mood_instruction', '')}_"
    )


# ---------------------------------------------------------------------------
# /relacao
# ---------------------------------------------------------------------------

def relationship_public(character: str, relationship: dict, band: str,
                        target_name: str, viewer_name: str | None = None) -> str:
    """Versão pública: só a faixa, nunca os números."""
    label = _label(character)
    text, emoji = BAND_LABELS.get(band, ("neutras", "⚪"))
    interactions = int(relationship.get("interaction_count") or 0)
    line = f"{emoji} **{label} e {target_name}**: {text}"
    if interactions:
        plural = "conversa" if interactions == 1 else "conversas"
        line += f"\n_{interactions} {plural} até agora._"
    if viewer_name:
        line += f"\n_Consultado por {viewer_name}._"
    return line


# ---------------------------------------------------------------------------
# /consequencias
# ---------------------------------------------------------------------------

def consequences_report(character: str, rows) -> str:
    label = _label(character)
    if not rows:
        return f"A **{label}** não guarda nada de ruim sobre você. Por enquanto."
    lines = [f"**O que ficou marcado para a {label}:**"]
    for row in rows[:10]:
        lines.append(f"• {str(row.get('consequence') or '')[:200]}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# /assuntos
# ---------------------------------------------------------------------------

def threads_report(character: str, rows) -> str:
    label = _label(character)
    if not rows:
        return f"Não há nenhum assunto em aberto entre você e a **{label}**."
    lines = [f"**Assuntos que a {label} ainda espera continuar:**"]
    for row in rows[:10]:
        when = str(row.get("created_at") or "")[:10]
        topic = str(row.get("topic") or "")[:180]
        lines.append(f"• {topic}" + (f" _(desde {when})_" if when else ""))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# /timeline
# ---------------------------------------------------------------------------

def timeline_report(character: str, memories, consequences, threads, limit: int = 15) -> str:
    """Linha do tempo juntando marcas emocionais, consequências e assuntos."""
    label = _label(character)
    events = []
    for row in memories or []:
        events.append((
            str(row.get("created_at") or ""),
            f"_{row.get('kind')}_ — {str(row.get('summary') or '')[:140]}",
        ))
    for row in consequences or []:
        events.append((
            str(row.get("created_at") or ""),
            f"**marcou a relação:** {str(row.get('consequence') or '')[:140]}",
        ))
    for row in threads or []:
        events.append((
            str(row.get("created_at") or ""),
            f"assunto em aberto: {str(row.get('topic') or '')[:140]}",
        ))

    if not events:
        return f"A **{label}** ainda não tem uma história com você. Ainda."

    events.sort(key=lambda item: item[0], reverse=True)
    lines = [f"**A história de vocês com a {label}:**"]
    for stamp, text in events[:limit]:
        day = stamp[:10] if stamp else "—"
        lines.append(f"`{day}` {text}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# /ranking
# ---------------------------------------------------------------------------

def ranking_report(character: str, rows) -> str:
    label = _label(character)
    rows = [row for row in (rows or []) if int(row.get("interaction_count") or 0) > 0]
    if not rows:
        return f"A **{label}** ainda não conversou o suficiente com ninguém."
    medals = ["🥇", "🥈", "🥉"]
    lines = [f"**Quem mais conversa com a {label}:**"]
    for index, row in enumerate(rows[:10]):
        mark = medals[index] if index < len(medals) else f"`{index + 1}.`"
        name = str(row.get("display_name") or row.get("user_id") or "alguém")[:40]
        count = int(row.get("interaction_count") or 0)
        lines.append(f"{mark} {name} — {count}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# /aniversario
# ---------------------------------------------------------------------------

def parse_birthday(text: str):
    """Aceita 'DD/MM' ou 'DD/MM/AAAA'. Devolve (mês, dia) ou None."""
    raw = str(text or "").strip()
    parts = raw.replace("-", "/").split("/")
    if len(parts) < 2:
        return None
    try:
        day = int(parts[0])
        month = int(parts[1])
    except ValueError:
        return None
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return None
    return month, day


def birthday_text(month: int, day: int) -> str:
    return f"{day:02d}/{month:02d}"


def days_until_birthday(month: int, day: int, today: date | None = None) -> int:
    today = today or date.today()
    try:
        this_year = date(today.year, month, day)
    except ValueError:
        # 29 de fevereiro em ano comum: conta como 28/02.
        this_year = date(today.year, month, 28)
    if this_year < today:
        try:
            this_year = date(today.year + 1, month, day)
        except ValueError:
            this_year = date(today.year + 1, month, 28)
    return (this_year - today).days


def birthday_saved(character: str, month, day, user_mention: str | None = None) -> str:
    """Confirmação de que o aniversário ficou guardado.

    Com a menção, a mensagem funciona como um "prometo lembrar" que marca
    a pessoa — e continua legível se a menção não for resolvida.
    """
    label = _label(character)
    when = birthday_text(int(month), int(day))
    who = f" {user_mention}" if user_mention else ""
    return f"Guardado{who}: seu aniversário é `{when}`. A **{label}** não vai esquecer."


def birthday_report(character: str, month, day, today: date | None = None) -> str:
    label = _label(character)
    if not month or not day:
        return f"A **{label}** não sabe quando é o seu aniversário. Use `/aniversario` para contar."
    remaining = days_until_birthday(int(month), int(day), today)
    when = birthday_text(int(month), int(day))
    if remaining == 0:
        return f"Hoje é o seu aniversário, e a **{label}** lembrou. 🎂"
    if remaining == 1:
        return f"O seu aniversário é **amanhã** ({when}). A **{label}** já está contando."
    return f"Seu aniversário é `{when}` — faltam **{remaining}** dias."


def birthdays_today(rows, today: date | None = None):
    """Filtra as relações cujo aniversário cai hoje."""
    today = today or date.today()
    return [
        row for row in (rows or [])
        if int(row.get("birthday_month") or 0) == today.month
        and int(row.get("birthday_day") or 0) == today.day
    ]


# ---------------------------------------------------------------------------
# Presentes
# ---------------------------------------------------------------------------

def gift_reaction(character: str, item: str) -> str:
    """Reação fixa por personagem — sem gastar IA."""
    label = _label(character)
    item = str(item or "").strip()[:80] or "alguma coisa"
    if str(character).casefold() == "ram":
        return f"**{label}** olha para o {item}, levanta uma sobrancelha e guarda sem dizer obrigada."
    if str(character).casefold() == "echidna":
        return (f"**{label}** examina o {item} dos dois lados antes de aceitar. "
                "Não agradece — pergunta por que você escolheu justamente isso.")
    if str(character).casefold() == "beatrice":
        return f"**{label}** pega o {item} com as duas mãos, examina e murmura que aceita, eu suponho."
    return f"**{label}** segura o {item} com cuidado, sorri e agradece de um jeito que parece um pouco demais."


# ---------------------------------------------------------------------------
# Freio dos comandos que gastam IA
# ---------------------------------------------------------------------------

COOLDOWN_SECONDS = {"aposta": 600, "carta": 1800}


# ---------------------------------------------------------------------------
# /fofoca
# ---------------------------------------------------------------------------

def gossip_report(character: str, target_name: str, relationship: dict | None,
                  band: str, memories=None) -> str:
    """Comentário sobre outro membro, montado sem IA.

    Regra fixa: só o lado bom ou uma provocação leve. Nunca expor
    consequência ruim, irritação alta ou algo que envergonhe a pessoa.
    """
    label = _label(character)
    conversas = int((relationship or {}).get("interaction_count") or 0)
    temas = [
        str(row.get("summary") or "").strip()
        for row in (memories or [])
        if str(row.get("summary") or "").strip()
    ][:2]

    if character == "echidna":
        return _echidna_observation(target_name, band, temas, conversas)

    if band in {"close", "friendly"}:
        if character == "ram":
            abertura = f"**{target_name}**? Não é tão insuportável quanto parece."
        else:
            abertura = f"**{target_name}** é alguém com quem eu converso com gosto."
    elif band in {"strained", "hostile"}:
        abertura = (f"**{target_name}**... prefiro não falar muito. "
                    "Nem todo mundo combina com todo mundo.")
    else:
        if character == "ram":
            abertura = f"**{target_name}**? Ainda estou decidindo o que acho."
        else:
            abertura = f"**{target_name}** ainda é uma pessoa que estou conhecendo."

    lines = [abertura]
    if temas:
        lines.append(f"O que eu guardei: {temas[0][:160]}")
    if conversas:
        plural = "conversa" if conversas == 1 else "conversas"
        lines.append(f"_{conversas} {plural} com a {label} até agora._")
    if band in {"strained", "hostile"}:
        lines.append("_E é só isso que eu vou dizer._")
    return "\n".join(lines)


def _echidna_observation(target_name: str, band: str, temas, conversas: int) -> str:
    """A Echidna não fofoca: ela descreve o que observou. Sem números, sem ataque."""
    if band in {"close", "friendly"}:
        abertura = (f"**{target_name}**? Já conversei o suficiente para saber que "
                    "não é um caso entediante.")
    elif band in {"strained", "hostile"}:
        abertura = (f"**{target_name}**. Há pessoas que se abrem e pessoas que só "
                    "reagem. Essa é do segundo tipo.")
    else:
        abertura = (f"**{target_name}** ainda é um conjunto de dados incompleto. "
                    "Não gosto disso.")

    lines = [abertura]
    if temas:
        lines.append(f"O que eu registrei: {temas[0][:160]}")
    if conversas:
        plural = "conversa" if conversas == 1 else "conversas"
        lines.append(f"_{conversas} {plural} com a Echidna até agora._")
    lines.append("_Se você quiser que eu vá além disso, traga mais informação._")
    return "\n".join(lines)


def cooldown_remaining(command: str, last_used_at, now: datetime | None = None) -> int:
    """Segundos que faltam para o comando liberar de novo (0 = liberado)."""
    limit = COOLDOWN_SECONDS.get(str(command).casefold())
    if not limit or not last_used_at:
        return 0
    now = now or datetime.now(last_used_at.tzinfo) if hasattr(last_used_at, "tzinfo") \
        else (now or datetime.utcnow())
    if isinstance(last_used_at, str):
        try:
            last_used_at = datetime.fromisoformat(last_used_at.replace("Z", "+00:00"))
            now = datetime.now(last_used_at.tzinfo) if last_used_at.tzinfo else datetime.utcnow()
        except ValueError:
            return 0
    elapsed = (now - last_used_at).total_seconds()
    remaining = int(limit - elapsed)
    return max(0, remaining)
