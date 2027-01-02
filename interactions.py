"""Interações divertidas: diário, humor, ranking, linha do tempo, presentes.

Tudo aqui é lógica pura: recebe os módulos de memória e devolve texto. Assim os
comandos de barra ficam finos e os testes rodam sem Discord.
"""
from __future__ import annotations

import ui

from datetime import date, datetime, timedelta

CHARACTER_LABELS = {"rem": "Rem", "ram": "Ram", "beatrice": "Beatrice", "echidna": "Echidna", "shaula": "Shaula"}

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
        lines.append(f"• {ui.cortar(row.get('consequence') or '', 200)}")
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
        topic = ui.cortar(row.get("topic") or "", 180)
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
            f"_{row.get('kind')}_ — {ui.cortar(row.get('summary') or '', 140)}",
        ))
    for row in consequences or []:
        events.append((
            str(row.get("created_at") or ""),
            f"**marcou a relação:** {ui.cortar(row.get('consequence') or '', 140)}",
        ))
    for row in threads or []:
        events.append((
            str(row.get("created_at") or ""),
            f"assunto em aberto: {ui.cortar(row.get('topic') or '', 140)}",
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


def affinity_ranking_report(character: str, rows) -> str:
    """Monta o ranking dos membros por pontuação de afinidade (incluindo baixa/negativa)."""
    label = _label(character)
    filtered = [
        row for row in (rows or [])
        if (
            int(row.get("interaction_count") or 0) > 0
            or int(row.get("affinity_score") if row.get("affinity_score") is not None else 50) != 50
        )
    ]
    if not filtered:
        return f"A **{label}** ainda não criou afinidade suficiente com ninguém."
    ordered = sorted(
        filtered,
        key=lambda row: (
            int(row.get("affinity_score") if row.get("affinity_score") is not None else 0),
            int(row.get("trust_score") if row.get("trust_score") is not None else 0),
            int(row.get("interaction_count") or 0),
        ),
        reverse=True,
    )
    medals = ["🥇", "🥈", "🥉"]
    lines = [f"**Ranking de afinidade com a {label}:**"]
    for index, row in enumerate(ordered[:20]):
        mark = medals[index] if index < len(medals) else f"`{index + 1}.`"
        name = str(row.get("display_name") or row.get("user_id") or "alguém")[:40]
        affinity = int(row.get("affinity_score") if row.get("affinity_score") is not None else 0)
        lines.append(f"{mark} {name} — afinidade {affinity}/100")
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
    if str(character).casefold() == "shaula":
        return f"**{label}** arranca o {item} da sua mão, cheira e abraça. \"É meu agora!\""
    if str(character).casefold() == "echidna":
        return (f"**{label}** examina o {item} dos dois lados antes de aceitar. "
                "Não agradece — pergunta por que você escolheu justamente isso.")
    if str(character).casefold() == "beatrice":
        return f"**{label}** pega o {item} com as duas mãos, examina e murmura que aceita, eu suponho."
    return f"**{label}** segura o {item} com cuidado, sorri e agradece de um jeito que parece um pouco demais."


# ---------------------------------------------------------------------------
# Freio dos comandos que gastam IA
# ---------------------------------------------------------------------------

# /aposta saiu (gastava IA para dar uma opinião que a conversa já dá).
COOLDOWN_SECONDS = {
    "carta": 1800,
    # As seis bruxas: cada consulta gasta uma chamada de IA. O freio é por
    # pessoa E por bruxa, para não dar para rodar as seis de uma vez.
    "conselho_satella": 900,
    "conselho_minerva": 900,
    "conselho_daphne": 900,
    "conselho_typhon": 900,
    "conselho_carmilla": 900,
    "conselho_sekhmet": 900,
    # Se a pessoa convocar as seis em sequência, ainda gasta seis chamadas.
    # Este é o freio geral do conselho, independente da bruxa.
    "conselho": 300,
}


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

    if character == "shaula":
        abertura = {
            "close": f"**{target_name}**? Esse cheiro eu conheço bem! Gosto muito.",
            "friendly": f"**{target_name}** é legal. Faz barulho junto comigo.",
            "strained": f"**{target_name}**... hmpf. Não quero falar.",
            "hostile": f"**{target_name}**... hmpf. Não quero falar.",
        }.get(band, f"**{target_name}**? Ainda tô decorando o cheiro.")
        return abertura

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
        lines.append(f"O que eu guardei: {ui.cortar(temas[0], 600)}")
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
        lines.append(f"O que eu registrei: {ui.cortar(temas[0], 600)}")
    if conversas:
        plural = "conversa" if conversas == 1 else "conversas"
        lines.append(f"_{conversas} {plural} com a Echidna até agora._")
    lines.append("_Se você quiser que eu vá além disso, traga mais informação._")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Comandos exclusivos da Echidna
# ---------------------------------------------------------------------------

# O que ela observa muda com a hora do dia, mas não é agenda: é o que ela
# estava fazendo quando você chegou.
_ECHIDNA_LAB_NOTES = {
    "manha": (
        "Ainda estou acordando. Isso não é uma boa notícia para quem quer "
        "conversar comigo agora.",
        "Meu corpo tem pressão baixa. Minha alma, aparentemente, também.",
        "Já acordei. Já me arrependi. Prossiga.",
    ),
    "tarde": (
        "Estava no laboratório. Não vou dizer o que estava fazendo, mas o "
        "cheiro demora a sair.",
        "Serve chá? Não sei se está bom. Não sei se está alguma coisa.",
        "Você chegou num intervalo entre duas coisas que eu não vou explicar.",
    ),
    "noite": (
        "A esta hora o Castelo dos Sonhos fica quieto. Prefiro assim.",
        "Estava lendo. Você não vai acreditar no que estava escrito.",
        "A noite é o melhor horário para pensar em coisas que não têm resposta.",
    ),
    "madrugada": (
        "Não durmo. Nunca soube direito como se faz.",
        "Você está acordado a esta hora. Isso me interessa mais que o motivo.",
        "A madrugada é comprida. Fique, se quiser.",
    ),
}


def _echidna_period(now=None) -> str:
    hour = (now or datetime.now()).hour
    if 5 <= hour < 12:
        return "manha"
    if 12 <= hour < 18:
        return "tarde"
    if 18 <= hour < 24:
        return "noite"
    return "madrugada"


def echidna_lab(now=None, chooser=None) -> str:
    """`/laboratorio` — onde ela está e o que estava fazendo. Sem números."""
    period = _echidna_period(now)
    note = chooser(_ECHIDNA_LAB_NOTES[period]) if chooser else _ECHIDNA_LAB_NOTES[period][0]
    return f"**O laboratório de Echidna**\n\n{note}\n\n_O que você trouxe para eu examinar?_"


# Termos que a Echidna sabe explicar sem consultar nada. Só o que é dela.
ECHIDNA_TERMS = {
    "autoridade": (
        "Autoridade não é magia. Magia é pedir ao mundo que obedeça a uma regra. "
        "Autoridade é quando a regra passa a existir porque você está ali. É por "
        "isso que ninguém consegue copiar a de outra pessoa."
    ),
    "fator": (
        "O Fator é o que escolhe. Você não escolhe o Fator — ele decide se você "
        "serve. Eu fui a exceção: nasci bruxa, e mesmo assim ele me quis depois. "
        "Custou algo que eu não vou nomear."
    ),
    "transferencia": (
        "Transferência de alma. Escrever a própria alma por cima da de outro. "
        "Exige parentesco de sangue, quase sempre. Eu criei a técnica e não "
        "consegui terminá-la antes de morrer. Roswaal terminou por mim."
    ),
    "ryuzu": (
        "As cópias de Ryuzu foram um experimento sobre imortalidade. Deram certo "
        "como técnica e errado como tudo o mais. Prefiro não detalhar."
    ),
    "beatrice": (
        "Eu a criei. Dei a ela uma biblioteca, um livro e uma tarefa. O livro "
        "parou de responder e a tarefa continuou. Você quer que eu diga que isso "
        "foi um erro? Seria conveniente. Não é o que eu penso."
    ),
    "puck": (
        "O primeiro espírito artificial que eu fiz. Fogo, e uma disposição "
        "irritantemente doce. Não sei o que ele se tornou depois de mim."
    ),
    "eridna": (
        "Uma imitação minha, feita por mim. Ela fala como eu e pensa quase como "
        "eu. Quase. Não me confunda com ela — nem ela comigo."
    ),
    "omega": (
        "O corpo de Ryuzu Shima, com a minha alma dentro e as outras bruxas numa "
        "pedra. Não é ressurreição. É continuação, e continuação é outra coisa."
    ),
    "santuario": (
        "O lugar que eu construí para caber gente que não cabia em mais lugar "
        "nenhum. A barreira era para proteger. Barreira que protege também prende. "
        "Eu sabia disso."
    ),
    "castelo": (
        "O Castelo dos Sonhos não é um lugar. É um espaço fora do mundo, feito "
        "com arte de sonho. Aqui a morte não cobra o preço que cobra lá fora. "
        "Quase nunca."
    ),
    "livro": (
        "O Livro da Sabedoria. Uma cópia imperfeita do que eu consigo fazer. "
        "Mostra o que você deseja ver, não tudo. A da Beatrice ficou em branco "
        "no fim. Isso diz mais sobre o livro do que sobre ela."
    ),
    "contrato": (
        "Eu ofereci orientação a Subaru para acompanhar as possibilidades do "
        "Retorno pela Morte. Era ajuda real. Era interesse real. As duas coisas "
        "ao mesmo tempo, e ele percebeu isso antes de mim."
    ),
    "retorno": (
        "Não vou confirmar nem negar o que você acabou de insinuar. Digamos que "
        "existe um poder que transforma erro em informação, e que isso é a coisa "
        "mais interessante que já passou por aqui."
    ),
    "miasma": (
        "O que sai de mim sem permissão. As pessoas vomitam, outras morrem. Não é "
        "crueldade, é consequência. Aqui dentro isso não acontece. Aproveite."
    ),
    "bruxas": (
        "Satella, Minerva, Sekhmet, Daphne, Typhon, Carmilla e eu. Seis pecados "
        "que o mundo prefere lembrar como monstros. Nenhuma de nós era só isso."
    ),
}

ECHIDNA_TERM_ALIASES = {
    "autoridades": "autoridade",
    "fatores": "fator",
    "fator de bruxa": "fator",
    "transferência": "transferencia",
    "transferencia de alma": "transferencia",
    "cópias de ryuzu": "ryuzu",
    "copias de ryuzu": "ryuzu",
    "ryuzu meyer": "ryuzu",
    "biblioteca proibida": "livro",
    "livro da sabedoria": "livro",
    "castelo dos sonhos": "castelo",
    "retorno pela morte": "retorno",
    "bruxa": "bruxas",
    "bruxas do pecado": "bruxas",
}


def echidna_explain(term: str) -> str:
    """`/explicar` — o que a Echidna sabe sobre um assunto dela. Sem IA."""
    raw = str(term or "").strip().casefold()
    if not raw:
        return "Escolha um termo. Eu não adivinho o que você quer saber."
    key = ECHIDNA_TERM_ALIASES.get(raw, raw)
    if key not in ECHIDNA_TERMS:
        return (
            f"**{term}** não está no que eu me proponho a explicar aqui. "
            "Pergunte no canal e eu penso no caso."
        )
    return f"**{term.title()}**\n\n{ECHIDNA_TERMS[key]}"


def echidna_explain_choices():
    """Lista de termos para o autocomplete do `/explicar`."""
    return sorted({k.title() for k in ECHIDNA_TERMS} | {
        "Autoridade", "Fator de Bruxa", "Transferência de Alma",
        "Livro da Sabedoria", "Castelo dos Sonhos", "Retorno pela Morte",
        "Cópias de Ryuzu", "Miasma",
    })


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
