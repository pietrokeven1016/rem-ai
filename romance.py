"""Romance entre as personagens (Rem e Ram) e os membros.

O que este módulo faz:
  1. INTERESSE romântico (0-100): cresce devagar com convivência boa, cai com
     irritação. Um ajuste por dia, no máximo.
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

import os
import random
import re
import unicodedata
import calendar
from datetime import datetime, timedelta, timezone

import world_continuity as world

TABLE = "romance_state"
ROMANCE_CHARACTERS = ("rem", "ram")
CHARACTER_NAMES = {"rem": "Rem", "ram": "Ram"}
WORLD_LABEL = "Relacionamento"

# --------------------------------------------------------------- limites
ACCEPT_INTEREST = 55      # interesse mínimo para aceitar
ACCEPT_TRUST = 50
ACCEPT_AFFINITY = 55
MAX_IRRITATION = 30       # acima disso ela recusa por mágoa
REFUSAL_COOLDOWN_DAYS = 3
AFTER_BREAKUP_DAYS = 14   # depois de terminar, ela precisa de tempo

HAPPY_START = 70
UNHAPPY_AT = 30           # felicidade <= isto abre os avisos
BREAKUP_AT = 25           # felicidade <= isto, no estágio 2, leva ao término
RECOVER_AT = 45           # felicidade >= isto desfaz os avisos
ABSENCE_GRACE_DAYS = 7    # sumiço curto não pesa
ABSENCE_FLOOR = 35        # só por sumiço, a felicidade não cai abaixo disto
STAGE_DAYS = 3            # dias entre um aviso e o próximo
BREAKUP_NOTICE_HOURS = 24  # tempo que o dono tem para impedir o término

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
    """Quanto o interesse muda em um dia de convivência (-2 a +2)."""
    trust = _score(relationship, "trust_score", 50)
    affinity = _score(relationship, "affinity_score", 50)
    irritation = _score(relationship, "irritation_score", 0)
    if irritation >= 40:
        return -2
    if irritation >= 25:
        return -1
    if affinity >= 70 and trust >= 60 and irritation < 15:
        return 2
    if affinity >= 58 and trust >= 52 and irritation < 25:
        return 1
    return 0


def happiness_delta(relationship, days_absent: float) -> tuple[int, bool]:
    """Balanço diário da felicidade no namoro.

    Devolve (variação, so_por_sumico). Sumiço curto não pesa, e o sumiço
    sozinho nunca derruba a felicidade abaixo de ABSENCE_FLOOR (sem mecânica
    de culpa por ausência).
    """
    trust = _score(relationship, "trust_score", 50)
    affinity = _score(relationship, "affinity_score", 50)
    irritation = _score(relationship, "irritation_score", 0)
    if irritation >= 60:
        return -5, False
    if irritation >= 40:
        return -3, False
    if irritation >= 25:
        return -1, False
    if days_absent > ABSENCE_GRACE_DAYS:
        return -1, True
    if days_absent <= 2 and affinity >= 55 and trust >= 50:
        return 1, False
    return 0, False


def proposal_decision(relationship, row, *, occupied: bool, now=None) -> tuple[bool, str]:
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
    if (int(row.get("interest") or 0) < ACCEPT_INTEREST
            or _score(relationship, "trust_score", 50) < ACCEPT_TRUST
            or _score(relationship, "affinity_score", 50) < ACCEPT_AFFINITY):
        return False, "cedo"
    return True, "aceita"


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
}


def line(character, key, name) -> str:
    table = _LINES.get(str(character).casefold(), _LINES["rem"])
    return table.get(key, table["cedo"]).format(n=name)


_TALK = {
    "rem": "{n}... Rem precisa conversar com você sobre nós. Quando puder, por favor.",
    "ram": "{n}. Precisamos conversar sobre nós dois. Ram não vai repetir.",
}
_BREAKUP = {
    "rem": "{n}... Rem precisa dizer uma coisa difícil. Faz muito tempo que Rem não está "
           "feliz, e Rem acha melhor terminarmos. Obrigada por tudo o que vivemos.",
    "ram": "{n}. Ram vai ser direta: acabou. Faz tempo que não está funcionando, e Ram "
           "não vai fingir o contrário.",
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
    if interest >= ACCEPT_INTEREST - 10:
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
        if str(row.get("last_interest_day") or "")[:10] != today:
            changes["interest"] = _clamp(int(row.get("interest") or 0) + interest_delta(relationship))
            changes["last_interest_day"] = today
        row.update(changes)
        if row.get("status") == "dating":
            _maybe_schedule_surprise(row, now)
            _refresh_relationship_phase(row, now=now)
            save_row(row)
            if user_message:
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
        # Não mexemos na memória: só reconhecemos e passamos a acompanhar.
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
        sister = "ram" if character == "rem" else "rem"
        record_romantic_memory(sister, user_id, "noticia_irma",
            f"{_name(character)} já está namorando {user_name}",
            f"A irmã já está em um relacionamento com {user_name}. Observe como ela está sendo tratada.",
            importance=4, now=now, require_dating=False)
        return line(character, "ja_namoram", user_name), False

    sister = "ram" if character == "rem" else "rem"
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
                    "relationship_phase": "inicio"})
        row.update({"next_surprise_at": _iso(now + timedelta(days=random.randint(14, 30))),
                    "last_anniversary_months": 0, "nickname": row.get("nickname") or ""})
        save_row(row)
        record_romantic_memory(character, user_id, "inicio_namoro", "Começo do namoro",
                               "O casal começou a namorar.", importance=5, now=now)
        sister = "ram" if character == "rem" else "rem"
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
                "breakup_notice_at": None, "protected": False})
    save_row(row)
    sister = "ram" if str(character).casefold() == "rem" else "rem"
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
    if amicable:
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
        sister = "ram" if str(character).casefold() == "rem" else "rem"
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
    delta, only_absence = happiness_delta(relationship, days_absent)
    old = int(row.get("happiness") or 0)
    new = _clamp(old + delta)
    if only_absence and delta < 0:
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
        else:
            lines.append("Traço romântico da Ram: demonstra afeto por provocações carinhosas, valoriza atitudes e gosta de ser surpreendida sem exageros.")
        if nickname:
            lines.append(f"O apelido carinhoso que o casal usa é '{nickname}'. Use com naturalidade, sem repetir em toda fala.")
        if row.get("absence_reaction_pending"):
            days_absent = max(7, int(row.get("days_absent_on_return") or 7))
            if str(character).casefold() == "rem":
                lines.append(f"O membro voltou depois de {days_absent} dias sem conversar. Receba-o com carinho e diga naturalmente que sentiu sua falta, sem fazê-lo se sentir culpado.")
            else:
                lines.append(f"O membro voltou depois de {days_absent} dias. Ram pode provocá-lo por ter sumido, mas deixe transparecer que percebeu sua ausência e ficou contente com o retorno.")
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

    # A irmã também percebe o namoro alheio e forma uma opinião própria.
    sister = "ram" if str(character).casefold() == "rem" else "rem"
    sister_relationship_active = False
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
    if interest >= 40 and row.get("status") == "none" and not sister_relationship_active:
        lines.append(f"[Romance] {who} começa a gostar de {name} de um jeito que ainda não sabe nomear. Pode haver timidez, mas ela NÃO se declara e não puxa romance se o membro não puxar.")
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
    sister = "ram" if character == "rem" else "rem"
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
}

_SURPRISE_LINES = {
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
}

_GIFT_IDEAS = {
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
}

_DATE_INVITE_LINES = {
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
            f"({'doce, dedicada e carinhosa' if who == 'Rem' else 'orgulhosa, provocadora e carinhosa nas entrelinhas'})."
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
        kwargs = {"temperature": 0.92, "max_output_tokens": 200}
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
        if 20 <= len(text) <= 600:
            return text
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
             "ram": "Ram vai ouvir. Mas não espere que ela finja que nada aconteceu."}
    return names[str(character).casefold()]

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
    lines.extend(f"- {m.get('title')}: {str(m.get('context') or '')[:160]}" for m in highlights)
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
    sister = "ram" if character == "rem" else "rem"
    _db().table("romance_memories").delete().eq("character", character).eq("user_id", str(user_id)).execute()
    for kind in ("noticia_irma", "noticia_termino_irma"):
        _db().table("romance_memories").delete().eq("character", sister).eq("user_id", str(user_id)).eq("kind", kind).execute()
    _db().table(TABLE).delete().eq("character", character).eq("user_id", str(user_id)).execute()

