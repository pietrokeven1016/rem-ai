"""Contexto de convivência: quem está na conversa, marcas emocionais,
consequências duradouras e assuntos em andamento.

Tudo aqui é determinístico: monta texto para o prompt a partir do que está
no Supabase. Nenhuma chamada de IA acontece neste módulo.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

# ---------------------------------------------------------------------
# Sinais emocionais detectados localmente
# ---------------------------------------------------------------------
# A intenção é registrar só o que é forte o bastante para importar depois.
# Tudo aqui é heurístico e conservador: na dúvida, não registra.

_SIGNALS = (
    # (tipo, intensidade, regex)
    ("promessa_cumprida", 4, re.compile(
        r"\b(?:cumpri a promessa|cumpri o que prometi|fiz o que te prometi|"
        r"n[aã]o esqueci o que prometi|cumpri aquilo que prometi)\b", re.I)),
    ("ajuda", 3, re.compile(
        r"\b(?:quero te ajudar|deixa eu te ajudar|posso te ajudar|"
        r"estou aqui para te ajudar|vou te ajudar|conte comigo para ajudar)\b", re.I)),
    ("interesse", 3, re.compile(
        r"\b(?:lembrei que voc[eê] gosta|sei que voc[eê] gosta|"
        r"trouxe isso porque voc[eê] gosta|vi isso e lembrei de voc[eê])\b", re.I)),
    ("conversa_marcante", 3, re.compile(
        r"\b(?:essa conversa foi importante|nunca vou esquecer nossa conversa|"
        r"essa conversa significou muito|foi importante conversar com voc[eê])\b", re.I)),
    ("desculpa", 3, re.compile(
        r"\b(?:me desculpa|me desculpe|desculpa de verdade|desculpa mesmo|"
        r"foi mal mesmo|errei com voc[eê]|reconhe[cç]o que errei|"
        r"pe[cç]o desculpas)\b", re.I)),
    ("vulnerabilidade", 3, re.compile(
        r"\b(?:n[aã]o consigo mais|estou muito mal|estou triste|me sinto sozinh[oa]|"
        r"perdi algu[eé]m|n[aã]o tenho ningu[eé]m|foi um dia horr[ií]vel|"
        r"tenho medo de|n[aã]o durmo direito|estou cansad[oa] de tudo|"
        r"nunca contei isso a ningu[eé]m|quero te contar algo pessoal|"
        r"confio em voc[eê] para contar|vou confiar em voc[eê] com uma coisa)\b", re.I)),
    ("afeto", 3, re.compile(
        r"\b(?:voc[eê] [eé] importante para mim|gosto muito de voc[eê]|"
        r"obrigad[oa] por existir|voc[eê] me faz bem|te considero muito|"
        r"voc[eê] [eé] especial|confio em voc[eê])\b", re.I)),
    ("orgulho", 2, re.compile(
        r"\b(?:consegui|passei no|ganhei o|deu certo|fui aprovad[oa]|"
        r"terminei o projeto|venci)\b", re.I)),
    ("decepcao", 3, re.compile(
        r"\b(?:esperava mais de voc[eê]|estou decepcionad[oa]|"
        r"achei que voc[eê] fosse diferente|me senti ignorad[oa])\b", re.I)),
)

# Ofensas fortes que merecem ficar registradas como memória, não só como
# pontuação de irritação que decai.
_STRONG_OFFENSE = re.compile(
    r"\b(?:idiota|imbecil|in[uú]til|pat[eé]tic[oa]|verme|lixo de|"
    r"vai se ferrar|vai tomar no cu|te odeio|cala a boca sua)\b", re.I)

# Frases que abrem um assunto que provavelmente continua depois.
_THREAD_OPENERS = (
    re.compile(r"\b(?:depois te conto|vou te contar|amanh[aã] eu conto|"
               r"preciso te contar|tenho que te contar|te conto depois)\b", re.I),
    re.compile(r"\b(?:estou pensando em|estou em d[uú]vida sobre|"
               r"n[aã]o sei se devo)\b", re.I),
    re.compile(r"\b(?:me lembra de|n[aã]o esque[cç]a que eu|"
               r"lembra daquele assunto)\b", re.I),
)


def _snippet(text: str, limit: int = 200) -> str:
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    return clean[:limit]


def detect_emotional_signal(message: str) -> dict | None:
    """Devolve {kind, intensity, summary} quando a mensagem tem marca emocional."""
    text = str(message or "").strip()
    if not text or len(text) < 6:
        return None

    if _STRONG_OFFENSE.search(text):
        return {
            "kind": "ofensa",
            "intensity": 4,
            "summary": _snippet(text),
        }

    for kind, intensity, pattern in _SIGNALS:
        if pattern.search(text):
            summary = (
                "A pessoa compartilhou algo pessoal e demonstrou confiança."
                if kind == "vulnerabilidade" else _snippet(text)
            )
            return {"kind": kind, "intensity": intensity, "summary": summary}
    return None


# Frases que mostram que o assunto pendente se resolveu.
_THREAD_CLOSERS = re.compile(
    r"\b(?:j[aá] resolvi|deu certo|n[aã]o precisa mais|n[aã]o tem mais problema|"
    r"j[aá] falei com|consegui resolver|passou|acabou o problema|"
    r"esquece aquilo|deixa pra l[aá]|j[aá] era)\b",
    re.I,
)


def detect_thread_closer(message: str) -> bool:
    """True quando a mensagem indica que o assunto pendente se encerrou."""
    return bool(_THREAD_CLOSERS.search(str(message or "")))


def detect_thread_opener(message: str) -> str | None:
    """Devolve o assunto que ficou em aberto, ou None."""
    text = str(message or "").strip()
    if not text:
        return None
    for pattern in _THREAD_OPENERS:
        if pattern.search(text):
            return _snippet(text, 200)
    return None


# ---------------------------------------------------------------------
# Consequências duradouras a partir do relacionamento
# ---------------------------------------------------------------------

def _name(character) -> str:
    names = {"rem": "Rem", "ram": "Ram", "echidna": "Echidna", "shaula": "Shaula"}
    return names.get(str(character).casefold(), "Ram")


def consequences_from_relationship(character: str, relationship: dict | None) -> list[str]:
    """Traduz faixas do relacionamento em frases permanentes de postura.

    Isso evita ter de escrever essas frases à mão no banco: a consequência
    nasce da própria pontuação e muda de faixa quando ela muda.
    """
    if not relationship:
        return []
    trust = int(relationship.get("trust_score") or 50)
    affinity = int(relationship.get("affinity_score") or 50)
    irritation = int(relationship.get("irritation_score") or 0)
    name = _name(character)
    out: list[str] = []
    if irritation >= 45 or trust <= 25:
        out.append(
            f"{name} não confia nesta pessoa e mantém distância; não volta ao tom de antes "
            "sem uma mudança real de atitude."
        )
    elif irritation >= 12 or trust <= 42:
        out.append(f"{name} está reservada com esta pessoa e evita intimidade.")
    elif trust >= 72 and affinity >= 75 and irritation < 18:
        out.append(
            f"{name} considera esta pessoa próxima: pode ser sincera, brincar e se preocupar "
            "sem pedir licença."
        )
    return out


def consequence_from_band_change(character: str, old_band: str,
                                 new_band: str, event: str = "") -> str | None:
    """Frase permanente quando a relação piora de faixa.

    Só gera consequência para piora — melhora já é refletida pela própria
    pontuação e não precisa virar uma frase de cobrança.
    """
    order = {"hostile": 0, "strained": 1, "neutral": 2, "friendly": 3, "close": 4}
    if old_band not in order or new_band not in order:
        return None
    if order[new_band] >= order[old_band]:
        return None

    name = _name(character)
    if new_band == "hostile":
        base = (f"{name} passou a tratar esta pessoa com frieza depois de uma ofensa séria; "
                "não volta ao tom de antes sem uma mudança real de atitude.")
    elif new_band == "strained":
        base = (f"{name} ficou reservada com esta pessoa; evita intimidade e brincadeiras "
                "até que a convivência melhore.")
    elif new_band == "neutral":
        base = f"{name} deixou de considerar esta pessoa próxima depois de um desentendimento."
    else:
        return None
    if event:
        base = f"{base} (motivo: {event})"
    return base


# ---------------------------------------------------------------------
# Texto para o prompt
# ---------------------------------------------------------------------

def _parse_iso(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def build_presence_context(character: str, channel_rows, current_user_id,
                           current_user_name) -> str:
    """Descreve quem está na conversa e quem acabou de chegar.

    `channel_rows` vem de memory.get_channel_history(): linhas recentes do
    canal, de todas as pessoas, em ordem cronológica.
    """
    rows = [row for row in (channel_rows or []) if str(row.get("role")) == "user"]
    if not rows:
        return ""

    name = _name(character)
    current_user_id = str(current_user_id)

    # Ordem de aparição e quantas falas cada pessoa teve.
    seen: list[tuple[str, str]] = []
    counts: dict[str, int] = {}
    last_seen_index: dict[str, int] = {}
    for index, row in enumerate(rows):
        uid = str(row.get("user_id") or "")
        if not uid:
            continue
        label = str(row.get("author_name") or "").strip() or "membro"
        if uid not in counts:
            seen.append((uid, label))
        counts[uid] = counts.get(uid, 0) + 1
        last_seen_index[uid] = index

    if not seen:
        return ""

    total = len(rows)
    lines = [f"PESSOAS NA CONVERSA AGORA (canal único, {total} mensagens recentes):"]

    for uid, label in seen:
        mark = " <== é quem acabou de falar com você" if uid == current_user_id else ""
        lines.append(f"- {label}: {counts[uid]} mensagem(ns) recente(s){mark}")

    others = [label for uid, label in seen if uid != current_user_id]
    if others:
        lines.append("")
        lines.append(
            f"{name} está falando com MAIS DE UMA PESSOA nesta conversa. Trate cada uma "
            f"como indivíduo: {', '.join(others)} não é a mesma pessoa que "
            f"{current_user_name or 'quem acabou de falar'}."
        )
        lines.append(
            "- Responda a quem falou agora, mas leve em conta o que as outras pessoas disseram "
            "antes. Se alguém chegou no meio de um assunto, pode reconhecer a chegada e retomar "
            "o assunto quando fizer sentido — sem repetir tudo o que já foi dito."
        )
        lines.append(
            "- Nunca atribua a uma pessoa algo que outra disse. Se o assunto anterior era de "
            "outra pessoa, diga de quem era se for mencionar."
        )
    else:
        lines.append("")
        lines.append(
            f"Só {current_user_name or 'esta pessoa'} está falando com {name} agora. "
            "Não invente outras pessoas na conversa."
        )

    # Quem falou antes do atual e está quieto há algumas mensagens.
    recent_ids = [str(row.get("user_id") or "") for row in rows[-4:]]
    quiet = [
        label for uid, label in seen
        if uid != current_user_id and uid not in recent_ids
    ]
    if quiet:
        lines.append(
            f"- {', '.join(quiet)} participou há pouco e está em silêncio; não fale como se "
            "essa pessoa tivesse saído nem invente o que ela pensa."
        )

    return "\n".join(lines)


def relationship_band_of(relationship: dict | None) -> str:
    """Faixa da relação, importada sob demanda para não criar ciclo."""
    from relationship_engine import relationship_band
    return relationship_band(relationship)


def build_return_context(character: str, relationship: dict | None,
                         days_away: float | None) -> str:
    """Contexto de retorno com reação própria, sem culpa ou pressão por presença."""
    if days_away is None or days_away < 7:
        return ""
    key = str(character).casefold()
    name = _name(key)
    days = int(days_away)
    label = f"{days} dias" if days < 60 else f"{days // 30} mês(es)"
    row = relationship or {}
    try:
        trust = int(row.get("trust_score") or 50)
        affinity = int(row.get("affinity_score") or 50)
        respect = int(row.get("respect_score") or 50)
        comfort = int(row.get("intimacy_score") or 20)
        irritation = int(row.get("irritation_score") or 0)
    except (TypeError, ValueError):
        trust, affinity, respect, comfort, irritation = 50, 50, 50, 20, 0

    line = (
        f"RETORNO: esta pessoa ficou {label} sem conversar com {name}. "
        "Reconheça o retorno de maneira natural, sem cobrança, culpa, chantagem emocional "
        "ou suposições sobre o que aconteceu. Não exija explicações."
    )
    close = trust >= 58 and affinity >= 60 or (respect >= 70 and comfort >= 40)
    if key == "rem":
        if close and irritation < 45:
            line += " Rem pode demonstrar preocupação discreta e dizer que é bom vê-la de volta, sem dramatizar a ausência."
        else:
            line += " Rem pode cumprimentar com delicadeza e perguntar como a pessoa está, sem presumir proximidade."
    elif key == "ram":
        if affinity >= 60 and irritation < 45:
            line += " Ram pode usar ironia leve e fazer uma provocação curta sobre o sumiço, deixando claro pelo tom que é brincadeira e sem exigir justificativa."
        else:
            line += " Ram pode notar o intervalo com uma observação seca e irônica, mantendo a distância que a relação atual pede."
    elif key == "echidna":
        line += " Echidna pode demonstrar curiosidade sobre o que mudou nesse intervalo e fazer uma pergunta aberta, sem pressionar."
    elif key == "shaula":
        if affinity >= 55 or comfort >= 45:
            line += " Shaula pode reagir com entusiasmo ao reencontro e dizer que é bom ter a pessoa de volta, sem cobrar atenção."
        else:
            line += " Shaula pode receber a pessoa com energia e curiosidade, mas sem fingir uma proximidade ainda não construída."
    if irritation >= 45:
        line += " Como existe irritação recente, não trate o retorno como reconciliação automática."
    return line


def build_gifts_context(character: str, gifts, days_to_birthday: int | None = None) -> str:
    """Presentes que a pessoa deu: ela deve lembrar deles de vez em quando.

    Sem isso, `/presente` grava numa tabela que ninguém nunca lê.
    """
    rows = [row for row in (gifts or []) if str(row.get("item") or "").strip()]
    name = _name(character)
    lines = []
    if rows:
        lines.append(f"PRESENTES QUE ESTA PESSOA JÁ DEU A {name.upper()}:")
        for row in rows[:3]:
            item = str(row.get("item") or "").strip()[:60]
            note = str(row.get("note") or "").strip()[:80]
            quando = str(row.get("created_at") or "")[:10]
            trecho = f"- {item}"
            if quando:
                trecho += f" (recebido em {quando})"
            if note:
                trecho += f" — bilhete: \"{note}\""
            lines.append(trecho)
        lines.append(
            f"{name} pode mencionar UM desses presentes por conta própria, com naturalidade, "
            "quando couber na conversa — nunca liste todos nem repita o mesmo em toda mensagem. "
            "Trate como coisa que ela guarda, não como inventário."
        )
    if days_to_birthday is not None:
        if days_to_birthday == 0:
            lines.append(
                f"HOJE É O ANIVERSÁRIO DE {name.upper()}. Se a pessoa ainda não deu nada, "
                "ela pode comentar isso à maneira dela: Rem com delicadeza, Ram com ironia."
            )
        elif 0 < days_to_birthday <= 7:
            lines.append(
                f"O aniversário de {name} é em {days_to_birthday} dia(s). "
                "Ela pode dar uma indireta discreta, no máximo uma vez."
            )
    return "\n".join(lines)


def build_irritation_context(character: str, relationship: dict | None) -> str:
    """Quando a irritação está alta, a personagem pode recusar conversa."""
    irritation = int((relationship or {}).get("irritation_score") or 0)
    if irritation < 70:
        return ""
    name = _name(character)
    if str(character).casefold() == "rem":
        return (
            f"IMPACIÊNCIA ALTA ({irritation}/100): {name} está magoada e sem paciência. "
            "Pode dizer com educação que prefere conversar depois, ou responder de forma "
            "mais curta e direta que o normal. Não finja que está tudo bem; também não "
            "ataque. Se a pessoa insistir com desrespeito, encerre a conversa com firmeza."
        )
    if str(character).casefold() == "shaula":
        return (
            f"IMPACIÊNCIA ALTA ({irritation}/100): {name} está magoada e emburrada. "
            "Pode reclamar, fazer bico e dizer que não quer conversar agora. "
            "Continua falando do jeito dela, sem ficar fria ou formal."
        )
    return (
        f"IMPACIÊNCIA ALTA ({irritation}/100): {name} está sem paciência de verdade. "
        "Pode recusar a conversa de forma explícita e seca, do tipo 'não estou com "
        "paciência agora'. Não prolongue, não explique demais e não peça desculpas por isso."
    )


def build_sister_attention_context(character: str, talked_to_sister_today: bool) -> str:
    """A irmã falou com a mesma pessoa hoje: uma pode cobrar atenção."""
    if not talked_to_sister_today or str(character).casefold() not in {"rem", "ram"}:
        return ""
    if str(character).casefold() == "rem":
        return (
            "Atenção: esta pessoa já conversou com Ram hoje. Rem pode notar isso e "
            "comentar de leve, sem ciúme pesado e sem cobrar explicação."
        )
    return (
        "Atenção: esta pessoa já conversou com Rem hoje. Ram pode alfinetar isso com "
        "orgulho, como quem não se importa — mesmo se importando um pouco."
    )


def build_nickname_context(character: str, previous_name: str | None,
                           current_name: str | None) -> str:
    """A pessoa mudou de nome no servidor: ela pode comentar."""
    old = str(previous_name or "").strip()
    new = str(current_name or "").strip()
    if not old or not new or old == new:
        return ""
    if str(character).casefold() == "rem":
        return (
            f"MUDANÇA DE NOME: esta pessoa antes aparecia como \"{old}\" e agora é \"{new}\". "
            "Rem pode comentar isso uma vez, com curiosidade gentil."
        )
    if str(character).casefold() in {"echidna", "shaula"}:
        return (
            f"MUDANÇA DE NOME: esta pessoa antes aparecia como \"{old}\" e agora é \"{new}\". "
            f"{_name(character)} pode comentar isso uma vez, do jeito dela."
        )
    return (
        f"MUDANÇA DE NOME: esta pessoa antes aparecia como \"{old}\" e agora é \"{new}\". "
        "Ram pode comentar com um alfinete seco, como quem achou a mudança desnecessária."
    )


def build_channel_group_context(character: str, members, current_user_id) -> str:
    """Quem costuma conversar neste canal, além de quem está falando agora."""
    rows = [row for row in (members or [])
            if str(row.get("user_id") or "") != str(current_user_id)]
    if len(rows) < 2:
        return ""
    name = _name(character)
    names = []
    for row in rows[:5]:
        label = str(row.get("user_name") or "").strip() or "membro"
        names.append(f"{label} ({int(row.get('message_count') or 0)} mensagens)")
    return (
        f"QUEM COSTUMA CONVERSAR NESTE CANAL (além de quem fala agora):\n- "
        + "\n- ".join(names)
        + f"\nIsso indica um grupo recorrente. {name} pode tratar essas pessoas com a "
        "familiaridade que já existe, sem inventar intimidade que não teve."
    )


def build_emotional_context(character: str, memories) -> str:
    """Monta o bloco de memórias emocionais sobre a pessoa."""
    rows = list(memories or [])
    if not rows:
        return ""
    name = _name(character)
    labels = {
        "afeto": "momento de afeto",
        "ofensa": "ofensa",
        "desculpa": "desculpa",
        "vulnerabilidade": "momento de vulnerabilidade",
        "orgulho": "conquista contada",
        "decepcao": "decepção",
        "brincadeira": "brincadeira",
        "ajuda": "oferta de ajuda",
        "promessa_cumprida": "promessa cumprida",
        "interesse": "atenção a uma preferência",
        "conversa_marcante": "conversa marcante",
    }
    lines = [f"MARCAS EMOCIONAIS COM ESTA PESSOA (o que {name} lembra com peso, não é pontuação):"]
    for row in rows[:5]:
        kind = labels.get(str(row.get("kind") or ""), str(row.get("kind") or "momento"))
        when = _parse_iso(row.get("created_at"))
        date_label = when.strftime("%d/%m") if when else "data não registrada"
        intensity = int(row.get("intensity") or 1)
        weight = "forte" if intensity >= 4 else "moderada" if intensity >= 2 else "leve"
        lines.append(f"- {date_label} — {kind} ({weight}): {_snippet(row.get('summary'), 180)}")
    lines.append(
        "Use isso para acertar o tom, não para cobrar. Não recite a lista nem diga que "
        "guarda registros: fale como lembrança natural."
    )
    return "\n".join(lines)


def build_consequences_context(character: str, stored, relationship) -> str:
    """Consequências duradouras: as gravadas no banco e as derivadas da faixa."""
    name = _name(character)
    lines: list[str] = []

    for row in list(stored or [])[:5]:
        text = _snippet(row.get("consequence"), 220)
        if text:
            lines.append(f"- {text}")

    for text in consequences_from_relationship(character, relationship):
        if text not in lines:
            lines.append(f"- {text}")

    if not lines:
        return ""
    header = (
        f"CONSEQUÊNCIAS DURADOURAS NA RELAÇÃO COM ESTA PESSOA "
        f"(postura que {name} mantém, não é para ser anunciada):"
    )
    return "\n".join([header] + lines)


def build_threads_context(character: str, threads) -> str:
    """Assuntos que ficaram em aberto com esta pessoa."""
    rows = list(threads or [])
    if not rows:
        return ""
    name = _name(character)
    lines = [f"ASSUNTOS EM ANDAMENTO COM ESTA PESSOA (retome quando couber, sem forçar):"]
    for row in rows[:4]:
        touched = _parse_iso(row.get("last_touched_at"))
        when = touched.strftime("%d/%m") if touched else "antes"
        detail = _snippet(row.get("detail"), 140)
        line = f"- {_snippet(row.get('topic'), 140)} (última vez {when})"
        if detail:
            line += f" — contexto: {detail}"
        lines.append(line)
    lines.append(
        f"Se {name} retomar, faça isso como quem continuava a conversa. Se a pessoa mudou "
        "de assunto, não insista."
    )
    return "\n".join(lines)


def build_conversation_context(character, current_user_id, current_user_name,
                               channel_rows, relationship=None, memories=None,
                               threads=None, consequences=None,
                               days_away=None, channel_members=None, gifts=None,
                               days_to_birthday=None,
                               talked_to_sister_today=False,
                               previous_name=None, current_name=None) -> str:
    """Junta todos os blocos em um único texto, omitindo o que estiver vazio."""
    blocks = [
        build_presence_context(character, channel_rows, current_user_id, current_user_name),
        build_channel_group_context(character, channel_members, current_user_id),
        build_return_context(character, relationship, days_away),
        build_irritation_context(character, relationship),
        build_sister_attention_context(character, talked_to_sister_today),
        build_nickname_context(character, previous_name, current_name),
        build_gifts_context(character, gifts, days_to_birthday),
        build_consequences_context(character, consequences, relationship),
        build_emotional_context(character, memories),
        build_threads_context(character, threads),
    ]
    return "\n\n".join(block for block in blocks if block)
