"""Memória de Continuidade Global: a história das próprias personagens.

As outras memórias do projeto são sempre "personagem + membro". Esta é
diferente: guarda o que acontece NA VIDA da personagem (um namoro, um
término, uma investigação em curso) e vale para qualquer pessoa que
converse com ela.

Três partes:
  1. Estado atual (`world_state`): situações que continuam verdadeiras até
     alguém alterá-las. Ex.: Rem | Relacionamento | Namorando Pietro.
  2. Histórico (`world_events`): cada mudança vira um registro permanente.
     O passado não se perde quando o estado atual muda.
  3. Contextualização (`build_world_context`): toda resposta consulta o que
     é relevante, sem depender de quem está falando.

Também há um mecanismo de iniciativa: acontecimentos recentes podem ser
comentados espontaneamente (`pick_event_to_share`).

Os registros têm duas origens (`source`): `admin` (cadastrados no painel) e
`auto` (capturados pelas próprias personagens durante as conversas, ver
`world_capture.py`). Um registro automático pode ficar `pending` até o
administrador aprová-lo no painel. Acontecimentos fixados (`pinned`) são
"marcos" que voltam ao prompt sempre, mesmo muito tempo depois.

O cliente do Supabase é resolvido sob demanda, então o módulo pode ser
importado em testes sem variáveis de ambiente.
"""
from __future__ import annotations

import re
import time
import unicodedata
from datetime import datetime, timezone

CHARACTERS = ("rem", "ram", "echidna", "shaula")
SISTERS = {"rem", "ram"}
AUDIENCES = ("self", "sisters", "all")

CHARACTER_NAMES = {"rem": "Rem", "ram": "Ram", "echidna": "Echidna", "shaula": "Shaula"}

# Rem e Ram vivem juntas e sabem a vida uma da outra. A Echidna vive à parte:
# só o administrador decide se o mundo dela chega às outras.
DEFAULT_AUDIENCE = {"rem": "sisters", "ram": "sisters", "echidna": "self", "shaula": "self"}

MAX_STATE_VALUE = 300
MAX_STATE_LABEL = 40
MAX_EVENT_SUMMARY = 400
SOURCES = ("admin", "auto")
STATUSES = ("active", "pending")

# Quantos acontecimentos entram no prompt (os mais recentes) e quantos mais
# antigos podem voltar por relevância ao assunto da mensagem.
RECENT_EVENTS_IN_PROMPT = 8
RELATED_EVENTS_IN_PROMPT = 3
# Marcos fixados que sempre voltam ao prompt, e acontecimentos em que o
# membro que está conversando participou (voltam mesmo que sejam antigos).
PINNED_EVENTS_IN_PROMPT = 5
MEMBER_EVENTS_IN_PROMPT = 3
EVENT_FETCH_LIMIT = 200
# Teto do bloco no prompt: o que passar disso sai do fim (o menos prioritário).
MAX_CONTEXT_CHARS = 3800

# Iniciativa própria: só acontecimentos novos, poucas vezes.
FRESH_EVENT_MAX_AGE_HOURS = 72
FRESH_EVENT_MAX_SHARES = 2

CACHE_TTL = 60  # segundos

# Permite que os testes (ou o main.py) injetem o cliente.
client = None

_cache: dict = {"at": 0.0, "states": None, "events": None}


# ------------------------------------------------------------------ infra

def _db():
    if client is not None:
        return client
    from memory import supabase  # import tardio: exige variáveis de ambiente

    return supabase


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def invalidate_cache() -> None:
    _cache.update({"at": 0.0, "states": None, "events": None})


def normalize_character(character) -> str:
    value = str(character or "").strip().casefold()
    if value not in CHARACTERS:
        raise ValueError("Personagem precisa ser 'rem', 'ram', 'echidna' ou 'shaula'.")
    return value


def normalize_audience(audience, character) -> str:
    """Valida a audiência; vazio/None usa o padrão da personagem."""
    if audience is None or str(audience).strip() == "":
        return DEFAULT_AUDIENCE[character]
    value = str(audience).strip().casefold()
    if value not in AUDIENCES:
        raise ValueError("Audiência precisa ser 'self', 'sisters' ou 'all'.")
    return value


def slugify(text) -> str:
    """'Relacionamento amoroso' -> 'relacionamento_amoroso'."""
    raw = unicodedata.normalize("NFKD", str(text or ""))
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    slug = re.sub(r"[^a-z0-9]+", "_", raw.casefold()).strip("_")
    return slug[:60]


def is_visible_to(viewer, owner, audience) -> bool:
    """A personagem `viewer` pode saber de um registro de `owner`?"""
    viewer = str(viewer or "").casefold()
    owner = str(owner or "").casefold()
    audience = str(audience or "").casefold()
    if viewer == owner:
        return True
    if audience == "all":
        return True
    if audience == "sisters":
        return viewer in SISTERS and owner in SISTERS
    return False


# ----------------------------------------------------------------- estado

def _clean_member(user_id, name):
    uid = str(user_id).strip() if user_id not in (None, "") else None
    return uid, str(name or "").strip()[:100]


def set_state(character, label, value, audience=None, event_text=None, *,
              source="admin", subject_user_id=None, subject_name="",
              event_kwargs=None) -> dict:
    """Define (ou substitui) uma situação atual da personagem.

    Se `event_text` for informado, também grava o acontecimento no histórico
    para que o passado não se perca quando o estado mudar. Uma situação
    definida pelo administrador volta a ser `source='admin'`: ele tem a
    palavra final sobre o que é verdade.
    """
    character = normalize_character(character)
    label = str(label or "").strip()[:MAX_STATE_LABEL]
    key = slugify(label)
    value = str(value or "").strip()
    if not key:
        raise ValueError("Dê um nome à situação (ex.: Relacionamento).")
    if not value:
        raise ValueError("A situação não pode ficar vazia.")
    if len(value) > MAX_STATE_VALUE:
        raise ValueError(f"A situação deve ter no máximo {MAX_STATE_VALUE} caracteres.")
    if source not in SOURCES:
        raise ValueError("Origem precisa ser 'admin' ou 'auto'.")
    audience = normalize_audience(audience, character)
    uid, uname = _clean_member(subject_user_id, subject_name)

    row = {
        "character": character,
        "state_key": key,
        "label": label,
        "state_value": value,
        "audience": audience,
        "source": source,
        "subject_user_id": uid,
        "subject_name": uname,
        "updated_at": _now_iso(),
    }
    _db().table("world_state").upsert(row, on_conflict="character,state_key").execute()
    invalidate_cache()
    if event_text and str(event_text).strip():
        add_event(character, event_text, audience, **(event_kwargs or {}))
    return row


def update_state(character, state_key, value=None, audience=None) -> dict:
    """Corrige o texto e/ou a audiência de uma situação existente."""
    character = normalize_character(character)
    key = str(state_key or "").strip()
    changes = {"updated_at": _now_iso(), "source": "admin"}
    if value is not None:
        value = str(value).strip()
        if not value:
            raise ValueError("A situação não pode ficar vazia.")
        if len(value) > MAX_STATE_VALUE:
            raise ValueError(f"A situação deve ter no máximo {MAX_STATE_VALUE} caracteres.")
        changes["state_value"] = value
    if audience is not None:
        changes["audience"] = normalize_audience(audience, character)
    _db().table("world_state").update(changes).eq("character", character).eq(
        "state_key", key
    ).execute()
    invalidate_cache()
    return changes


def clear_state(character, state_key, event_text=None) -> bool:
    character = normalize_character(character)
    key = str(state_key or "").strip()
    if not key:
        raise ValueError("Informe qual situação remover.")
    existing = (
        _db().table("world_state").select("audience")
        .eq("character", character).eq("state_key", key).limit(1).execute()
    )
    audience = (existing.data[0].get("audience") if existing.data else None)
    _db().table("world_state").delete().eq("character", character).eq(
        "state_key", key
    ).execute()
    invalidate_cache()
    if event_text and str(event_text).strip():
        add_event(character, event_text, audience)
    return True


def list_states(character=None) -> list[dict]:
    query = _db().table("world_state").select("*")
    if character:
        query = query.eq("character", normalize_character(character))
    result = query.order("updated_at", desc=True).limit(100).execute()
    return result.data or []


def get_state(character, state_key):
    character = normalize_character(character)
    result = (
        _db().table("world_state").select("*")
        .eq("character", character).eq("state_key", str(state_key)).limit(1).execute()
    )
    return result.data[0] if result.data else None


# -------------------------------------------------------------- histórico

def add_event(character, summary, audience=None, *, source="admin",
              status="active", event_type="other", pinned=False,
              subject_user_id=None, subject_name="", evidence="",
              fingerprint=None, channel_id=None, message_id=None,
              proposed_label=None, proposed_value=None) -> dict:
    character = normalize_character(character)
    text = str(summary or "").strip()
    if not text:
        raise ValueError("O acontecimento não pode ficar vazio.")
    if len(text) > MAX_EVENT_SUMMARY:
        raise ValueError(f"O acontecimento deve ter no máximo {MAX_EVENT_SUMMARY} caracteres.")
    if source not in SOURCES:
        raise ValueError("Origem precisa ser 'admin' ou 'auto'.")
    if status not in STATUSES:
        raise ValueError("Status precisa ser 'active' ou 'pending'.")
    uid, uname = _clean_member(subject_user_id, subject_name)
    row = {
        "character": character,
        "summary": text,
        "audience": normalize_audience(audience, character),
        "source": source,
        "status": status,
        "event_type": str(event_type or "other")[:60],
        "pinned": bool(pinned),
        "subject_user_id": uid,
        "subject_name": uname,
        "evidence": str(evidence or "")[:300],
        "fingerprint": fingerprint,
        "source_channel_id": str(channel_id) if channel_id else None,
        "source_message_id": str(message_id) if message_id else None,
        "proposed_label": (str(proposed_label)[:MAX_STATE_LABEL] if proposed_label else None),
        "proposed_value": (str(proposed_value)[:MAX_STATE_VALUE] if proposed_value else None),
    }
    result = _db().table("world_events").insert(row).execute()
    invalidate_cache()
    return (result.data[0] if getattr(result, "data", None) else row)


def update_event(event_id, summary=None, audience=None, pinned=None) -> dict:
    """Corrige texto, audiência ou fixação de um acontecimento."""
    event_id = int(event_id)
    changes: dict = {}
    if summary is not None:
        text = str(summary).strip()
        if not text:
            raise ValueError("O acontecimento não pode ficar vazio.")
        if len(text) > MAX_EVENT_SUMMARY:
            raise ValueError(f"O acontecimento deve ter no máximo {MAX_EVENT_SUMMARY} caracteres.")
        changes["summary"] = text
    if audience is not None:
        current = (
            _db().table("world_events").select("character")
            .eq("id", event_id).limit(1).execute()
        )
        owner = current.data[0].get("character") if current.data else "rem"
        changes["audience"] = normalize_audience(audience, owner)
    if pinned is not None:
        changes["pinned"] = bool(pinned)
    if not changes:
        return {}
    _db().table("world_events").update(changes).eq("id", event_id).execute()
    invalidate_cache()
    return changes


def get_event(event_id):
    result = (
        _db().table("world_events").select("*").eq("id", int(event_id)).limit(1).execute()
    )
    return result.data[0] if result.data else None


def find_event_by_fingerprint(fingerprint):
    if not fingerprint:
        return None
    result = (
        _db().table("world_events").select("id")
        .eq("fingerprint", str(fingerprint)).limit(1).execute()
    )
    return result.data[0] if result.data else None


def list_events(character=None, limit=25, status=None) -> list[dict]:
    query = _db().table("world_events").select("*")
    if character:
        query = query.eq("character", normalize_character(character))
    if status:
        query = query.eq("status", status)
    result = query.order("created_at", desc=True).limit(
        max(1, min(int(limit), EVENT_FETCH_LIMIT))
    ).execute()
    return result.data or []


def list_pending(character=None, limit=25) -> list[dict]:
    """Registros automáticos que aguardam aprovação do administrador."""
    return list_events(character, limit, status="pending")


def approve_event(event_id) -> dict:
    """Ativa um registro pendente e aplica a situação que ele propunha."""
    event = get_event(event_id)
    if not event:
        raise ValueError("Acontecimento não encontrado.")
    _db().table("world_events").update(
        {"status": "active", "proposed_label": None, "proposed_value": None}
    ).eq("id", int(event_id)).execute()
    invalidate_cache()
    label, value = event.get("proposed_label"), event.get("proposed_value")
    if label and value:
        set_state(
            event["character"], label, value, event.get("audience"),
            source="auto", subject_user_id=event.get("subject_user_id"),
            subject_name=event.get("subject_name") or "",
        )
    return event


def delete_event(event_id) -> bool:
    _db().table("world_events").delete().eq("id", int(event_id)).execute()
    invalidate_cache()
    return True


def remove_user_contributions(user_id) -> int:
    """Apaga o que foi capturado automaticamente sobre um membro.

    Usado quando o membro limpa a própria memória. Registros cadastrados
    pelo administrador não são tocados.
    """
    uid = str(user_id or "").strip()
    if not uid:
        return 0
    for table in ("world_events", "world_state"):
        _db().table(table).delete().eq("subject_user_id", uid).eq("source", "auto").execute()
    invalidate_cache()
    return 1


# ---------------------------------------------------------- consulta/cache

def _load_all() -> tuple[list[dict], list[dict]]:
    """Estados e acontecimentos de todas as personagens, com cache curto.

    Os marcos fixados são buscados à parte: assim um marco antigo nunca sai
    do prompt só porque já passou dos últimos acontecimentos carregados.
    """
    now = time.monotonic()
    if _cache["states"] is not None and now - _cache["at"] <= CACHE_TTL:
        return _cache["states"], _cache["events"]
    states = list_states()
    events = [e for e in list_events(limit=EVENT_FETCH_LIMIT) if _is_active(e)]
    seen = {e.get("id") for e in events}
    try:
        pinned = (
            _db().table("world_events").select("*").eq("pinned", True)
            .order("created_at", desc=True).limit(50).execute().data or []
        )
    except Exception as error:
        print(f"[CONTINUIDADE] Falha ao carregar marcos: {type(error).__name__}")
        pinned = []
    events += [e for e in pinned if e.get("id") not in seen and _is_active(e)]
    _cache.update({"at": now, "states": states, "events": events})
    return states, events


def _is_active(event) -> bool:
    return str(event.get("status") or "active") == "active"


def _words(text) -> set[str]:
    return {w for w in re.findall(r"\w+", str(text or "").casefold()) if len(w) >= 5}


def _age_label(created_at) -> str:
    try:
        stamp = datetime.fromisoformat(str(created_at).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        days = (datetime.now(timezone.utc) - stamp).days
    except (ValueError, TypeError):
        return ""
    if days <= 0:
        return "hoje"
    if days == 1:
        return "ontem"
    if days < 30:
        return f"há {days} dias"
    months = days // 30
    return f"há {months} meses" if months > 1 else "há 1 mês"


def visible_states(viewer) -> list[dict]:
    states, _ = _load_all()
    return [
        s for s in states
        if is_visible_to(viewer, s.get("character"), s.get("audience"))
    ]


def _select_events(viewer, message="", user_id=None):
    """Devolve (marcos, demais): fixados + recentes + ligados ao assunto/membro."""
    _, events = _load_all()
    pool = [
        e for e in events
        if is_visible_to(viewer, e.get("character"), e.get("audience"))
    ]
    pool.sort(key=lambda e: str(e.get("created_at") or ""), reverse=True)

    pinned = [e for e in pool if e.get("pinned")][:PINNED_EVENTS_IN_PROMPT]
    taken = {id(e) for e in pinned}
    rest = [e for e in pool if id(e) not in taken]

    recent = rest[:RECENT_EVENTS_IN_PROMPT]
    taken |= {id(e) for e in recent}

    related = []
    wanted = _words(message)
    if wanted:
        for event in rest[RECENT_EVENTS_IN_PROMPT:]:
            if id(event) in taken:
                continue
            if wanted & _words(event.get("summary")):
                related.append(event)
            if len(related) >= RELATED_EVENTS_IN_PROMPT:
                break
        taken |= {id(e) for e in related}

    member = []
    if user_id not in (None, ""):
        uid = str(user_id)
        for event in rest[RECENT_EVENTS_IN_PROMPT:]:
            if id(event) in taken:
                continue
            if str(event.get("subject_user_id") or "") == uid:
                member.append(event)
            if len(member) >= MEMBER_EVENTS_IN_PROMPT:
                break
    return pinned, recent + related + member


def visible_events(viewer, message="", user_id=None) -> list[dict]:
    """Os mais recentes + marcos + alguns antigos ligados ao assunto/membro."""
    pinned, others = _select_events(viewer, message, user_id)
    return pinned + others


# ------------------------------------------------------------- o prompt

def _owner_label(viewer, owner) -> str:
    if viewer == owner:
        return "VOCÊ"
    if viewer in SISTERS and owner in SISTERS:
        return f"{CHARACTER_NAMES[owner].upper()} (sua irmã gêmea)"
    return CHARACTER_NAMES.get(owner, owner).upper()


_RULES = (
    "REGRA DE CONTINUIDADE: isto é a trajetória real de vocês dentro da história. "
    "Trate como fatos vividos e recorde em primeira pessoa quando fizer sentido, "
    "com sentimentos coerentes. Vale para QUALQUER membro: não importa se esta é a "
    "primeira conversa dele com você nem se ele sabe do assunto. Não force o tema "
    "em toda resposta: traga-o quando for relevante ou natural. Não invente "
    "detalhes além do que está escrito. Não contradiga estes registros. Se uma "
    "situação mudou (por exemplo, um término), a atual vale e o passado continua "
    "sendo lembrança. Nunca diga que isto vem de um painel, banco de dados ou "
    "administrador."
)


def _event_line(event, label_for) -> str:
    owner = str(event.get("character"))
    when = _age_label(event.get("created_at"))
    text = str(event.get("summary") or "").strip()[:MAX_EVENT_SUMMARY]
    if not text:
        return ""
    prefix = f"[{when}] " if when else ""
    return f"- {prefix}{label_for(owner)}: {text}"


def _render(states, events, label_for, heading, pinned=()) -> str:
    if not states and not events and not pinned:
        return ""
    head = [heading]
    if states:
        head.append("SITUAÇÕES ATUAIS (continuam verdadeiras até serem alteradas):")
        for state in states:
            owner = str(state.get("character"))
            label = str(state.get("label") or state.get("state_key") or "").strip()
            value = str(state.get("state_value") or "").strip()[:MAX_STATE_VALUE]
            if value:
                head.append(f"- {label_for(owner)} — {label}: {value}")

    pinned_lines = [ln for ln in (_event_line(e, label_for) for e in pinned) if ln]
    event_lines = [ln for ln in (_event_line(e, label_for) for e in events) if ln]

    def assemble(p_lines, e_lines):
        out = list(head)
        if p_lines:
            out.append("MARCOS DA HISTÓRIA (sempre lembrados, mesmo os antigos):")
            out.extend(p_lines)
        if e_lines:
            out.append("ACONTECIMENTOS (do mais recente para o mais antigo):")
            out.extend(e_lines)
        out.append(_RULES)
        return "\n".join(out)

    text = assemble(pinned_lines, event_lines)
    # Teto de tamanho: sai primeiro o que é menos prioritário (o fim da lista
    # de acontecimentos, depois os marcos mais antigos). Situações ficam.
    while len(text) > MAX_CONTEXT_CHARS and (event_lines or len(pinned_lines) > 1):
        if event_lines:
            event_lines.pop()
        else:
            pinned_lines.pop()
        text = assemble(pinned_lines, event_lines)
    return text


def build_world_context(viewer, message="", user_id=None) -> str:
    """Bloco de prompt com a continuidade que `viewer` conhece.

    `user_id` (opcional) traz de volta acontecimentos antigos em que o membro
    que está conversando participou. Devolve string vazia quando não há nada
    registrado, ou se o banco falhar (a resposta da personagem nunca pode
    quebrar por causa disto).
    """
    viewer = str(viewer or "").casefold()
    if viewer not in CHARACTERS:
        return ""
    try:
        states = visible_states(viewer)
        pinned, events = _select_events(viewer, message, user_id)
    except Exception as error:
        print(f"[CONTINUIDADE] Falha ao carregar contexto de {viewer}: "
              f"{type(error).__name__}: {str(error)[:160]}")
        return ""
    # Primeiro as situações da própria personagem, depois as das outras.
    states = sorted(states, key=lambda s: (s.get("character") != viewer,
                                           str(s.get("character"))))
    return _render(
        states, events, lambda owner: _owner_label(viewer, owner),
        "CONTINUIDADE GLOBAL — A HISTÓRIA DA SUA PRÓPRIA VIDA "
        "(vale para qualquer pessoa com quem você fale):",
        pinned=pinned,
    )


def build_sisters_context(message="") -> str:
    """Visão neutra do que Rem e Ram compartilham, para cenas das duas juntas."""
    try:
        states = [s for s in visible_states("rem") if s.get("character") in SISTERS
                  and s.get("audience") != "self"]
        pinned, events = _select_events("rem", message)
        events = [e for e in events if e.get("character") in SISTERS
                  and e.get("audience") != "self"]
        pinned = [e for e in pinned if e.get("character") in SISTERS
                  and e.get("audience") != "self"]
    except Exception as error:
        print(f"[CONTINUIDADE] Falha ao carregar contexto das irmãs: "
              f"{type(error).__name__}: {str(error)[:160]}")
        return ""
    return _render(
        states, events, lambda owner: CHARACTER_NAMES.get(owner, owner).upper(),
        "CONTINUIDADE GLOBAL — O QUE ACONTECEU NA VIDA DE REM E RAM "
        "(as duas sabem disto):",
        pinned=pinned,
    )


# ------------------------------------------------------ iniciativa própria

def pick_event_to_share(character, now=None):
    """Acontecimento recente da própria personagem que ela ainda pode comentar.

    Só vale para registros dela mesma, novos (até 72 h) e comentados poucas
    vezes, para não virar disco riscado.
    """
    try:
        character = normalize_character(character)
        _, events = _load_all()
    except Exception as error:
        print(f"[CONTINUIDADE] Falha ao escolher acontecimento: {type(error).__name__}")
        return None
    current = now or datetime.now(timezone.utc)
    for event in sorted(events, key=lambda e: str(e.get("created_at") or ""), reverse=True):
        if event.get("character") != character:
            continue
        if int(event.get("share_count") or 0) >= FRESH_EVENT_MAX_SHARES:
            continue
        try:
            stamp = datetime.fromisoformat(str(event.get("created_at")).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            continue
        if (current - stamp).total_seconds() > FRESH_EVENT_MAX_AGE_HOURS * 3600:
            break  # ordenado: os próximos são ainda mais antigos
        return event
    return None


def mark_event_shared(event_id) -> None:
    try:
        row = (
            _db().table("world_events").select("share_count")
            .eq("id", int(event_id)).limit(1).execute()
        )
        count = int((row.data[0].get("share_count") if row.data else 0) or 0)
        _db().table("world_events").update({
            "share_count": count + 1,
            "last_shared_at": _now_iso(),
        }).eq("id", int(event_id)).execute()
        invalidate_cache()
    except Exception as error:
        print(f"[CONTINUIDADE] Falha ao marcar acontecimento: {type(error).__name__}")


def build_share_hint(character):
    """(texto, id) para a iniciativa espontânea; ("", None) se não houver."""
    event = pick_event_to_share(character)
    if not event:
        return "", None
    text = str(event.get("summary") or "").strip()[:MAX_EVENT_SUMMARY]
    if not text:
        return "", None
    hint = (
        "ACONTECIMENTO RECENTE DA SUA VIDA QUE VOCÊ PODE COMENTAR POR INICIATIVA PRÓPRIA:\n"
        f"- {text}\n"
        "Se combinar com o momento, puxe o assunto sobre isso com naturalidade, do seu "
        "jeito, em primeira pessoa. Não explique como se fosse um anúncio nem invente "
        "detalhes que não estão escritos."
    )
    return hint, event.get("id")
