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
import re
import unicodedata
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
    "warning_stage": 0, "end_reason": "",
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

def register_interaction(character, user_id, user_name, relationship, now=None) -> dict | None:
    """Chamada a cada conversa. Marca a última vez que o membro apareceu e
    aplica no máximo UM ajuste de interesse por dia. Nunca levanta exceção."""
    if not (enabled() and supports(character)):
        return None
    now = now or _now()
    try:
        row = get_row(character, user_id)
        today = now.date().isoformat()
        changes = {"last_seen_at": _iso(now)}
        if user_name and user_name != row.get("user_name"):
            changes["user_name"] = str(user_name)[:100]
        if str(row.get("last_interest_day") or "")[:10] != today:
            changes["interest"] = _clamp(int(row.get("interest") or 0) + interest_delta(relationship))
            changes["last_interest_day"] = today
        row.update(changes)
        save_row(row)
        return row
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
        row.update({"status": "dating", "protected": True,
                    "since": row.get("since") or _iso(now),
                    "happiness": max(int(row.get("happiness") or 0), HAPPY_START)})
        save_row(row)
        return line(character, "ja_namoram", user_name), False

    occupied = world_occupied_by_other(character, user_id, user_name)
    if not occupied:
        others = [r for r in list_dating(character) if str(r.get("user_id")) != str(user_id)]
        occupied = bool(others)

    accepted, reason = proposal_decision(relationship, row, occupied=occupied, now=now)
    if accepted:
        row.update({"status": "dating", "since": _iso(now), "happiness": HAPPY_START,
                    "warning_stage": 0, "unhappy_since": None, "stage_at": None,
                    "breakup_notice_at": None, "ended_at": None, "end_reason": "",
                    "protected": False})
        save_row(row)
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
    row.update({"status": "ended", "ended_at": _iso(now), "end_reason": str(reason)[:40],
                "warning_stage": 0, "unhappy_since": None, "stage_at": None,
                "breakup_notice_at": None, "protected": False})
    save_row(row)
    who = _name(character)
    cause = {"tristeza": "porque não estava mais feliz",
             "membro": "a pedido dele(a)", "dono": "por decisão do dono"}.get(reason, "")
    summary = f"{who} terminou o namoro com {name}" + (f", {cause}." if cause else ".")
    _write_world(
        character, user_id, name,
        value=f"Terminou o namoro com {name}"[:world.MAX_STATE_VALUE],
        summary=summary, event_type="relationship_ended",
    )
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
        row.update({"status": "dating", "since": row.get("since") or _iso(now),
                    "interest": 100, "happiness": max(int(row.get("happiness") or 0), HAPPY_START)})
    row["protected"] = bool(flag)
    if flag:
        row.update({"warning_stage": 0, "unhappy_since": None, "stage_at": None,
                    "breakup_notice_at": None})
    save_row(row)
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
    """Roda o balanço de todos os namoros de uma personagem.

    `get_relationship(user_id)` devolve a relação do membro. Devolve uma lista
    de {'row', 'action'} para o chamador avisar o dono e o canal. O término
    ('end') já é aplicado aqui.
    """
    results = []
    if not (enabled() and supports(character)):
        return results
    now = now or _now()
    for row in list_dating(character):
        try:
            relationship = get_relationship(str(row.get("user_id")))
            changes, action = tick_row(row, relationship, now)
            if not changes:
                continue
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
    """Instruções de atuação sobre o romance com quem está falando. Vazio quando
    não há nada a dizer. Nunca revela números."""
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
        "revele números nem o sistema de romance."
    )
    if row.get("status") == "dating":
        mood = mood_label(int(row.get("happiness") or 0))
        stage = int(row.get("warning_stage") or 0)
        lines = [f"[Romance] {who} namora {name} e se sente {mood} no relacionamento."]
        if stage == 1:
            lines.append("Ela anda um pouco triste e pode deixar isso escapar, sem fazer drama.")
        elif stage == 2:
            lines.append("Ela está infeliz há dias. Em algum momento da conversa, diga com "
                         "sinceridade que precisa conversar sobre a relação.")
        elif stage >= 3:
            lines.append("Ela está prestes a terminar e já tomou a decisão no coração; "
                         "mostre isso com tristeza, sem agressão.")
        lines.append("Ela pode demonstrar carinho, ciúme leve e saudade, sem exagero.")
        lines.append(limits)
        return "\n".join(lines)
    interest = int(row.get("interest") or 0)
    if interest >= 40:
        return (
            f"[Romance] {who} começa a gostar de {name} de um jeito que ainda não "
            "sabe nomear. Pode haver timidez ou um ciúme leve, mas ela NÃO se declara "
            "e não puxa romance se o membro não puxar.\n" + limits
        )
    return ""
