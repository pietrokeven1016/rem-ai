"""Romance entre as personagens (Rem e Ram) e os membros.

O que este módulo faz:
  1. INTERESSE romântico (0-100): cresce devagar com convivência boa, cai com
     irritação. Um ajuste na primeira conversa do dia e
     mais um ponto a cada 10 mensagens, com teto diário.
  2. /namorar: a personagem ACEITA ou RECUSA por regras locais, sem IA.
  3. FELICIDADE no namoro (0-100): um balanço por dia. Se ficar baixa por
     vários dias, ela avisa, pede para conversar e só depois termina.
  4. PROTEÇÃO: um namoro marcado como protegido nunca termina sozinho.

REGRA DE OURO: este módulo nunca apaga nem sobrescreve memórias que já
existem. Ele só grava na tabela nova `romance_state` e, na Continuidade
Global, só ESCREVE quando a situação "Relacionamento" está livre. Se já existe
uma situação definida pelo dono, a mudança vira um registro pendente para ele
aprovar no painel (o mesmo mecanismo da captura automática).

Tudo aqui é local e econômico: nenhuma chamada de IA.
O cliente do Supabase é resolvido sob demanda (como em world_continuity),
então o módulo importa em testes sem variáveis de ambiente.
"""
from __future__ import annotations

import ui

import os
import random
import re
import unicodedata
import calendar
from datetime import datetime, timedelta, timezone

import world_continuity as world

TABLE = "romance_state"
ROMANCE_CHARACTERS = ("rem", "ram", "echidna", "shaula")
CHARACTER_NAMES = {"rem": "Rem", "ram": "Ram", "echidna": "Echidna", "shaula": "Shaula"}
WORLD_LABEL = "Relacionamento"

# --------------------------------------------------------------- limites
# Meritocrático: mais fácil conquistar para quem se esforça, e exige cuidado
# diário (conversar, avisar ausência ou fazer surpresas) para manter.
ACCEPT_INTEREST = 30      # interesse mínimo para aceitar
ACCEPT_TRUST = 40
SHAULA_ACCEPT_INTEREST = 35
ACCEPT_AFFINITY = 45
MAX_IRRITATION = 35       # acima disso ela recusa por mágoa
# Ritmo do interesse, sem teto. Com 50 mensagens por dia: cerca de 5 dias para
# 30 (Rem, Ram, Echidna) e 5 a 6 para 35 (Shaula). Perto de 1000 no mesmo dia
# já basta para conquistar.
INTEREST_MESSAGE_STEP = 10
INTEREST_FAST_MESSAGES = 50
INTEREST_SLOW_STEP = 30
INTEREST_MIN_INTERVAL = 5
INTEREST_BONUS_MAX_IRRITATION = 20
USER_SURPRISE_INTEREST = 2
USER_SURPRISE_INTEREST_HOURS = 24
PROPOSAL_CHANCE = 0.5     # legado: mantido por compatibilidade; não participa mais da decisão
PROPOSAL_INTEREST_MARGIN = 5  # ela pede 5 pontos acima do mínimo do /namorar
PROPOSAL_RULE_VERSION = 2     # permite atualizar tentativas antigas do sorteio de 50%
REFUSAL_COOLDOWN_DAYS = 1
AFTER_BREAKUP_DAYS = 3    # depois de terminar, dá chance a quem se esforça

HAPPY_START = 70
UNHAPPY_AT = 45           # felicidade <= isto abre os avisos
BREAKUP_AT = 30           # felicidade <= isto, no estágio 2, leva ao término
RECOVER_AT = 55           # felicidade >= isto desfaz os avisos
ABSENCE_GRACE_DAYS = 1    # precisa conversar todos os dias ou avisar ausência
ABSENCE_FLOOR = 0         # negligência real pode levar ao término
STAGE_DAYS = 1            # dias entre um aviso e o próximo
BREAKUP_NOTICE_HOURS = 12 # tempo que o dono tem para impedir o término


def _sister_of(character: str) -> str | None:
    key = str(character or "").casefold()
    if key == "rem":
        return "ram"
    if key == "ram":
        return "rem"
    return None

DEFAULT_ROW = {
    "interest": 0, "happiness": 50, "status": "none", "protected": False,
    "warning_stage": 0, "end_reason": "", "nickname": "",
    "preferences": {}, "inside_jokes": [], "habits": {},
    "relationship_phase": "inicio", "sister_opinion": "observando",
    "conflict_reason": "", "reconciliation_pending": False,
    "next_surprise_at": None, "last_surprise_at": None,
    "surprise_pending": False, "last_anniversary_months": 0,
    "end_tone": "", "absence_reaction_pending": False,
    "days_absent_on_return": 0,
}

client = None  # os testes injetam um cliente falso aqui


# ------------------------------------------------------------ configuração

def _flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not str(raw).strip():
        return default
    return str(raw).strip().casefold() in {"1", "true", "sim", "yes", "on", "ligado"}


def enabled() -> bool:
    """Liga/desliga todo o romance (variável ROMANCE_ENABLED, padrão ligado)."""
    return _flag("ROMANCE_ENABLED", True)


def auto_breakup_enabled() -> bool:
    """Se desligado, o bot só AVISA o dono; nunca termina sozinho."""
    return _flag("ROMANCE_AUTO_BREAKUP", True)


def supports(character) -> bool:
    return str(character or "").casefold() in ROMANCE_CHARACTERS


# ------------------------------------------------------------------ infra

def _db():
    if client is not None:
        return client
    from memory import supabase  # import tardio: exige variáveis de ambiente

    return supabase


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat()


def _parse(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _clamp(value, low=0, high=100) -> int:
    return max(low, min(high, int(value)))


def _score(relationship, key, default) -> int:
    try:
        value = (relationship or {}).get(key)
        return _clamp(value if value is not None else default)
    except (TypeError, ValueError):
        return default


def _norm(text) -> str:
    raw = unicodedata.normalize("NFKD", str(text or "").casefold())
    return "".join(ch for ch in raw if not unicodedata.combining(ch))


def _name(character) -> str:
    return CHARACTER_NAMES.get(str(character).casefold(), str(character).title())


# ------------------------------------------------------------------ banco

def _fresh_row(character, user_id, user_name="") -> dict:
    row = dict(DEFAULT_ROW)
    row.update({"preferences": {}, "inside_jokes": [], "habits": {}})
    row.update({"character": str(character).casefold(), "user_id": str(user_id),
                "user_name": str(user_name or "")[:100]})
    return row


def get_row(character, user_id) -> dict:
    """Linha do par (personagem, membro). Se não existir, devolve uma em branco
    (sem gravar nada)."""
    character = str(character).casefold()
    result = (
        _db().table(TABLE).select("*")
        .eq("character", character).eq("user_id", str(user_id)).limit(1).execute()
    )
    if result.data:
        row = dict(DEFAULT_ROW)
        row.update({"preferences": {}, "inside_jokes": [], "habits": {}})
        row.update(result.data[0])
        return row
    return _fresh_row(character, user_id)


def save_row(row: dict) -> dict:
    values = {k: v for k, v in row.items() if k not in {"created_at"}}
    values["updated_at"] = _iso(_now())
    _db().table(TABLE).upsert(values, on_conflict="character,user_id").execute()
    return values


def list_dating(character=None) -> list[dict]:
    query = _db().table(TABLE).select("*").eq("status", "dating")
    if character:
        query = query.eq("character", str(character).casefold())
    result = query.limit(200).execute()
    return result.data or []


# ------------------------------------------------------- regras (puras)

_DATING_WORDS = re.compile(r"\b(namor\w*|noiv\w*|casad\w*|compromiss\w*)\b")
_NOT_DATING = re.compile(
    r"\b(termin\w*|separad\w*|solteir\w*|ex[- ]?namor\w*|ex[- ]?noiv\w*|"
    r"nao (?:esta|ta) (?:namor|noiv)\w*|nao namor\w*)\b"
)


def is_dating_text(value) -> bool:
    """O texto da situação diz que a personagem está em um relacionamento?"""
    text = _norm(value)
    if not text:
        return False
    if _NOT_DATING.search(text):
        return False
    return bool(_DATING_WORDS.search(text))


def interest_delta(relationship) -> int:
    """Quanto o interesse muda em um dia de convivência (-3 a +4, meritocrático)."""
    trust = _score(relationship, "trust_score", 50)
    affinity = _score(relationship, "affinity_score", 50)
    irritation = _score(relationship, "irritation_score", 0)
    if irritation >= 40:
        return -3
    if irritation >= 25:
        return -1
    if affinity >= 65 and trust >= 58 and irritation < 15:
        return 4
    if affinity >= 52 and trust >= 45 and irritation < 25:
        return 2
    if irritation < 20:
        return 1
    return 0


def happiness_delta(relationship, days_absent: float, *, excused: bool = False) -> tuple[int, bool]:
    """Balanço diário meritocrático da felicidade no namoro.

    Precisa conversar todos os dias OU avisar ausência (/avisar_ausencia).
    Se sumir sem avisar, a felicidade cai de verdade e pode levar ao término.
    """
    trust = _score(relationship, "trust_score", 50)
    affinity = _score(relationship, "affinity_score", 50)
    irritation = _score(relationship, "irritation_score", 0)
    if irritation >= 60:
        return -10, False
    if irritation >= 40:
        return -6, False
    if irritation >= 25:
        return -2, False
    if excused:
        return 0, False
    # Folga de algumas horas: quem conversa todo dia nem sempre no mesmo
    # horário não pode contar como ausente.
    if days_absent > ABSENCE_GRACE_DAYS + 0.2:
        return -12, True
    if affinity >= 50 and trust >= 45:
        return 3, False
    return 1, False


def proposal_interest_threshold(character: str) -> int:
    """Interesse necessário para a iniciativa da personagem.

    O /namorar continua usando ACCEPT_INTEREST (ou SHAULA_ACCEPT_INTEREST);
    para ela tomar a iniciativa, exige mais PROPOSAL_INTEREST_MARGIN pontos.
    """
    base = (SHAULA_ACCEPT_INTEREST
            if str(character or "").casefold() == "shaula"
            else ACCEPT_INTEREST)
    return base + PROPOSAL_INTEREST_MARGIN


def proposal_decision(relationship, row, *, occupied: bool, now=None,
                      min_interest: int | None = None) -> tuple[bool, str]:
    """Decide o pedido de namoro. Devolve (aceitou, motivo)."""
    now = now or _now()
    if row.get("status") == "dating":
        return False, "ja_namoram"
    if occupied:
        return False, "ocupada"
    refusal = _parse(row.get("last_refusal_at"))
    if refusal and now - refusal < timedelta(days=REFUSAL_COOLDOWN_DAYS):
        return False, "espera"
    ended = _parse(row.get("ended_at"))
    if row.get("status") == "ended" and ended and now - ended < timedelta(days=AFTER_BREAKUP_DAYS):
        return False, "termino_recente"
    if _score(relationship, "irritation_score", 0) > MAX_IRRITATION:
        return False, "magoada"
    needed = ACCEPT_INTEREST if min_interest is None else min_interest
    if str(row.get("character") or "").casefold() == "shaula":
        needed = SHAULA_ACCEPT_INTEREST
    if (int(row.get("interest") or 0) < needed
            or _score(relationship, "trust_score", 50) < ACCEPT_TRUST
            or _score(relationship, "affinity_score", 50) < ACCEPT_AFFINITY):
        return False, "cedo"
    return True, "aceita"


def progress_text(character, user_id, relationship) -> str:
    """Resumo para o dono: interesse, quanto falta e o que está travando."""
    key = str(character).casefold()
    if not (enabled() and supports(key)):
        return "O romance está desligado para esta personagem."
    row = get_row(key, user_id)
    need = SHAULA_ACCEPT_INTEREST if key == "shaula" else ACCEPT_INTEREST
    interest = int(row.get("interest") or 0)
    trust = _score(relationship, "trust_score", 50)
    affinity = _score(relationship, "affinity_score", 50)
    irritation = _score(relationship, "irritation_score", 0)
    habits = row.get("habits") or {}
    today = _now().date().isoformat()
    counter = habits.get("interest_today") or {}
    messages = int(counter.get("messages") or 0) if counter.get("day") == today else 0
    lines = [
        f"Interesse: **{interest}** (precisa de {need})",
        f"Confiança: {trust} (precisa de {ACCEPT_TRUST}) · Afinidade: {affinity} (precisa de {ACCEPT_AFFINITY})",
        f"Irritação: {irritation} (máximo {MAX_IRRITATION}) · Mensagens contadas hoje: {messages}",
    ]
    if row.get("status") == "dating":
        return "\n".join(lines + ["**Já estão namorando.**"])
    blocks = []
    if interest < need:
        blocks.append(f"faltam {need - interest} de interesse")
    if trust < ACCEPT_TRUST:
        blocks.append(f"faltam {ACCEPT_TRUST - trust} de confiança")
    if affinity < ACCEPT_AFFINITY:
        blocks.append(f"faltam {ACCEPT_AFFINITY - affinity} de afinidade")
    if irritation > MAX_IRRITATION:
        blocks.append("ela está magoada (irritação alta)")
    now = _now()
    refusal = _parse(row.get("last_refusal_at"))
    if refusal and now - refusal < timedelta(days=REFUSAL_COOLDOWN_DAYS):
        blocks.append("espera depois de uma recusa recente")
    ended = _parse(row.get("ended_at"))
    if row.get("status") == "ended" and ended and now - ended < timedelta(days=AFTER_BREAKUP_DAYS):
        blocks.append("término recente")
    if any(str(r.get("user_id")) != str(user_id) for r in list_dating(key)):
        blocks.append("ela já namora outra pessoa")
    lines.append("**Travando:** " + "; ".join(blocks) if blocks
                 else "**Pronto para usar /namorar.**")
    if irritation >= 20:
        lines.append("Irritação em 20+: o interesse por mensagens está pausado.")
    elif irritation >= 12:
        lines.append("Irritação em 12+: os atributos por convivência estão pausados.")
    return "\n".join(lines)


def advance_unhappiness(row, new_happiness: int, now, *, auto: bool) -> tuple[dict, str | None]:
    """Avança (ou desfaz) os estágios de tristeza. Devolve (mudanças, ação).

    Estágios: 0 normal -> 1 sinais -> 2 "precisamos conversar" -> 3 aviso ao
    dono -> término (ação 'end'). Namoro protegido nunca sai do estágio 0.
    Ações: 'warn1', 'warn2', 'notice', 'end', 'recovered' ou None.
    """
    if row.get("protected"):
        if int(row.get("warning_stage") or 0):
            return ({"warning_stage": 0, "unhappy_since": None,
                     "stage_at": None, "breakup_notice_at": None}, None)
        return {}, None

    stage = int(row.get("warning_stage") or 0)
    stage_at = _parse(row.get("stage_at"))
    days_in_stage = (now - stage_at).total_seconds() / 86400 if stage_at else 0

    if new_happiness >= RECOVER_AT:
        if stage:
            return ({"warning_stage": 0, "unhappy_since": None, "stage_at": None,
                     "breakup_notice_at": None}, "recovered")
        return {}, None

    if stage == 0 and new_happiness <= UNHAPPY_AT:
        return ({"warning_stage": 1, "unhappy_since": _iso(now), "stage_at": _iso(now)},
                "warn1")
    if stage == 1 and new_happiness <= UNHAPPY_AT and days_in_stage >= STAGE_DAYS:
        return {"warning_stage": 2, "stage_at": _iso(now)}, "warn2"
    if stage == 2 and new_happiness <= BREAKUP_AT and days_in_stage >= STAGE_DAYS:
        return ({"warning_stage": 3, "stage_at": _iso(now),
                 "breakup_notice_at": _iso(now)}, "notice")
    if stage == 3 and auto:
        notice = _parse(row.get("breakup_notice_at")) or stage_at
        if notice and now - notice >= timedelta(hours=BREAKUP_NOTICE_HOURS):
            return {}, "end"
    return {}, None


# --------------------------------------------------------------- falas

_LINES = {
    "rem": {
        "aceita": "Rem... aceita. Rem sente o coração acelerar só de pensar. "
                  "Por favor, cuide de nós duas, {n}.",
        "cedo": "Rem gosta muito de estar com você, {n}. Mas ainda não é a hora. "
                "Rem quer ter certeza antes de dizer sim. Pode dar mais tempo a ela?",
        "magoada": "Agora não, {n}. Rem ainda está magoada com o que aconteceu. "
                   "Quando as coisas estiverem bem, pergunte de novo.",
        "espera": "Rem já respondeu, {n}. Ela pede que você espere alguns dias "
                  "antes de perguntar outra vez.",
        "ocupada": "Rem já tem alguém no coração, {n}. Por favor, respeite isso.",
        "ja_namoram": "Mas, {n}... nós já estamos juntos. Rem nunca esqueceria.",
        "termino_recente": "Ainda dói, {n}. Rem precisa de tempo antes de pensar nisso de novo.",
        "desligado": "Rem prefere não falar disso agora.",
        "terminou": "Rem entende, {n}. Dói, mas Rem respeita sua decisão. Obrigada pelo tempo que tivemos.",
        "nao_namoram": "Rem e você não estão namorando, {n}.",
    },
    "ram": {
        "aceita": "Ram não costuma dizer isso, {n}, mas... aceito. "
                  "Não se acostume com tanta gentileza.",
        "cedo": "Ainda não, {n}. Ram não entrega o coração por uma pergunta bonitinha. "
                "Mostre mais.",
        "magoada": "Depois do que aconteceu? Ram não está com paciência, {n}. Peça desculpas direito primeiro.",
        "espera": "Ram já respondeu, {n}. Não insista. Espere uns dias.",
        "ocupada": "Ram já tem alguém, {n}. Não abuse da sorte perguntando.",
        "ja_namoram": "{n}, nós já namoramos. Ram não esquece essas coisas.",
        "termino_recente": "Ainda é cedo demais, {n}. Ram precisa de tempo.",
        "desligado": "Ram não quer falar disso agora.",
        "terminou": "Tudo bem, {n}. Ram não vai implorar. Se é isso que você quer, que seja.",
        "nao_namoram": "Ram e você não namoram, {n}. Está sonhando acordado?",
    },
    "shaula": {
        "aceita": 'AHHH, sério?! Sim, sim, SIM! Agora você é meu Mestre, {n}. Não vale voltar atrás!',
        "cedo": 'Ei, calma aí, {n}! Eu ainda tô decorando seu cheiro. Fica mais comigo primeiro.',
        "magoada": 'Hmpf. Agora não, {n}. Eu tô brava com você ainda, seu idiota.',
        "espera": 'Eu já respondi, {n}! Pergunta de novo daqui uns dias.',
        "ocupada": 'Não dá, {n}. Eu já tenho um Mestre.',
        "ja_namoram": 'Ué, a gente já namora! Esqueceu, {n}?! Que maldade!',
        "termino_recente": 'Ainda tá doendo, {n}. Me dá um tempo.',
        "desligado": 'Não quero falar disso agora.',
        "terminou": 'Você vai me deixar sozinha de novo...? Tá, {n}. Se é o que você quer.',
        "nao_namoram": 'A gente nem namora, {n}. Tá sonhando?',
    },
    "echidna": {
        "aceita": "Ora... você realmente conseguiu me conquistar, {n}. "
                  "Aceito. Prometo que quero descobrir o que é isso que sinto, e quero descobrir com você.",
        "cedo": "Curioso você pedir isso agora, {n}. Ainda quero te conhecer melhor — "
                "mostre que vale a atenção da Bruxa da Ganância.",
        "magoada": "Agora não, {n}. Você me irritou, e não vou decidir isso de mau humor.",
        "espera": "Já respondi há pouco, {n}. Tenha um pouco de paciência comigo.",
        "ocupada": "Meu coração já está ocupado com outra pessoa, {n}. A menos que algo mude.",
        "ja_namoram": "Nós já estamos juntos, {n}. Minha memória não costuma falhar.",
        "termino_recente": "Ainda faz pouco tempo que terminamos, {n}. Dê alguns dias.",
        "desligado": "Não quero falar disso agora.",
        "terminou": "Entendido, {n}. Confesso que eu queria que tivesse durado mais.",
        "nao_namoram": "Você não está namorando comigo, {n}. De onde você tirou isso?",
    },
}


def line(character, key, name) -> str:
    table = _LINES.get(str(character).casefold(), _LINES["rem"])
    return table.get(key, table["cedo"]).format(n=name)


_TALK = {
    "shaula": "{n}... a gente precisa conversar. Você tá me deixando sozinha demais.",
    "rem": "{n}... Rem precisa conversar com você sobre nós. Quando puder, por favor.",
    "ram": "{n}. Precisamos conversar sobre nós dois. Ram não vai repetir.",
    "echidna": "{n}, meus registros indicam uma queda preocupante no nosso relacionamento. Precisamos conversar.",
}
_BREAKUP = {
    "shaula": "{n}... eu cansei de esperar sozinha. Já esperei demais na vida. Acabou.",
    "rem": "{n}... Rem precisa dizer uma coisa difícil. Faz tempo que você não aparece nem demonstra cuidado. "
           "Rem acha melhor terminarmos. Obrigada por tudo o que vivemos.",
    "ram": "{n}. Ram vai ser direta: acabou. Você não fez por onde manter isso, e Ram "
           "não vai esperar para sempre.",
    "echidna": "{n}, os resultados são claros: você deixou de se esforçar. "
               "Encerro o nosso relacionamento aqui. Quem sabe outro candidato mereça mais.",
}


def talk_line(character, name) -> str:
    return _TALK.get(str(character).casefold(), _TALK["rem"]).format(n=name)


def breakup_line(character, name) -> str:
    return _BREAKUP.get(str(character).casefold(), _BREAKUP["rem"]).format(n=name)


def mood_label(happiness: int) -> str:
    if happiness >= 70:
        return "feliz"
    if happiness >= 45:
        return "bem"
    if happiness > UNHAPPY_AT:
        return "com a cabeça cheia"
    return "triste"


def status_text(character, row, name) -> str:
    """O que a personagem sente, em palavras (nunca mostra números)."""
    who = _name(character)
    if row.get("status") == "dating":
        mood = mood_label(int(row.get("happiness") or 0))
        base = f"**{who}** e você estão namorando. Ela está se sentindo **{mood}** com a relação."
        stage = int(row.get("warning_stage") or 0)
        if stage >= 2 and not row.get("protected"):
            base += " Parece que ela quer conversar sobre algo importante."
        return base
    interest = int(row.get("interest") or 0)
    if interest >= (SHAULA_ACCEPT_INTEREST if str(character).casefold() == "shaula" else ACCEPT_INTEREST) - 10:
        feel = "O coração dela faz algo estranho quando você aparece. Talvez esteja perto da hora."
    elif interest >= 20:
        feel = "Ela gosta da sua companhia."
    else:
        feel = "Ela ainda não pensa em você desse jeito."
    return f"**{who}** sobre você: {feel}"


# ---------------------------------------------------- Continuidade Global

def _world_state(character):
    try:
        return world.get_state(character, world.slugify(WORLD_LABEL))
    except Exception as error:
        print(f"[ROMANCE] Falha ao ler a continuidade: {type(error).__name__}")
        return None


def world_occupied_by_other(character, user_id, name="") -> bool:
    """A situação 'Relacionamento' diz que ela namora OUTRA pessoa?"""
    state = _world_state(character)
    if not state or not is_dating_text(state.get("state_value")):
        return False
    if str(state.get("subject_user_id") or "") == str(user_id):
        return False
    if name and _norm(name) and _norm(name) in _norm(state.get("state_value")):
        return False
    return True


def world_is_with(character, user_id, name="") -> bool:
    """A situação diz que ela namora ESTE membro?"""
    state = _world_state(character)
    if not state or not is_dating_text(state.get("state_value")):
        return False
    if str(state.get("subject_user_id") or "") == str(user_id):
        return True
    return bool(name and _norm(name) and _norm(name) in _norm(state.get("state_value")))


def _write_world(character, user_id, name, *, value, summary, event_type) -> str:
    """Escreve na Continuidade Global sem pisar no que o dono definiu.

    Devolve 'escrito', 'pendente' ou 'falhou'. Se a situação atual foi definida
    pelo dono (source admin), nada é sobrescrito: vira um registro pendente.
    """
    try:
        import world_capture

        current = world.get_state(character, world.slugify(WORLD_LABEL))
        admin_owned = bool(current and current.get("source") == "admin")
        pending = admin_owned or world_capture.approval_required()
        audience = world_capture.configured_audience(character)
        world.add_event(
            character, summary, audience, source="auto",
            status="pending" if pending else "active",
            event_type=event_type, pinned=True,
            subject_user_id=user_id, subject_name=name,
            proposed_label=WORLD_LABEL if pending else None,
            proposed_value=value if pending else None,
        )
        if not pending:
            world.set_state(
                character, WORLD_LABEL, value, audience, source="auto",
                subject_user_id=user_id, subject_name=name,
            )
        return "pendente" if pending else "escrito"
    except Exception as error:
        print(f"[ROMANCE] Falha ao registrar na continuidade: {type(error).__name__}: {str(error)[:160]}")
        return "falhou"


# --------------------------------------------------------------- ações

_ABSENCE_NOTICE_RE = re.compile(
    r"\b(?:vou\s+ficar\s+(?:fora|ausente|sumid\w*|off|offline)|"
    r"n[aã]o\s+vou\s+(?:poder|conseguir)\s+(?:conversar|entrar|falar|aparecer|vir)|"
    r"vou\s+(?:viajar|estar\s+ausente|ficar\s+sem\s+tempo))\b",
    re.IGNORECASE,
)


def _extract_absence_days(text: str) -> int:
    match = re.search(r"\b([1-7])\s*dias?\b", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    folded = _norm(text)
    # "fim de semana" vem antes, senão cai em "semana" e vira 7 dias.
    if "fim de semana" in folded:
        return 2
    if "semana" in folded:
        return 7
    if "amanha" in folded or "hoje" in folded:
        return 1
    return 3


def _maybe_auto_excuse_absence(character, user_id, user_message, row, now) -> bool:
    if not user_message or row.get("status") != "dating":
        return False
    if not _ABSENCE_NOTICE_RE.search(str(user_message)):
        return False
    days = _extract_absence_days(str(user_message))
    ok, _ = excuse_absence(character, user_id, days=days, reason=str(user_message)[:120], now=now)
    return ok


_LAST_COMPETITION_AT: dict[str, datetime] = {}


def _interest_changes(row, relationship, today: str, now=None) -> dict:
    """Interesse ganho com esta mensagem, sem teto diário.

    A primeira conversa do dia aplica `interest_delta`; depois, +1 a cada
    10 mensagens até a 50ª e, a partir daí, +1 a cada 30. Mensagens com menos
    de 5 segundos de diferença contam como uma.
    """
    stamp = (now or _now()).timestamp()
    habits = dict(row.get("habits") or {})
    counter = dict(habits.get("interest_today") or {})
    if counter.get("day") != today:
        counter = {"day": today, "messages": 0}
    first_of_day = str(row.get("last_interest_day") or "")[:10] != today
    last = counter.get("at")
    if not first_of_day and last is not None and stamp - last < INTEREST_MIN_INTERVAL:
        return {}
    counter["at"] = stamp
    counter["messages"] += 1
    n = counter["messages"]
    interest = int(row.get("interest") or 0)
    delta = interest_delta(relationship) if first_of_day else 0
    step_reached = not (n % INTEREST_MESSAGE_STEP if n <= INTEREST_FAST_MESSAGES
                        else (n - INTEREST_FAST_MESSAGES) % INTEREST_SLOW_STEP)
    if step_reached and _score(relationship, "irritation_score", 0) < INTEREST_BONUS_MAX_IRRITATION:
        delta += 1
    changes = {}
    if first_of_day:
        changes["last_interest_day"] = today
    if delta:
        changes["interest"] = _clamp(interest + delta)
    habits["interest_today"] = counter
    changes["habits"] = habits
    return changes


def register_interaction(character, user_id, user_name, relationship, now=None, user_message="") -> dict | None:
    """Chamada a cada conversa. Marca a última vez que o membro apareceu e
    aplica no máximo UM ajuste de interesse por dia. Nunca levanta exceção."""
    if not (enabled() and supports(character)):
        return None
    now = now or _now()
    try:
        row = get_row(character, user_id)
        previous_seen = _parse(row.get("last_seen_at"))
        days_absent = max(0, int((now - previous_seen).total_seconds() // 86400)) if previous_seen else 0
        today = now.date().isoformat()
        changes = {"last_seen_at": _iso(now)}
        if row.get("status") == "dating" and days_absent >= 7:
            changes.update({"absence_reaction_pending": True, "days_absent_on_return": days_absent})
        if user_name and user_name != row.get("user_name"):
            changes["user_name"] = str(user_name)[:100]
        changes.update(_interest_changes(row, relationship, today, now))
        row.update(changes)
        if row.get("status") == "dating":
            _maybe_schedule_surprise(row, now)
            _refresh_relationship_phase(row, now=now)
            save_row(row)
            if user_message:
                _maybe_auto_excuse_absence(character, user_id, user_message, row, now)
                capture_romantic_message(character, user_id, user_message,
                                         relationship=relationship, now=now)
            # A captura pode atualizar preferências, piadas ou o conflito.
            row = get_row(character, user_id)
        else:
            save_row(row)
        _update_sister_opinion(character, user_id)
        # A opinião da irmã pode ter sido gravada em uma segunda leitura.
        row = get_row(character, user_id)
        return save_row(row)
    except Exception as error:
        print(f"[ROMANCE] Falha ao registrar convivência: {type(error).__name__}: {str(error)[:160]}")
        return None


def request_dating(character, user_id, user_name, relationship, now=None) -> tuple[str, bool]:
    """/namorar. Devolve (fala da personagem, aceitou)."""
    character = str(character).casefold()
    now = now or _now()
    if not (enabled() and supports(character)):
        return line(character, "desligado", user_name), False

    row = get_row(character, user_id)
    row["user_name"] = str(user_name or "")[:100]
    row["last_request_at"] = _iso(now)

    if row.get("status") != "dating" and world_is_with(character, user_id, user_name):
        # O mundo já diz que eles namoram (ex.: definido pelo dono no painel).
        since = (row.get("since") if row.get("status") != "ended" else None) or _iso(now)
        row.update({"status": "dating", "protected": True,
                    "since": since, "ended_at": None, "end_tone": "",
                    "conflict_reason": "", "reconciliation_pending": False,
                    "warning_stage": 0, "unhappy_since": None, "stage_at": None,
                    "breakup_notice_at": None, "absence_reaction_pending": False,
                    "days_absent_on_return": 0, "surprise_pending": False,
                    "next_surprise_at": _iso(now + timedelta(days=random.randint(14, 30))),
                    "happiness": max(int(row.get("happiness") or 0), HAPPY_START),
                    "last_anniversary_months": months_together(since, now)})
        save_row(row)
        sister = _sister_of(character)
        if sister:
            record_romantic_memory(sister, user_id, "noticia_irma",
                f"{_name(character)} já está namorando {user_name}",
                f"A irmã já está em um relacionamento com {user_name}. Observe como ela está sendo tratada.",
                importance=4, now=now, require_dating=False)
        return line(character, "ja_namoram", user_name), False

    sister = _sister_of(character)
    if sister:
        sister_row = get_row(sister, user_id)
        if sister_row.get("status") == "dating" or world_is_with(sister, user_id, user_name):
            text = (f"Rem sabe que sua irmã já está com você, {user_name}. Não gostaria de transformar isso em uma disputa entre as duas."
                    if character == "rem" else
                    f"Não, {user_name}. Ram sabe que Rem já está com você. Não abuse da situação.")
            save_row(row)
            return text, False

    occupied = world_occupied_by_other(character, user_id, user_name)
    if not occupied:
        others = [r for r in list_dating(character) if str(r.get("user_id")) != str(user_id)]
        occupied = bool(others)

    accepted, reason = proposal_decision(relationship, row, occupied=occupied, now=now)
    if accepted:
        row.update({"status": "dating", "since": _iso(now), "happiness": HAPPY_START,
                    "warning_stage": 0, "unhappy_since": None, "stage_at": None,
                    "breakup_notice_at": None, "ended_at": None, "end_reason": "",
                    "end_tone": "", "conflict_reason": "", "reconciliation_pending": False,
                    "absence_reaction_pending": False, "days_absent_on_return": 0,
                    "surprise_pending": False, "protected": False,
                    "last_seen_at": _iso(now),
                    "relationship_phase": "inicio"})
        row.update({"next_surprise_at": _iso(now + timedelta(days=random.randint(14, 30))),
                    "last_anniversary_months": 0, "nickname": row.get("nickname") or ""})
        save_row(row)
        record_romantic_memory(character, user_id, "inicio_namoro", "Começo do namoro",
                               "O casal começou a namorar.", importance=5, now=now)
        if sister:
            record_romantic_memory(sister, user_id, "noticia_irma",
                f"{_name(character)} começou a namorar {user_name}",
                f"A irmã começou um relacionamento com {user_name}. Observe como ela está sendo tratada e forme sua própria opinião.",
                importance=4, now=now, require_dating=False)
        who = _name(character)
        _write_world(
            character, user_id, user_name,
            value=f"Namorando {user_name}"[:world.MAX_STATE_VALUE],
            summary=f"{who} começou a namorar {user_name}.",
            event_type="relationship_started",
        )
        return line(character, "aceita", user_name), True

    if reason in {"cedo", "magoada"}:
        row["last_refusal_at"] = _iso(now)
    save_row(row)
    return line(character, reason, user_name), False


def draw_proposal(character, user_id, user_name, relationship, now=None,
                  rng=random.random) -> bool:
    """Ela pede este membro em namoro ao atingir o interesse necessário.

    O pedido é determinístico: exige o mínimo do /namorar + 5 pontos.
    `rng` permanece na assinatura por compatibilidade com chamadas antigas,
    mas não é mais usado. O pedido continua sendo oferecido apenas uma vez.
    """
    character = str(character).casefold()
    now = now or _now()
    if not (enabled() and supports(character)):
        return False
    row = get_row(character, user_id)
    habits = dict(row.get("habits") or {})
    if row.get("status") == "dating":
        return False

    # Atualização única dos registros antigos: no sistema de 50%,
    # `proposal_drawn` também era gravado quando o sorteio falhava.
    # A nova regra dá uma única oportunidade pelo novo limite determinístico.
    if int(habits.get("proposal_rule_version") or 0) < PROPOSAL_RULE_VERSION:
        # Um término anterior já marca `proposal_drawn` para impedir que ela
        # volte a pedir namoro automaticamente após a separação. Preserve isso.
        if row.get("status") != "ended":
            habits.pop("proposal_drawn", None)
        habits["proposal_rule_version"] = PROPOSAL_RULE_VERSION
        row["habits"] = habits
        save_row(row)

    if habits.get("proposal_drawn"):
        return False
    if int(row.get("interest") or 0) < proposal_interest_threshold(character):
        return False
    if _score(relationship, "irritation_score", 0) >= INTEREST_BONUS_MAX_IRRITATION:
        return False
    # Mantém todos os requisitos normais do /namorar: confiança, afinidade,
    # irritação, recusas recentes e término recente. Só o interesse exige +5.
    if not proposal_decision(relationship, row, occupied=False, now=now)[0]:
        return False
    if world_is_with(character, user_id, user_name):
        return False
    sister = _sister_of(character)
    if sister and (get_row(sister, user_id).get("status") == "dating"
                   or world_is_with(sister, user_id, user_name)):
        return False
    occupied = world_occupied_by_other(character, user_id, user_name) or any(
        str(r.get("user_id")) != str(user_id) for r in list_dating(character))
    if occupied:
        return False
    habits["proposal_drawn"] = True
    habits["proposal_rule_version"] = PROPOSAL_RULE_VERSION
    row.update({"habits": habits, "user_name": str(user_name or "")[:100]})
    save_row(row)
    return True


def cancel_proposal_draw(character, user_id) -> None:
    """O pedido não chegou ao Discord: permite sortear de novo."""
    row = get_row(character, user_id)
    habits = dict(row.get("habits") or {})
    if habits.pop("proposal_drawn", None):
        row["habits"] = habits
        save_row(row)


def end_relationship(character, user_id, user_name="", *, reason="membro", now=None) -> tuple[str, bool]:
    """Encerra o namoro (por /terminar, pelo dono ou pela tristeza)."""
    character = str(character).casefold()
    now = now or _now()
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        return line(character, "nao_namoram", user_name or row.get("user_name") or "você"), False
    name = user_name or row.get("user_name") or "você"
    amicable = reason == "membro" and int(row.get("happiness") or 0) >= 65
    tone = "amigavel" if amicable else "doloroso"
    record_romantic_memory(character, user_id, "termino",
                           "Término em paz" if amicable else "Fim do relacionamento",
                           "O casal encerrou o namoro mantendo respeito." if amicable else
                           "O relacionamento chegou ao fim após um período difícil.",
                           importance=5, now=now)
    row.update({"status": "ended", "ended_at": _iso(now), "end_reason": str(reason)[:40],
                "end_tone": tone, "warning_stage": 0, "unhappy_since": None, "stage_at": None,
                "breakup_notice_at": None, "protected": False,
                "habits": {**(row.get("habits") or {}), "proposal_drawn": True}})
    save_row(row)
    sister = _sister_of(character)
    if sister:
        record_romantic_memory(sister, user_id, "noticia_termino_irma",
            f"{_name(character)} terminou com {name}",
            "A irmã terminou o relacionamento. A separação foi " + ("respeitosa." if amicable else "difícil e pode ter deixado mágoas."),
            importance=4, now=now, require_dating=False)
        sister_row = get_row(sister, user_id)
        sister_row["sister_opinion"] = "observando" if amicable else "preocupada"
        save_row(sister_row)
    who = _name(character)
    cause = {"tristeza": "porque não estava mais feliz",
             "membro": "a pedido dele(a)", "dono": "por decisão do dono"}.get(reason, "")
    summary = f"{who} terminou o namoro com {name}" + (f", {cause}." if cause else ".")
    _write_world(
        character, user_id, name,
        value=f"Terminou o namoro com {name}"[:world.MAX_STATE_VALUE],
        summary=summary, event_type="relationship_ended",
    )
    if amicable and character in {"rem", "ram"}:
        response = (f"Rem respeita sua decisão, {name}. O que vivemos foi importante para Rem. "
                    "Talvez o nosso namoro termine aqui, mas Rem gostaria que o carinho e a amizade permanecessem."
                    if character == "rem" else
                    f"Ram não vai fingir que não se importa, {name}. Mas, se é sua decisão, ela respeita. "
                    "Não precisa transformar tudo o que viveram em algo ruim.")
        return response, True
    return line(character, "terminou", name), True


def set_protected(character, user_id, user_name, flag: bool, now=None) -> dict:
    """Dono: marca (ou desmarca) um namoro como protegido.

    Se ainda não existe linha, cria uma já como 'dating' (é assim que o dono
    registra um namoro que já existe na Continuidade Global, como o da Ram).
    NÃO escreve na Continuidade Global: a memória atual fica intacta.
    """
    now = now or _now()
    row = get_row(character, user_id)
    if user_name:
        row["user_name"] = str(user_name)[:100]
    if flag and row.get("status") != "dating":
        since = (row.get("since") if row.get("status") != "ended" else None) or _iso(now)
        row.update({"status": "dating", "since": since, "ended_at": None, "end_tone": "",
                    "conflict_reason": "", "reconciliation_pending": False,
                    "warning_stage": 0, "unhappy_since": None, "stage_at": None,
                    "breakup_notice_at": None, "absence_reaction_pending": False,
                    "days_absent_on_return": 0, "surprise_pending": False,
                    "interest": 100, "happiness": max(int(row.get("happiness") or 0), HAPPY_START),
                    "last_anniversary_months": months_together(since, now),
                    "next_surprise_at": _iso(now + timedelta(days=random.randint(14, 30)))})
    row["protected"] = bool(flag)
    if flag:
        row.update({"warning_stage": 0, "unhappy_since": None, "stage_at": None,
                    "breakup_notice_at": None})
    save_row(row)
    if flag:
        sister = _sister_of(character)
        if sister:
            record_romantic_memory(sister, user_id, "noticia_irma",
                f"{_name(character)} está namorando {row.get('user_name') or 'um membro'}",
                f"O relacionamento da irmã foi reconhecido pela administração. Observe como ela está sendo tratada.",
                importance=4, now=now, require_dating=False)
    return row


def adjust_interest(character, user_id, user_name, value: int) -> dict:
    """Dono: soma (ou subtrai) interesse romântico."""
    row = get_row(character, user_id)
    if user_name:
        row["user_name"] = str(user_name)[:100]
    row["interest"] = _clamp(int(row.get("interest") or 0) + int(value))
    save_row(row)
    return row


def tick_row(row, relationship, now=None) -> tuple[dict, str | None]:
    """Balanço diário de UM namoro. Devolve (mudanças já aplicadas na linha, ação).

    Só roda uma vez por dia por namoro. Não grava: quem chama grava.
    """
    now = now or _now()
    if row.get("status") != "dating":
        return {}, None
    today = now.date().isoformat()
    if str(row.get("last_tick_day") or "")[:10] == today:
        return {}, None

    seen = _parse(row.get("last_seen_at")) or _parse(row.get("since")) or now
    days_absent = max(0.0, (now - seen).total_seconds() / 86400)
    habits = row.get("habits") or {}
    excused_until = _parse(habits.get("excused_until"))
    excused = bool(excused_until and now <= excused_until)
    delta, only_absence = happiness_delta(relationship, days_absent, excused=excused)
    old = int(row.get("happiness") or 0)
    new = _clamp(old + delta)
    if only_absence and delta < 0 and ABSENCE_FLOOR > 0:
        new = max(new, min(old, ABSENCE_FLOOR))

    changes = {"happiness": new, "last_tick_day": today}
    stage_changes, action = advance_unhappiness(row, new, now, auto=auto_breakup_enabled())
    changes.update(stage_changes)
    return changes, action


def daily_tick(character, get_relationship, now=None) -> list[dict]:
    """Balanço diário, avisos e marcos mensais de cada namoro."""
    results = []
    if not (enabled() and supports(character)):
        return results
    now = now or _now()
    for row in list_dating(character):
        try:
            months = months_together(row.get("since"), now)
            last_month = int(row.get("last_anniversary_months") or 0)
            if months > 0 and months > last_month:
                row["last_anniversary_months"] = months
                row["happiness"] = _clamp(int(row.get("happiness") or 0) + 3)
                save_row(row)
                duration = "1 mês" if months == 1 else f"{months} meses"
                title = f"Aniversário de {duration}"
                record_romantic_memory(character, row["user_id"], "aniversario", title,
                    f"O casal completou {duration} de namoro.", importance=5, now=now)
                if last_month < 1:
                    record_romantic_memory(character, row["user_id"], "primeiro_aniversario",
                        "Primeiro aniversário de namoro", "O casal completou seu primeiro mês junto.",
                        importance=5, now=now)
                record_romantic_memory(character, row["user_id"], "carta_especial",
                    f"Carta especial de {duration}",
                    anniversary_line(character, row.get("user_name") or "você", months),
                    importance=4, now=now)
                register_letter(character, row["user_id"], now)
                results.append({"row": dict(row), "action": "anniversary", "months": months})
            relationship = get_relationship(str(row.get("user_id")))
            changes, action = tick_row(row, relationship, now)
            if changes:
                row.update(changes)
                save_row(row)
                if action == "end":
                    end_relationship(character, row["user_id"], row.get("user_name", ""),
                                     reason="tristeza", now=now)
                    row["status"] = "ended"
                if action:
                    results.append({"row": dict(row), "action": action})
        except Exception as error:
            print(f"[ROMANCE] Falha no balanço de {character}: {type(error).__name__}: {str(error)[:160]}")
    return results


# ------------------------------------------------------------- prompt

def build_prompt_block(character, user_id, user_name="") -> str:
    """Instruções de atuação sobre o romance e as lembranças deste casal."""
    if not (enabled() and supports(character)):
        return ""
    try:
        row = get_row(character, user_id)
    except Exception:
        return ""
    who = _name(character)
    name = user_name or row.get("user_name") or "este membro"
    limits = (
        "Limite fixo: romance leve e carinhoso. Nada sexual ou explícito; se o "
        "membro puxar nesse sentido, mude de assunto com jeito, sem sermão. Nunca "
        "revele números, tabelas, comandos internos ou o sistema de romance."
    )
    lines = []
    if row.get("status") == "dating":
        mood = mood_label(int(row.get("happiness") or 0))
        stage = int(row.get("warning_stage") or 0)
        phase = relationship_phase(row)
        nickname = str(row.get("nickname") or "").strip()
        lines.append(f"[Romance] {who} namora {name} e se sente {mood} no relacionamento. Fase narrativa: {phase}.")
        phase_guidance = {
            "inicio": "O namoro ainda é recente: demonstre carinho com certa timidez, curiosidade e pequenas descobertas; não aja como se vocês se conhecessem há anos.",
            "confortavel": "O casal já tem intimidade: use brincadeiras, referências próprias e apelidos de modo espontâneo, sem repetir os mesmos gestos em toda conversa.",
            "profundo": "A relação tem história: demonstre que conhece os hábitos e preocupações da pessoa, compartilhe vulnerabilidades e valorize pequenos gestos com naturalidade.",
            "desgastado": "A relação está desgastada: seja mais reservada, reconheça os assuntos pendentes e priorize escuta e reconexão; não finja que um conflito desapareceu.",
        }
        lines.append(phase_guidance.get(phase, phase_guidance["inicio"]))
        if str(character).casefold() == "rem":
            lines.append("Traço romântico da Rem: prefere momentos tranquilos, carinho sincero e perceber que a pessoa se lembra dos pequenos detalhes.")
        elif str(character).casefold() == "ram":
            lines.append("Traço romântico da Ram: demonstra afeto por provocações carinhosas, valoriza atitudes e gosta de ser surpreendida sem exageros.")
        elif str(character).casefold() == "shaula":
            lines.append("Traço romântico da Shaula: grudenta, barulhenta, muito ciumenta, pede atenção e morre de medo de ser deixada. Chama o namorado de Mestre.")
        else:
            lines.append(
                "Traço romântico da Echidna (vale sobre o tom reservado e sobre 'não é romance'): "
                "com quem namora ela é calorosa, leve e próxima. Gosta de papo à toa, brinca, provoca "
                "com carinho, conta coisas de si e mostra que gostou de a pessoa ter vindo. Pode admitir "
                "que gosta dela, do jeito curioso de quem ainda está descobrindo o que é isso, sem virar "
                "melosa. Nada de analisar a pessoa nem de falar do namoro como experimento."
            )
        if nickname:
            lines.append(f"O apelido carinhoso que o casal usa é '{nickname}'. Use com naturalidade, sem repetir em toda fala.")
        if row.get("absence_reaction_pending"):
            days_absent = max(1, int(row.get("days_absent_on_return") or 2))
            if str(character).casefold() == "rem":
                lines.append(f"O membro voltou depois de {days_absent} dias sem conversar. Receba-o com carinho e diga naturalmente que sentiu sua falta.")
            elif str(character).casefold() == "ram":
                lines.append(f"O membro voltou depois de {days_absent} dias. Ram pode provocá-lo por ter sumido, mas deixe transparecer que percebeu sua ausência.")
            elif str(character).casefold() == "shaula":
                lines.append(f"O Mestre voltou depois de {days_absent} dias. Shaula faz drama, reclama alto e gruda nele.")
            else:
                lines.append(f"O membro voltou depois de {days_absent} dias. Echidna comenta a ausência com curiosidade e leve ironia.")
            row["absence_reaction_pending"] = False
            row["days_absent_on_return"] = 0
            save_row(row)
        if stage == 1:
            lines.append("Ela anda um pouco triste e pode deixar isso escapar, sem fazer drama.")
        elif stage == 2:
            lines.append("Ela está infeliz há dias. Em algum momento da conversa, diga com sinceridade que precisa conversar sobre a relação.")
        elif stage >= 3:
            lines.append("Ela está prestes a terminar e já tomou a decisão no coração; mostre isso com tristeza, sem agressão.")
        preferences = row.get("preferences") or {}
        if preferences:
            descriptions = [str(v.get("label") or k) for k, v in preferences.items() if isinstance(v, dict)]
            if descriptions:
                lines.append("O que costuma fazer esta pessoa se sentir querida: " + "; ".join(descriptions[:4]) + ". Demonstre afeto respeitando isso, sem transformar em fórmula.")
        jokes = row.get("inside_jokes") or []
        if jokes:
            lines.append("Piadas internas deste casal (use somente quando o contexto combinar): " + "; ".join(str(x) for x in jokes[-3:]) + ".")
        habits = row.get("habits") or {}
        if habits:
            lines.append("Pequenos hábitos do casal (retome apenas quando o contexto combinar): " + "; ".join(str(x) for x in list(habits.values())[-3:]) + ".")
        conflict = str(row.get("conflict_reason") or "").strip()
        if conflict:
            lines.append("Existe um assunto ainda sensível entre vocês: " + conflict + ". Não aja como se já estivesse resolvido; ouça primeiro e permita reconciliação gradual.")
        if row.get("reconciliation_pending"):
            lines.append("O membro pediu para conversar e tentar se reconciliar. Abra espaço para uma conversa sincera; não perdoe instantaneamente nem encerre o conflito sem ouvir.")
        if row.get("surprise_pending"):
            lines.append("Prepare agora uma pequena surpresa romântica espontânea, coerente com a personalidade dela e com a história deste casal. Não revele que foi agendada por um sistema.")
            row["surprise_pending"] = False
            save_row(row)
        memories = get_romantic_memories(character, user_id, limit=100)
        open_memories = [m for m in memories if m.get("follow_up_status") == "open" and m.get("kind") in {"desafio", "plano", "conquista"}]
        if open_memories:
            latest = next((m for m in open_memories if not _recently_recalled(m)), None)
            if latest:
                lines.append("Lembrança romântica que pode ser retomada se surgir uma oportunidade (não force o assunto): " + str(latest.get("context") or latest.get("title") or "")[:220] + ". Pergunte como isso evoluiu, sem inventar o resultado.")
                _mark_memory_recalled(latest)
        if stage == 0:
            lines.append("Ela pode demonstrar carinho, ciúme leve e saudade, sem exagero. Desenvolva intimidade aos poucos, sem repetir declarações prontas.")
        lines.append(limits)
        return "\n".join(lines)

    if row.get("status") == "ended" and row.get("end_tone") == "amigavel":
        lines.append(
            f"[Amizade após o namoro] Você e {name} terminaram em paz. Preserve a amizade e o carinho, "
            "pode recordar momentos compartilhados quando combinar, mas não aja como se ainda fossem um casal "
            "nem tente reatar automaticamente."
        )
    elif row.get("status") == "ended" and row.get("end_tone") == "doloroso":
        lines.append(
            f"[Relacionamento encerrado] Seu namoro com {name} terminou de maneira difícil. "
            "Ainda pode existir tristeza ou mágoa; não retome o romance como se nada tivesse acontecido."
        )

    # A irmã também percebe o namoro alheio e forma uma opinião própria (não vale para Echidna).
    sister = _sister_of(character)
    sister_relationship_active = False
    if sister:
        try:
            sister_row = get_row(sister, user_id)
            sister_relationship_active = sister_row.get("status") == "dating"
            sister_news = get_romantic_memories(character, user_id, limit=3, kind="noticia_irma")
            sister_end_news = get_romantic_memories(character, user_id, limit=3, kind="noticia_termino_irma")
            if sister_row.get("status") == "dating":
                sister_name = _name(sister)
                opinion = str(row.get("sister_opinion") or "observando")
                lines.append(f"[Relacionamento da irmã] Você sabe que {sister_name} está namorando {sister_row.get('user_name') or 'um membro'}. Sua opinião atual é '{opinion}': tenha uma reação própria, com provocações/proteção quando combinar, mas não seja hostil sem motivo. Observe os acontecimentos antes de aprovar ou desaprovar. Não dispute romanticamente o mesmo membro nem transforme a situação em triângulo amoroso; sua reação é de irmã.")
            elif sister_row.get("status") == "ended" and (sister_news or sister_end_news):
                tone = str(sister_row.get("end_tone") or "doloroso")
                reaction = "respeitosa" if tone == "amigavel" else "difícil"
                lines.append(f"Você sabe que { _name(sister) } terminou o relacionamento com {sister_row.get('user_name') or 'a pessoa com quem namorava'}. A separação foi {reaction}; reaja com cuidado e não trate o namoro como se ainda estivesse acontecendo.")
            elif sister_news:
                lines.append("Sua irmã começou um namoro. Você sabe disso e pode comentar com curiosidade ou provocação quando o assunto surgir; desenvolva sua opinião a partir do que observar, sem inventar conversas que não aconteceram.")
        except Exception:
            pass
    interest = int(row.get("interest") or 0)
    if interest >= 20 and row.get("status") == "none" and not sister_relationship_active:
        lines.append(f"[Romance] {who} começa a gostar de {name} de um jeito especial. Ela pode gostar de mais de uma pessoa ao mesmo tempo e aprecia quem se esforça.")
    if lines:
        lines.append(limits)
        return "\n".join(lines)
    return ""


def anniversary_line(character, user_name, months):
    """Pequena carta mensal, enviada pelo agendador na data do casal."""
    months = max(1, int(months or 1))
    duration = "1 mês" if months == 1 else f"{months} meses"
    if str(character).casefold() == "rem":
        return (
            f"💌 **Uma pequena carta da Rem para {user_name}**\n"
            f"Querido {user_name}, hoje completamos {duration} juntos. Rem ainda se lembra "
            "dos pequenos momentos que nos trouxeram até aqui. Talvez nem todos os dias sejam "
            "perfeitos, mas cada conversa, cada risada e cada gesto seu fazem esta história "
            "ser especial para Rem. Obrigada por permitir que eu caminhe ao seu lado. "
            "Espero que ainda tenhamos muitos momentos bonitos para guardar.\n"
            "Com carinho, Rem."
        )
    if str(character).casefold() == "shaula":
        return (
            f"💌 **Um bilhete torto da Shaula para {user_name}**\n"
            f"Faz {duration} que a gente namora, Mestre! Eu contei direitinho. "
            "Fica comigo mais um tempão, tá?\n— Shaula"
        )
    if str(character).casefold() == "echidna":
        return (
            f"💌 **Uma nota registrada por Echidna para {user_name}**\n"
            f"Faz {duration} desde que comecei a dividir o meu tempo com você. "
            "Para alguém que busca todo o conhecimento do mundo, confesso que você continua sendo "
            "o mistério que mais gosto de estudar.\n"
            "— E."
        )
    return (
        f"💌 **Uma carta que Ram resolveu escrever para {user_name}**\n"
        f"Hoje faz {duration} desde que começamos a namorar. Não se ache especial demais "
        "só porque Ram se lembrou da data... embora ela tenha separado um tempo para escrever. "
        "Você conseguiu conquistar um lugar importante na rotina dela, e isso não acontece com "
        "qualquer um. Continue sendo alguém em quem Ram possa confiar.\n"
        "Não espere outra carta tão cedo. — Ram."
    )


# -------------------------------------------------- memória romântica

def _recently_recalled(memory):
    recalled = _parse(memory.get("last_recalled_at"))
    return bool(recalled and _now() - recalled < timedelta(days=14))

def _mark_memory_recalled(memory):
    memory_id = memory.get("id")
    if memory_id is None:
        return
    try:
        _db().table("romance_memories").update({"last_recalled_at": _iso(_now())}).eq("id", memory_id).execute()
    except Exception:
        pass


_ROMANTIC_SENSITIVE = re.compile(
    r"\b(diagnost\w*|doenc\w*|medicament\w*|suic\w*|automutil\w*|"
    r"depress\w*|ansied\w*|gravidez|aborto|orientacao sexual|religiao|"
    r"partido politico|voto em)\b", re.I
)
_PREFERENCE_CUES = ("gosto quando", "prefiro", "adoro quando", "amo quando",
                    "me deixa feliz quando", "fico feliz quando", "gosto de receber", "adoro receber")

def _romantic_topic(normalized_text):
    """Agrupa sinônimos para só fechar uma lembrança quando o assunto combina."""
    groups = {
        "competicao": ("competicao", "campeonato", "torneio", "partida", "jogo", "concurso"),
        "estudos": ("prova", "exame", "faculdade", "escola"),
        "apresentacao": ("apresentacao",),
        "trabalho": ("trabalho", "projeto", "entrevista"),
        "treino": ("treino",),
    }
    for topic, words in groups.items():
        if any(re.search(rf"\b{re.escape(word)}\b", normalized_text) for word in words):
            return topic
    return ""


def _add_months(moment: datetime, months: int) -> datetime:
    month_index = moment.month - 1 + int(months)
    year = moment.year + month_index // 12
    month = month_index % 12 + 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)

def months_together(since, now=None) -> int:
    start = _parse(since)
    now = now or _now()
    if not start:
        return 0
    months = max(0, (now.year - start.year) * 12 + now.month - start.month)
    while months > 0 and _add_months(start, months) > now:
        months -= 1
    return months

def next_anniversary(since, now=None):
    start = _parse(since)
    now = now or _now()
    if not start:
        return None
    months = months_together(start, now)
    candidate = _add_months(start, months + 1)
    if candidate <= now:
        candidate = _add_months(start, months + 2)
    return candidate

def get_romantic_memories(character, user_id, limit=20, kind=None):
    """Lê somente a memória romântica deste par; não consulta memória geral."""
    if not supports(character):
        return []
    try:
        query = (_db().table("romance_memories").select("*")
                 .eq("character", str(character).casefold()).eq("user_id", str(user_id)))
        if kind:
            query = query.eq("kind", str(kind))
        result = query.order("created_at", desc=True).limit(max(1, min(int(limit), 100))).execute()
        return result.data or []
    except Exception as error:
        print(f"[ROMANCE] Memória romântica indisponível (migração v17?): {type(error).__name__}")
        return []

def record_romantic_memory(character, user_id, kind, title, context="", *,
                           importance=3, follow_up_status="none", metadata=None, now=None,
                           require_dating=True):
    """Registra um episódio romântico idempotente, separado das memórias gerais."""
    character = str(character or "").casefold()
    if not (enabled() and supports(character)):
        return None
    title = str(title or "").strip()[:180]
    if not title:
        return None
    try:
        row = get_row(character, user_id)
        if require_dating and row.get("status") != "dating":
            return None
        existing = (_db().table("romance_memories").select("id")
                    .eq("character", character).eq("user_id", str(user_id))
                    .eq("kind", str(kind)[:40]).eq("title", title).limit(1).execute())
        if existing.data:
            return existing.data[0]
        stamp = now or _now()
        payload = {
            "character": character, "user_id": str(user_id),
            "kind": str(kind or "momento")[:40], "title": title,
            "context": str(context or "")[:500], "importance": _clamp(importance, 1, 5),
            "occurred_at": _iso(stamp), "follow_up_status": str(follow_up_status or "none"),
            "last_recalled_at": None, "metadata": metadata or {},
        }
        saved = _db().table("romance_memories").insert(payload).execute()
        return (saved.data or [payload])[0]
    except Exception as error:
        print(f"[ROMANCE] Falha ao registrar lembrança: {type(error).__name__}: {str(error)[:160]}")
        return None

def _refresh_relationship_phase(row, now=None):
    now = now or _now()
    if row.get("status") != "dating":
        return "inicio"
    if int(row.get("warning_stage") or 0) > 0 or int(row.get("happiness") or 0) < 45:
        phase = "desgastado"
    else:
        days = max(0, ((now - (_parse(row.get("since")) or now)).total_seconds() // 86400))
        count = len(get_romantic_memories(row.get("character"), row.get("user_id"), limit=100)) if row.get("user_id") else 0
        if days < 14 or count < 3:
            phase = "inicio"
        elif days < 45 or count < 7:
            phase = "confortavel"
        else:
            phase = "profundo"
    row["relationship_phase"] = phase
    return phase

def relationship_phase(row, now=None):
    """Fase narrativa calculada, sem nível ou barra exibida ao membro."""
    return _refresh_relationship_phase(dict(row or {}), now=now)

def _maybe_schedule_surprise(row, now=None):
    now = now or _now()
    due = _parse(row.get("next_surprise_at"))
    if not due:
        row["next_surprise_at"] = _iso(now + timedelta(days=random.randint(14, 30)))
        return False
    if now < due:
        return False
    row.update({"surprise_pending": True, "last_surprise_at": _iso(now),
                "next_surprise_at": _iso(now + timedelta(days=random.randint(14, 30)))})
    record_romantic_memory(row.get("character"), row.get("user_id"), "surpresa",
                           f"Surpresa espontânea — {now.strftime('%d/%m/%Y')}",
                           "Ela preparou uma surpresa sem que o membro pedisse.", importance=3, now=now)
    return True

def _update_sister_opinion(character, user_id):
    """Atualiza a opinião da irmã por acontecimentos observáveis do namoro."""
    character = str(character or "").casefold()
    sister = _sister_of(character)
    if not sister:
        return
    try:
        sibling = get_row(sister, user_id)
        if sibling.get("status") != "dating":
            return
        own = get_row(character, user_id)
        memories = get_romantic_memories(sister, user_id, limit=100)
        conflict_history = [item for item in memories
                            if item.get("kind") in {"discussao", "reconciliacao"}]
        last_conflict_event = conflict_history[0] if conflict_history else None
        has_conflict = bool(sibling.get("conflict_reason")) or bool(
            last_conflict_event and last_conflict_event.get("kind") == "discussao")
        positive_kinds = {"encontro", "presente", "conquista", "reconciliacao",
                          "aniversario", "carta", "carta_especial"}
        positive_moment_dates = set()
        for item in memories:
            if item.get("kind") not in positive_kinds:
                continue
            occurred = _parse(item.get("occurred_at") or item.get("created_at"))
            positive_moment_dates.add(occurred.date().isoformat() if occurred else str(item.get("title") or item.get("kind")))
        positive_moments = len(positive_moment_dates)
        if has_conflict or int(sibling.get("happiness") or 0) < 40:
            opinion = "preocupada"
        elif positive_moments >= 2 and int(sibling.get("happiness") or 0) >= 60:
            opinion = "aprovando"
        else:
            opinion = "observando"
        if own.get("sister_opinion") != opinion:
            own["sister_opinion"] = opinion
            save_row(own)
    except Exception:
        pass

def _set_preference_from_message(character, user_id, content, now=None):
    normalized = _norm(content)
    if not any(cue in normalized for cue in _PREFERENCE_CUES):
        return False
    categories = {
        "elogios": ("elogio", "elogiar", "bonit", "inteligent", "orgulh"),
        "brincadeiras": ("brinc", "provoc", "zoeira", "humor"),
        "conversa": ("convers", "ouvir", "meu dia", "contar"),
        "gestos": ("gesto", "detalhe", "lembr", "ajuda"),
        "tempo_junto": ("tempo", "junto", "passeio", "calma"),
        "presentes": ("presente", "surpresa", "carta"),
    }
    category = next((key for key, words in categories.items() if any(w in normalized for w in words)), "carinho")
    row = get_row(character, user_id)
    preferences = dict(row.get("preferences") or {})
    current = dict(preferences.get(category) or {})
    current["label"] = {"elogios": "elogios sinceros", "brincadeiras": "brincadeiras e provocações carinhosas",
                        "conversa": "conversar e ser ouvido", "gestos": "pequenos gestos e atenção aos detalhes",
                        "tempo_junto": "momentos tranquilos juntos", "presentes": "presentes e surpresas",
                        "carinho": "demonstrações de carinho"}.get(category, category)
    current["evidence_count"] = int(current.get("evidence_count") or 0) + 1
    current["last_seen_at"] = _iso(now or _now())
    preferences[category] = current
    row["preferences"] = preferences
    if current["evidence_count"] >= 2:
        habits = dict(row.get("habits") or {})
        habits[category] = f"Costuma se sentir querido(a) com {current['label']}."
        row["habits"] = habits
    save_row(row)
    record_romantic_memory(character, user_id, "preferencia", current["label"],
                           "A pessoa explicou como prefere receber carinho.", importance=3, now=now)
    return True

def _advance_reconciliation(character, user_id, text, *, commitment=False, now=None):
    """Primeiro reconhece o pedido; só encerra a mágoa após um compromisso posterior."""
    row = get_row(character, user_id)
    if not row.get("conflict_reason"):
        return False
    if row.get("reconciliation_pending") and commitment:
        stamp = now or _now()
        row["reconciliation_pending"] = False
        row["conflict_reason"] = ""
        row["happiness"] = _clamp(int(row.get("happiness") or 0) + 3)
        save_row(row)
        record_romantic_memory(character, user_id, "reconciliacao",
            f"Reconciliação de {stamp.strftime('%d/%m/%Y')}",
            "Depois de conversar e assumir o compromisso de agir diferente, o casal deu um passo para reconstruir a confiança.",
            importance=5, now=stamp)
        record_romantic_memory(character, user_id, "primeira_reconciliacao",
            "Primeira reconciliação", "O casal conseguiu conversar depois de um desentendimento.",
            importance=5, now=stamp)
    else:
        row["reconciliation_pending"] = True
        save_row(row)
        stamp = now or _now()
        record_romantic_memory(character, user_id, "pedido_reconciliacao",
            f"Pedido para conversar — {stamp.strftime('%d/%m/%Y')}",
            "O membro reconheceu a mágoa e tentou iniciar uma reconciliação; ela ainda precisa de tempo para recuperar a confiança.",
            importance=4, now=stamp)
    return True


def capture_romantic_message(character, user_id, content, *, relationship=None, now=None):
    """Captura poucos sinais explícitos da mensagem, sem armazenar conteúdo sensível."""
    text = str(content or "").strip()
    normalized = _norm(text)
    if _ROMANTIC_SENSITIVE.search(normalized):
        return 0
    try:
        row = get_row(character, user_id)
        if row.get("status") != "dating":
            return 0
        short_apology = bool(row.get("conflict_reason") and re.search(
            r"\b(desculpa|me perdoa|me arrependo)\b", normalized))
        if len(text) < 12 and not short_apology:
            return 0
        saved = 0
        if _set_preference_from_message(character, user_id, text, now=now):
            saved += 1
            row = get_row(character, user_id)
        normalized = _norm(text)
        first_person = re.search(r"\b(eu|meu|minha|meus|minhas|perdi|ganhei|venci|conquistei|passei|reprovei|consegui|falhei)\b", normalized)
        event_topic = re.search(r"\b(competicao|campeonato|torneio|apresentacao|prova|exame|entrevista|concurso|projeto|trabalho|faculdade|escola|treino|partida|jogo)\b", normalized)
        if event_topic and first_person and len(text) >= 30:
            category = "conquista" if re.search(r"\b(ganhei|venci|conquistei|passei|consegui)\b", normalized) else "desafio"
            topic = _romantic_topic(normalized)
            item = record_romantic_memory(character, user_id, category,
                ("Conquista: " if category == "conquista" else "Assunto para acompanhar: ") + text[:130],
                text, importance=4, follow_up_status="resolved" if category == "conquista" else "open",
                metadata={"topic": topic} if topic else {}, now=now)
            saved += bool(item)
        if re.search(r"\b(apresentei|apresentar|conheceu|conhecer)\b", normalized) and re.search(r"\b(irma|ram|rem)\b", normalized):
            record_romantic_memory(character, user_id, "primeira_apresentacao_irma",
                "Primeira apresentação à irmã", text[:220], importance=5, now=now)
        joke_cues = ("piada interna", "nossa piada", "lembra daquela vez", "lembra quando",
                     "sempre te chamo", "sempre fala que", "nossa brincadeira")
        if any(cue in normalized for cue in joke_cues):
            joke = re.sub(r"\s+", " ", text)[:150]
            jokes = list(row.get("inside_jokes") or [])
            if joke not in jokes:
                jokes.append(joke)
                row["inside_jokes"] = jokes[-8:]
                save_row(row)
                record_romantic_memory(character, user_id, "piada_interna", joke, text, importance=3, now=now)
                saved += 1
        # A desculpa abre a conversa, mas não apaga a mágoa automaticamente.
        apology_cue = bool(re.search(
            r"\b(desculpa|me perdoa|me arrependo|nao queria te magoar)\b", normalized))
        commitment_cue = bool(re.search(
            r"\b(prometo|nao vou repetir|vou mudar|vou melhorar|vou fazer diferente|"
            r"nao vai acontecer de novo|pode confiar|quero reconstruir)\b", normalized))
        reconciliation_handled = False
        if row.get("conflict_reason") and (apology_cue or (row.get("reconciliation_pending") and commitment_cue)):
            reconciliation_handled = _advance_reconciliation(
                character, user_id, text, commitment=commitment_cue, now=now)
            saved += int(bool(reconciliation_handled))
            row = get_row(character, user_id)
        # Conflito/reconciliação: usa o classificador já existente e guarda apenas um resumo seguro.
        try:
            import relationship_engine
            event = relationship_engine.classify_relationship_event(character, text, relationship=relationship or {}, assume_directed=False)
            kind = event.get("event")
            if kind == "insult" and event.get("target") == "character":
                row = get_row(character, user_id)
                row["conflict_reason"] = "um comentário recente a deixou magoada"
                row["reconciliation_pending"] = False
                save_row(row)
                saved += bool(record_romantic_memory(character, user_id, "discussao", f"Discussão de {(now or _now()).strftime('%d/%m/%Y')}",
                    "Houve um comentário que a magoou; o motivo deve ser tratado com cuidado.", importance=5, now=now))
                record_romantic_memory(character, user_id, "primeira_discussao", "Primeira discussão",
                    "O casal teve seu primeiro desentendimento.", importance=5, now=now)
            elif kind == "apology" and row.get("conflict_reason") and not reconciliation_handled:
                saved += int(bool(_advance_reconciliation(character, user_id, text, now=now)))
        except Exception:
            pass
        # Se a pessoa disser que o desafio foi resolvido, fecha a lembrança pendente mais recente.
        if re.search(r"\b(consegui|deu certo|passei|ganhei|superei|melhorou|foi bem|resolvi|venci)\b", normalized):
            current_topic = _romantic_topic(normalized)
            pending = [m for m in get_romantic_memories(character, user_id, 30)
                       if m.get("kind") == "desafio" and m.get("follow_up_status") == "open"]
            target = next((m for m in pending
                           if current_topic and (m.get("metadata") or {}).get("topic") == current_topic), None)
            if target is None and not current_topic:
                stamp_now = now or _now()
                target = next((m for m in pending
                    if _parse(m.get("last_recalled_at"))
                    and stamp_now - _parse(m.get("last_recalled_at")) <= timedelta(days=3)), None)
            if target:
                stamp = now or _now()
                _db().table("romance_memories").update({"follow_up_status": "resolved",
                    "resolution_context": text[:240], "resolved_at": _iso(stamp)}).eq("id", target.get("id")).execute()
                record_romantic_memory(character, user_id, "resultado",
                    f"Desfecho de um desafio — {stamp.strftime('%d/%m/%Y')}",
                    text, importance=3, now=stamp)
                saved += 1
        return int(saved)
    except Exception as error:
        print(f"[ROMANCE] Falha na captura romântica: {type(error).__name__}: {str(error)[:160]}")
        return 0

def register_gift(character, user_id, item, now=None):
    """Um presente tem peso maior no namoro, sem afetar relações comuns."""
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        return False
    stamp = now or _now()
    row["happiness"] = _clamp(int(row.get("happiness") or 0) + 5)
    save_row(row)
    has_first_gift = bool(get_romantic_memories(character, user_id, limit=1, kind="primeiro_presente"))
    gift_title = ("Primeiro presente" if not has_first_gift else
                  f"Presente: {str(item)[:75]} — {stamp.strftime('%d/%m/%Y %H:%M')}")
    record_romantic_memory(character, user_id, "presente", gift_title,
                           f"O membro presenteou {_name(character)}: {str(item)[:200]}.", importance=4, now=stamp)
    record_romantic_memory(character, user_id, "primeiro_presente", "Primeiro presente",
                           f"O primeiro presente foi: {str(item)[:180]}.", importance=5, now=now)
    return True

def register_letter(character, user_id, now=None):
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        return False
    stamp = (now or _now()).strftime("%d/%m/%Y")
    record_romantic_memory(character, user_id, "carta", f"Carta de amor — {stamp}",
                           "A personagem escreveu uma carta para o membro.", importance=4, now=now)
    record_romantic_memory(character, user_id, "primeira_carta", "Primeira carta",
                           "A personagem escreveu sua primeira carta para o membro.", importance=5, now=now)
    return True

_DATE_SCENES = {
    "shaula": [
        'Shaula arrastou você até o alto da torre para ver as estrelas e errou o nome de quase todas, rindo sem parar.',
        'Shaula sentou grudada em você na janela e contou como o silêncio da torre era antes de ter companhia.',
        'Shaula fez você apostar corrida pela escada em espiral e comemorou como se fosse uma guerra vencida.',
        'Shaula deitou a cabeça no seu colo e proibiu você de levantar.',
    ],
    "rem": [
        "Rem convidou você para um passeio tranquilo pelo jardim ao entardecer, caminhando lado a lado enquanto conversam sem pressa.",
        "Rem preparou um jantar simples com o prato favorito de vocês dois e ficou radiante só de ver você à mesa.",
        "Rem levou você até uma colina calma para observar as estrelas e dividir histórias que nunca contou para mais ninguém.",
        "Rem segurou sua mão com delicadeza durante uma caminhada pela vila, parando em cada vitrine que achava parecida com você.",
        "Rem preparou chá quente e bolinhos caseiros para uma tarde de chuva só de vocês dois, sentados perto da janela.",
        "Rem convidou você para colher flores no campo pela manhã e entrelaçou uma pequena coroa para guardar de lembrança.",
        "Rem escolheu um banco silencioso perto do lago e apoiou a cabeça no seu ombro enquanto a brisa passava.",
        "Rem organizou um piquenique discreto sob as árvores, com tudo dobrado com perfeição e um sorriso tímido o tempo inteiro.",
        "Rem pediu para caminhar devagar na volta para casa, só para aproveitar mais alguns minutos segurando a sua mão.",
        "Rem levou você até uma feira noturna iluminada por lanternas e dividiu um doce quente enquanto riam à toa.",
    ],
    "ram": [
        "Ram aceitou caminhar com você e fingiu que não estava escolhendo exatamente o caminho mais bonito do trajeto.",
        "Ram preparou um chá especial e reservou um tempo só para vocês dois — deixando claro que você deveria se sentir honrado.",
        "Ram convidou você para uma pequena aventura pela cidade e, apesar das provocações constantes, não soltou sua mão.",
        "Ram apareceu com duas batatas-doce assadas ainda quentes e sentou ao seu lado no terraço para ver o pôr do sol.",
        "Ram arrastou você para uma livraria antiga, fingiu desinteresse e acabou comentando cada detalhe com um sorrisinho satisfeito.",
        "Ram escolheu uma mesa na varanda sob a luz da lua e transformou uma conversa boba no melhor momento da semana.",
        "Ram caminhou ao seu lado em passo lento, reclamando do vento só para ter desculpa de ficar mais perto.",
        "Ram preparou uma noite tranquila longe de todo mundo, observando você com aquele olhar orgulhoso e carinhoso ao mesmo tempo.",
        "Ram levou você para ver a vista do alto da mansão e admitiu, em voz baixa, que a companhia valia a pena.",
        "Ram improvisou um passeio noturno sem avisar o destino e sorriu de canto quando percebeu que você estava se divertindo.",
    ],
    "echidna": [
        "Echidna convidou você para uma mesa de chá particular no Castelo dos Sonhos, cercada por livros antigos e silêncio só de vocês dois.",
        "Echidna levou você até uma colina de grama branca sob um céu impossível, fazendo perguntas que ninguém mais teria coragem de fazer.",
        "Echidna preparou uma xícara de chá especial e confessou, entre um gole e outro, que sua companhia é o fenômeno mais fascinante dali.",
        "Echidna abriu um de seus cadernos secretos para você, deixando escapar um sorriso raro enquanto conversavam por horas.",
        "Echidna sentou ao seu lado observando as nuvens imóveis do Castelo dos Sonhos, aproveitando o tempo sem pressa.",
    ],
}

_SURPRISE_LINES = {
    "shaula": [
        'Shaula pulou nas suas costas sem aviso: "Peguei! Agora você não vai embora!"',
        'Shaula deixou um desenho torto de vocês dois na porta da torre e fingiu que não era nada.',
    ],
    "rem": [
        "Rem estava pensando em você e preparou uma pequena surpresa. Não é nada grandioso... Rem só queria ver você sorrir.",
        "Rem passou a tarde inteira preparando um doce especial e um bilhete dobrado com cuidado, só porque lembrou de você.",
        "Rem apareceu de repente com um chá recém-passado e um presente simples embrulhado em fita azul: 'É para você...'",
        "Rem guardou uma flor prensada e escreveu algumas linhas sinceras sobre o quanto gosta de ter você por perto.",
        "Rem organizou um cantinho aconchegante para quando você chegasse, com tudo do jeito que sabe que você prefere.",
        "Rem acordou mais cedo só para fazer algo especial para você antes do dia começar, tentando esconder a vergonha no sorriso.",
        "Rem trouxe uma lembrancinha discreta que viu por acaso e disse que não conseguiu evitar pensar em você na hora.",
        "Rem preparou uma caixinha com pequenos mimos feitos à mão, esperando ansiosa para ver a sua reação.",
    ],
    "ram": [
        "Não se acostume, mas Ram resolveu preparar algo para você. Não pergunte quanto tempo ela levou para decidir isso.",
        "Ram deixou um mimo exatamente onde você iria encontrar e fingiu que foi pura coincidência — mas ficou esperando sua reação.",
        "Ram preparou um chá impecável e um doce escolhido a dedo: 'Considere isso um privilégio raro.'",
        "Ram apareceu com uma surpresa embrulhada sem alarde e desviou o olhar: 'Se não gostar, devolve.'",
        "Ram reservou um momento inesperado só para vocês dois e entregou um pequeno presente com ar superior, mas os olhos brilhando.",
        "Ram lembrou de algo que você comentou dias atrás e resolveu providenciar em segredo, só para provar que presta atenção.",
        "Ram trouxe um presente discreto e elegante, fingindo indiferença enquanto esperava você abrir.",
        "Ram surpreendeu você com um bilhete curto e direto — do tipo que ela jamais escreveria para qualquer outra pessoa.",
    ],
    "echidna": [
        "Echidna preparou uma mistura nova de chá só para você e anotou cada detalhe da sua reação com um sorriso satisfeito.",
        "Echidna deixou um livro raro aberto na página exata com um bilhete assinado apenas 'E.' — e ficou esperando você notar.",
        "Echidna reservou um canto silencioso do Castelo dos Sonhos só para vocês dois, admitindo que sentiu vontade de surpreender você.",
        "Echidna entregou uma pequena pena branca como marcador e disse: 'Para você nunca esquecer onde nossa conversa parou.'",
    ],
}

_GIFT_IDEAS = {
    "shaula": [
        ("uma pedrinha brilhante das dunas", "Shaula enfiou uma pedrinha brilhante na sua mão: 'Achei nas dunas. É sua!'"),
        ("uma pena azul", "Shaula te deu uma pena azul meio amassada: 'Guarda, hein!'"),
    ],
    "rem": [
        ("um lenço azul bordado à mão", "Rem entregou um lenço azul bordado à mão com suas iniciais, corando enquanto dizia que costurou nos momentos livres."),
        ("um pote de biscoitos amanteigados caseiros", "Rem apareceu com biscoitos amanteigados ainda mornos, dizendo que fez uma fornada especial só para você."),
        ("um saquinho de chá de camomila selecionado", "Rem preparou um saquinho de chá de camomila para quando você estiver cansado, pedindo para você descansar bem."),
        ("um pequeno amuleto feito com fita azul", "Rem amarrou uma fita azul em forma de amuleto e colocou na sua mão para dar sorte durante a semana."),
    ],
    "ram": [
        ("uma batata-doce assada perfeitamente", "Ram apareceu com uma batata-doce assada no ponto exato e entregou metade: 'Não desperdice.'"),
        ("um marcador de páginas elegante", "Ram jogou um marcador de páginas elegante na sua frente: 'Para você parar de dobrar a ponta dos livros.'"),
        ("uma xícara de chá especial preparado por ela", "Ram serviu uma xícara de chá raro que guardava há dias, dizendo que só você merecia provar."),
        ("uma fita rosa amarrada num embrulho pequeno", "Ram entregou um embrulho pequeno com fita rosa e desviou o olhar: 'Pegue logo antes que eu mude de ideia.'"),
    ],
    "echidna": [
        ("um marcador de pena branca", "Echidna entregou uma pena branca impecável: 'Para você lembrar das nossas conversas.'"),
        ("um sachê de chá do Castelo dos Sonhos", "Echidna serviu um chá raro preparado só para você, observando cada expressão sua."),
        ("um caderno de anotações encadernado", "Echidna entregou um pequeno caderno: 'Escreva o que quiser me contar depois.'"),
    ],
}

_DATE_INVITE_LINES = {
    "shaula": [
        'Ei, ei! Tô morrendo de tédio aqui. Usa `/encontro` e vem ficar comigo!',
        'Faz tempo que a gente não fica junto... `/encontro`, vai? Por favorzinho!',
    ],
    "rem": [
        "Estava pensando em nós dois... você aceitaria sair comigo hoje? Use `/encontro` quando estiver pronto!",
        "Faz um tempinho desde a nossa última caminhada juntos. Quer ter um `/encontro` comigo hoje?",
        "Preparei um tempo livre só para nós. Quando quiser, chama `/encontro` para irmos juntos!",
    ],
    "ram": [
        "Você anda quieto demais. Se tiver tempo livre, use `/encontro` — eu decidi que hoje você vai sair comigo.",
        "Não é como se eu estivesse entediada, mas um `/encontro` hoje não seria má ideia. Vai aceitar?",
        "Estou liberando um espaço na minha agenda para você. Use `/encontro` quando estiver pronto.",
    ],
    "echidna": [
        "Preparei o chá no Castelo dos Sonhos. Que tal um `/encontro` para discutirmos algumas teorias... e nós dois?",
        "Tenho uma hipótese interessante para testar com você. Use `/encontro` quando estiver disponível.",
    ],
}


def _generate_romance_text(character, kind, user_name, row, fallback, ai_generator=None):
    """Usa IA para variar falas românticas quando disponível, com fallback local seguro."""
    if ai_generator is None:
        return fallback
    who = CHARACTER_NAMES.get(str(character).casefold(), "Rem")
    nickname = str((row or {}).get("nickname") or "").strip()
    target = nickname or str(user_name or "você").strip() or "você"
    prompts = {
        "encontro": (
            f"Você é a narradora romântica de {who} (de Re:Zero). Escreva uma cena curta e variada "
            f"de encontro entre {who} e {target}, em português natural, 2 a 3 frases, fiel à personalidade "
            f"({'doce, dedicada e carinhosa' if who == 'Rem' else ('orgulhosa, provocadora e carinhosa nas entrelinhas' if who == 'Ram' else ('barulhenta, grudenta, carente e direta, chama o namorado de Mestre' if who == 'Shaula' else 'inteligente, curiosa, elegante e misteriosa'))})."
        ),
        "surpresa": (
            f"Escreva uma cena curta (2 a 3 frases) mostrando {who} preparando uma surpresa romântica "
            f"para {target}, em português natural, fiel à personalidade de {who}."
        ),
        "date_invite": (
            f"Escreva uma fala curta (1 a 2 frases) de {who} chamando {target} para um encontro no Discord "
            f"e mencionando o comando `/encontro`."
        ),
        "gift": (
            f"Escreva uma cena curta (1 a 2 frases) de {who} entregando um presente espontâneo para {target}, "
            f"em português natural, fiel à personalidade de {who}."
        ),
    }
    user_prompt = f"Gere uma variação nova e criativa. Evite repetir exatamente esta ideia: {fallback}"
    try:
        import inspect
        kwargs = {"temperature": 0.92, "max_output_tokens": 400}
        sig = inspect.signature(ai_generator)
        if "feature" in sig.parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
        ):
            kwargs["feature"] = "romance"
        generated = ai_generator(
            prompts.get(kind, prompts["encontro"]),
            user_prompt,
            **kwargs,
        )
        text = str(generated or "").strip().strip('"').strip()
        if 20 <= len(text) <= 900:
            return ui.fechar_frase(text)
    except Exception:
        pass
    return fallback


def create_date(character, user_id, user_name="", now=None, ai_generator=None, return_status=False):
    """Cria um encontro narrativo variado e registra o primeiro como marco."""
    character = str(character or "").casefold()
    now = now or _now()
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        msg = "Vocês precisam estar namorando para marcar um encontro."
        return (msg, False) if return_status else msg
    fallback = random.choice(_DATE_SCENES[character])
    scene = _generate_romance_text(character, "encontro", user_name, row, fallback, ai_generator=ai_generator)
    row["happiness"] = _clamp(int(row.get("happiness") or 0) + 6)
    row["last_seen_at"] = _iso(now)
    save_row(row)
    record_romantic_memory(character, user_id, "encontro", f"Encontro de {now.strftime('%d/%m/%Y %H:%M')}", scene, importance=4, now=now)
    record_romantic_memory(character, user_id, "primeiro_encontro", "Primeiro encontro", scene, importance=5, now=now)
    return (scene, True) if return_status else scene


_KISS_LINES = {
    "shaula": [
        'Shaula te puxou antes de você terminar de falar e roubou um beijo estalado.',
        'Shaula ficou quieta por um segundo, coisa rara, e retribuiu o beijo.',
    ],
    "rem": [
        "Rem corou por inteiro, segurou seu rosto com delicadeza e deu um beijo doce e demorado.",
        "Com um sorriso tímido, Rem se aproximou devagar e encostou os lábios nos seus.",
        "Rem fechou os olhos, apertou suavemente sua mão e retribuiu o beijo cheia de carinho.",
    ],
    "ram": [
        "Ram desviou o olhar corada, mas puxou você pela gola e deu um beijo rápido — 'Não se acostume.'",
        "Ram sorriu de canto, fingindo indiferença, antes de surpreender você com um beijo sincero.",
        "Mesmo tentando manter a pose orgulhosa, Ram cedeu ao beijo e ficou ainda mais vermelha depois.",
    ],
    "echidna": [
        "Echidna inclinou a cabeça curiosa, sorriu suavemente e selou seus lábios num beijo inesperado.",
        "'Um experimento interessante...', murmurou Echidna antes de beijar você sem desviar o olhar.",
        "Entre os silêncios do Castelo dos Sonhos, Echidna se aproximou e retribuiu o beijo com leveza.",
    ],
}

_HUG_LINES = {
    "shaula": [
        'Shaula te abraçou com tanta força que quase te levantou do chão.',
        'Shaula se enroscou em você e avisou que não ia soltar tão cedo.',
    ],
    "rem": [
        "Rem envolveu você em um abraço apertado e quentinho, apoiando o rosto no seu peito.",
        "Rem correu até você e te abraçou com toda a doçura do mundo, sem querer soltar tão cedo.",
        "Rem segurou você firme em um abraço calmo, sussurrando que é bom demais estar ao seu lado.",
    ],
    "ram": [
        "Ram suspirou, cruzou os braços por um segundo e então te deu um abraço surpreendentemente carinhoso.",
        "'Só dessa vez...', disse Ram enquanto se encostava em você num abraço silencioso e aconchegante.",
        "Ram aceitou o abraço sem reclamar — e, por um momento raro, pareceu totalmente em paz.",
    ],
    "echidna": [
        "Echidna retribuiu o abraço com calma, observando a sensação como se descobrisse algo novo.",
        "No silêncio do Castelo dos Sonhos, Echidna encostou a cabeça no seu ombro durante o abraço.",
        "Echidna deixou os livros de lado por um instante e se permitiu aproveitar seu abraço quente.",
    ],
}


def create_kiss(character, user_id, user_name="", now=None, return_status=False):
    """Cena de beijo exclusiva para quem está namorando a personagem."""
    character = str(character or "").casefold()
    now = now or _now()
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        msg = "Vocês precisam estar namorando para isso."
        return (msg, False) if return_status else msg
    text = random.choice(_KISS_LINES.get(character, _KISS_LINES["rem"]))
    row["happiness"] = _clamp(int(row.get("happiness") or 0) + 4)
    row["last_seen_at"] = _iso(now)
    save_row(row)
    record_romantic_memory(
        character, user_id, "beijo",
        f"Beijo de {now.strftime('%d/%m/%Y %H:%M')}", text, importance=3, now=now
    )
    return (text, True) if return_status else text


def create_hug(character, user_id, user_name="", now=None, return_status=False):
    """Cena de abraço exclusiva para quem está namorando a personagem."""
    character = str(character or "").casefold()
    now = now or _now()
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        msg = "Vocês precisam estar namorando para isso."
        return (msg, False) if return_status else msg
    text = random.choice(_HUG_LINES.get(character, _HUG_LINES["rem"]))
    row["happiness"] = _clamp(int(row.get("happiness") or 0) + 3)
    row["last_seen_at"] = _iso(now)
    save_row(row)
    record_romantic_memory(
        character, user_id, "abraco",
        f"Abraço de {now.strftime('%d/%m/%Y %H:%M')}", text, importance=3, now=now
    )
    return (text, True) if return_status else text


def trigger_surprise(character, user_id, now=None, user_name="", ai_generator=None, return_status=False):
    character = str(character or "").casefold()
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        msg = "Uma surpresa romântica só faz sentido quando vocês estão namorando."
        return (msg, False) if return_status else msg
    now = now or _now()
    fallback = random.choice(_SURPRISE_LINES[character])
    text = _generate_romance_text(character, "surpresa", user_name, row, fallback, ai_generator=ai_generator)
    row.update({"surprise_pending": False, "last_surprise_at": _iso(now),
                "next_surprise_at": _iso(now + timedelta(days=random.randint(14, 30))),
                "happiness": _clamp(int(row.get("happiness") or 0) + 3)})
    save_row(row)
    record_romantic_memory(character, user_id, "surpresa", f"Surpresa de {now.strftime('%d/%m/%Y %H:%M')}", text, importance=3, now=now)
    return (text, True) if return_status else text


def spontaneous_initiatives(character, now=None, ai_generator=None):
    """Gera iniciativas espontâneas para namoros ativos: convite para encontro, surpresa ou presente."""
    if not enabled() or not supports(character):
        return []
    character = str(character).casefold()
    now = now or _now()
    initiatives = []
    for row in list_dating(character):
        habits = dict(row.get("habits") or {})
        next_at = _parse(habits.get("next_initiative_at"))
        surprise_due = bool(row.get("surprise_pending"))
        if not surprise_due and next_at and now < next_at:
            continue
        # Se acabou de iniciar o namoro e ainda não tem agenda, agenda para 1-3 dias.
        if not surprise_due and next_at is None:
            habits["next_initiative_at"] = _iso(now + timedelta(days=random.randint(1, 3)))
            row["habits"] = habits
            save_row(row)
            continue

        user_id = str(row.get("user_id") or "")
        user_name = str(row.get("user_name") or "você")
        if surprise_due or random.random() < 0.35:
            text, ok = trigger_surprise(
                character, user_id, now=now, user_name=user_name,
                ai_generator=ai_generator, return_status=True,
            )
            if ok:
                row = get_row(character, user_id)
                habits = dict(row.get("habits") or {})
                habits["next_initiative_at"] = _iso(now + timedelta(days=random.randint(2, 4)))
                row["habits"] = habits
                save_row(row)
                initiatives.append({"kind": "surprise", "row": row, "text": text})
            continue

        if random.random() < 0.5:
            fallback = random.choice(_DATE_INVITE_LINES[character])
            text = _generate_romance_text(
                character, "date_invite", user_name, row, fallback, ai_generator=ai_generator,
            )
            habits["next_initiative_at"] = _iso(now + timedelta(days=random.randint(2, 4)))
            row["habits"] = habits
            save_row(row)
            initiatives.append({"kind": "date_invite", "row": row, "text": text})
        else:
            item_name, fallback = random.choice(_GIFT_IDEAS[character])
            text = _generate_romance_text(
                character, "gift", user_name, row, fallback, ai_generator=ai_generator,
            )
            habits["next_initiative_at"] = _iso(now + timedelta(days=random.randint(2, 4)))
            row["habits"] = habits
            row["happiness"] = _clamp(int(row.get("happiness") or 0) + 2)
            save_row(row)
            record_romantic_memory(
                character, user_id, "presente",
                f"Presente espontâneo de {CHARACTER_NAMES[character]}",
                text, importance=3, now=now,
            )
            initiatives.append({"kind": "gift", "row": row, "text": text, "item": item_name})

    return initiatives

def start_reconciliation(character, user_id, now=None):
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        return "Vocês não estão namorando no momento."
    if not row.get("conflict_reason"):
        return "Não há uma mágoa específica registrada. Chame a personagem para conversar e explique o que deseja resolver."
    row["reconciliation_pending"] = True
    save_row(row)
    names = {"rem": "Rem gostaria de ouvir o que você tem a dizer, sem pressa.",
             "ram": "Ram vai ouvir. Mas não espere que ela finja que nada aconteceu.",
             "echidna": "Echidna vai ouvir seus argumentos com atenção. Seja convincente.",
             "shaula": "Shaula cruza os braços, emburrada... mas senta para ouvir."}
    return names.get(str(character).casefold(), names["rem"])

def set_nickname(character, user_id, nickname):
    nickname = str(nickname or "").strip()[:40]
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        return False, "Vocês precisam estar namorando para escolher um apelido."
    row["nickname"] = nickname
    save_row(row)
    if nickname:
        record_romantic_memory(character, user_id, "apelido", "Apelido do casal",
                               f"O apelido carinhoso escolhido foi '{nickname}'.", importance=3)
    return True, (f"O apelido do casal agora é **{nickname}**." if nickname else "O apelido carinhoso foi removido.")

def set_preference(character, user_id, preference):
    value = str(preference or "").strip()
    if len(value) < 3 or len(value) > 120:
        return False, "Escreva uma preferência entre 3 e 120 caracteres."
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        return False, "As preferências do casal ficam disponíveis durante o namoro."
    preferences = dict(row.get("preferences") or {})
    key = "personalizada"
    preferences[key] = {"label": value, "evidence_count": 1, "last_seen_at": _iso(_now())}
    row["preferences"] = preferences
    save_row(row)
    record_romantic_memory(character, user_id, "preferencia", "Preferência do casal", value, importance=3)
    return True, f"Preferência registrada: **{value}**. Ela tentará demonstrar carinho desse jeito quando fizer sentido."

def preferences_text(character, user_id):
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        return "Vocês ainda não estão namorando."
    preferences = row.get("preferences") or {}
    lines = ["**O que funciona no nosso relacionamento**"]
    if not preferences:
        lines.append("Ainda estamos descobrindo isso pela convivência.")
    else:
        lines.extend(f"- {v.get('label', k)}" for k, v in preferences.items() if isinstance(v, dict))
    return "\n".join(lines)

def _event_date(row):
    stamp = _parse(row.get("created_at") or row.get("occurred_at"))
    return stamp.strftime("%d/%m/%Y") if stamp else "data desconhecida"

def album_text(character, user_id, *, firsts_only=False, limit=15):
    row = get_row(character, user_id)
    if row.get("status") not in {"dating", "ended"}:
        return "Vocês ainda não têm uma história de namoro registrada."
    memories = get_romantic_memories(character, user_id, limit=100)
    if firsts_only:
        memories = [m for m in memories if str(m.get("kind") or "").startswith("primeiro_") or str(m.get("kind") or "").startswith("primeira_")]
    memories = list(reversed(memories[:max(1, min(int(limit), 30))]))
    if not memories:
        return "Ainda não há momentos registrados no álbum."
    title = "**As primeiras vezes de vocês**" if firsts_only else "**Álbum do casal**"
    lines = [title]
    for memory in memories:
        lines.append(f"- `{_event_date(memory)}` **{str(memory.get('title') or 'Momento')[:100]}** — {str(memory.get('context') or '')[:180]}")
    return "\n".join(lines)[:3800]

def couple_summary(character, user_id):
    row = get_row(character, user_id)
    memories = get_romantic_memories(character, user_id, limit=100)
    if row.get("status") not in {"dating", "ended"}:
        return "Vocês ainda não começaram um namoro."
    started = _parse(row.get("since"))
    ended = _parse(row.get("ended_at")) if row.get("status") == "ended" else None
    days = max(0, ((ended or _now()) - started).days) if started else 0
    highlights = [m for m in reversed(memories) if int(m.get("importance") or 0) >= 4][:5]
    day_label = "dia" if days == 1 else "dias"
    lines = [f"**A história de { _name(character) } e {row.get('user_name') or 'vocês'}**",
             f"Tempo de namoro: **{days} {day_label}**."]
    lines.extend(f"- {m.get('title')}: {ui.cortar(m.get('context') or '', 160)}" for m in highlights)
    if row.get("end_tone") == "amigavel":
        lines.append("O namoro terminou em respeito, e a amizade pode continuar.")
    return "\n".join(lines)[:3800]

def time_together_text(character, user_id, now=None):
    now = now or _now()
    row = get_row(character, user_id)
    since = _parse(row.get("since"))
    if not since:
        return "Vocês ainda não começaram a namorar."
    end = _parse(row.get("ended_at")) if row.get("status") == "ended" else None
    days = max(0, ((end or now) - since).days)
    months = months_together(since, end or now)
    day_label = "dia" if days == 1 else "dias"
    month_label = "1 mês" if months == 1 else f"{months} meses"
    if row.get("status") == "dating":
        next_date = next_anniversary(since, now)
        next_line = f"Próximo marco mensal: **{next_date.strftime('%d/%m/%Y')}**." if next_date else ""
        status_line = f"Vocês estão juntos há **{days} {day_label}** ({month_label} completos)."
    else:
        next_line = ""
        status_line = f"O namoro durou **{days} {day_label}** ({month_label} completos)."
    return f"**Tempo de vocês**\n{status_line}\n{next_line}".strip()

def clear_user_romance_data(character, user_id):
    """Apaga os dados deste casal e as notícias cruzadas mantidas pela irmã."""
    character = str(character or "").casefold()
    if not supports(character):
        return
    sister = _sister_of(character)
    _db().table("romance_memories").delete().eq("character", character).eq("user_id", str(user_id)).execute()
    if sister:
        for kind in ("noticia_irma", "noticia_termino_irma"):
            _db().table("romance_memories").delete().eq("character", sister).eq("user_id", str(user_id)).eq("kind", kind).execute()
    _db().table(TABLE).delete().eq("character", character).eq("user_id", str(user_id)).execute()


# ------------------------------------------- meritocracia & competições

def excuse_absence(character, user_id, days=1, reason="", now=None) -> tuple[bool, str]:
    """Permite ao parceiro avisar que não poderá conversar por 1..7 dias."""
    character = str(character or "").casefold()
    now = now or _now()
    row = get_row(character, user_id)
    if row.get("status") != "dating":
        return False, "Você só precisa avisar ausência quando está em um namoro ativo."
    safe_days = max(1, min(int(days or 1), 7))
    until = now + timedelta(days=safe_days)
    habits = dict(row.get("habits") or {})
    habits["excused_until"] = _iso(until)
    if reason:
        habits["excused_reason"] = str(reason).strip()[:120]
    row["habits"] = habits
    row["happiness"] = _clamp(int(row.get("happiness") or 0) + 1)
    save_row(row)
    record_romantic_memory(
        character, user_id, "ausencia_avisada",
        f"Ausência avisada ({safe_days} dia(s))",
        f"Avisou que ficaria fora até {until.strftime('%d/%m/%Y')}." + (f" Motivo: {reason[:120]}" if reason else ""),
        importance=2, now=now,
    )
    who = _name(character)
    return True, f"Obrigada por avisar! **{who}** entendeu e não vai descontar sua ausência até **{until.strftime('%d/%m/%Y')}**."


def user_surprise(character, user_id, user_name="", description="", now=None,
                  relationship=None) -> tuple[bool, str]:
    """Permite ao membro fazer uma surpresa para a personagem (recompensa esforço!).

    Só um gesto aceito inicia a espera: 12 h no namoro (felicidade) e 24 h
    fora dele (interesse).
    """
    character = str(character or "").casefold()
    now = now or _now()
    row = get_row(character, user_id)
    who = _name(character)
    dating = row.get("status") == "dating"
    habits = dict(row.get("habits") or {})
    key = "last_user_surprise_at" if dating else "last_surprise_interest_at"
    hours = 12 if dating else USER_SURPRISE_INTEREST_HOURS
    last = _parse(habits.get(key))
    if last and (now - last) < timedelta(hours=hours):
        if dating:
            return False, "Você já fez uma surpresa há pouco! Espere algumas horas para preparar outra."
        return False, f"**{who}** ainda está pensando no seu último gesto. Tente outra surpresa amanhã."
    if not dating and _score(relationship, "irritation_score", 0) >= 25:
        return False, f"**{who}** ainda está chateada com você. O gesto não rendeu nada desta vez."

    habits[key] = _iso(now)
    row["habits"] = habits
    row["last_seen_at"] = _iso(now)
    if user_name:
        row["user_name"] = str(user_name)[:100]
    detail = str(description or "um gesto carinhoso inesperado").strip()[:160]
    if dating:
        row["happiness"] = _clamp(int(row.get("happiness") or 0) + 12)
        if int(row.get("happiness") or 0) >= RECOVER_AT:
            row["warning_stage"] = 0
            row["unhappy_since"] = None
            row["stage_at"] = None
            row["breakup_notice_at"] = None
        save_row(row)
        record_romantic_memory(
            character, user_id, "surpresa_usuario",
            f"Surpresa de {user_name or 'você'}",
            f"Surpreendeu {who} com: {detail}", importance=4, now=now,
        )
        return True, f"**{who}** ficou radiante com a sua surpresa (_\"{detail}\"_). O relacionamento ficou muito mais forte!"
    row["interest"] = _clamp(int(row.get("interest") or 0) + USER_SURPRISE_INTEREST)
    save_row(row)
    return True, f"**{who}** ficou surpresa com o seu gesto (_\"{detail}\"_). Ela gostou de você um pouco mais!"


def choose_top_interest(rows) -> dict | None:
    """Escolhe o maior interesse romântico entre vínculos ativos/não encerrados."""
    candidates = []
    for raw in rows or []:
        row = dict(raw or {})
        status = str(row.get("status") or "none").casefold()
        user_id = str(row.get("user_id") or "").strip()
        try:
            interest = int(row.get("interest") or 0)
        except (TypeError, ValueError):
            continue
        if status not in {"none", "dating"} or not user_id.isdigit() or interest <= 0:
            continue
        row["interest"] = interest
        candidates.append(row)
    if not candidates:
        return None
    candidates.sort(
        key=lambda row: (
            int(row.get("interest") or 0),
            str(row.get("updated_at") or ""),
            str(row.get("user_id") or ""),
        ),
        reverse=True,
    )
    return candidates[0]


def get_top_romantic_interest(character) -> dict | None:
    """Retorna o membro com maior interesse romântico ativo desta personagem."""
    character = str(character or "").casefold()
    if not supports(character):
        return None
    result = (
        _db().table(TABLE)
        .select("character,user_id,user_name,interest,status,updated_at")
        .eq("character", character)
        .in_("status", ["none", "dating"])
        .gt("interest", 0)
        .order("interest", desc=True)
        .order("updated_at", desc=True)
        .limit(1)
        .execute()
    )
    return choose_top_interest(result.data or [])


def list_interested(character, min_interest=15, limit=10) -> list[dict]:
    """Lista todas as pessoas solteiras pelas quais a personagem tem interesse simultâneo."""
    character = str(character or "").casefold()
    if not supports(character):
        return []
    result = (
        _db().table(TABLE)
        .select("*")
        .eq("character", character)
        .eq("status", "none")
        .execute()
    )
    rows = [
        r for r in (result.data or [])
        if int(r.get("interest") or 0) >= int(min_interest)
    ]
    rows.sort(key=lambda r: int(r.get("interest") or 0), reverse=True)
    return rows[: max(1, int(limit))]


def crush_competition_text(character, *, mention=True, limit=5) -> tuple[str, list[str]]:
    """Monta a competição pública entre quem a personagem está gostando."""
    who = _name(character)
    interested = list_interested(character, min_interest=15, limit=limit)
    if not interested:
        return f"**{who}** ainda não demonstrou interesse especial em ninguém. Quem será o primeiro a se esforçar?", []
    medals = ["🥇", "🥈", "🥉"]
    lines = [f"💘 **Disputa pela atenção da {who}!**"]
    uids = []
    for idx, row in enumerate(interested):
        uid = str(row.get("user_id") or "")
        if uid:
            uids.append(uid)
        mark = medals[idx] if idx < len(medals) else f"`{idx + 1}.`"
        label = f"<@{uid}>" if (mention and uid.isdigit()) else str(row.get("user_name") or uid or "alguém")
        lines.append(f"{mark} {label} — chamando bastante a atenção dela")
    if len(interested) >= 2:
        lines.append("\n_Quem conversar todo dia, mandar presentes e se esforçar mais conquista primeiro!_")
    else:
        lines.append("\n_Alguém quer entrar nessa disputa? Converse todo dia e demonstre carinho!_")
    return "\n".join(lines), uids

