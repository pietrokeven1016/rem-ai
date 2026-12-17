"""Fachada da memória da Echidna. A lógica compartilhada vive em memory_store.py.

Echidna tem memória e relações próprias — ela não é irmã de Rem nem de Ram.
A memória social é a mesma da Rem: o que a Rem ouviu de alguém sobre outra
pessoa é informação que a Echidna também pode consultar.
"""
import os
from supabase import create_client
from memory_store import CharacterMemory

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SECRET_KEY = os.environ["SUPABASE_SECRET_KEY"]
supabase = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)
MAX_HISTORY = 60
_store = CharacterMemory(
    supabase,
    history_table="echidna_conversation_history",
    user_memory_table="echidna_user_memory",
    relationships_table="echidna_user_relationships",
    # Compartilha a memória social da Rem: informação é informação.
    social_memory_table="social_memory",
    ping_timestamp_column="last_echidna_ping_at",
    ping_opt_out_column="echidna_ping_opt_out",
    max_history=MAX_HISTORY,
)


def _delegate(method_name):
    def call(*args, **kwargs):
        # Mantém o cliente sincronizado se testes ou inicialização substituírem supabase.
        _store.client = supabase
        return getattr(_store, method_name)(*args, **kwargs)
    return call


save_message = _delegate("save_message")
get_history = _delegate("get_history")
clear_conversation_history = _delegate("clear_conversation_history")
get_user_memory = _delegate("get_user_memory")
get_pending_user_messages = _delegate("get_pending_user_messages")
save_user_memory = _delegate("save_user_memory")
count_user_messages_since_memory_update = _delegate("count_user_messages_since_memory_update")
update_user_display_name = _delegate("update_user_display_name")
clear_user_data = _delegate("clear_user_data")
count_rows = _delegate("count_rows")
set_birthday = _delegate("set_birthday")
get_ranking = _delegate("get_ranking")
get_birthdays_today = _delegate("get_birthdays_today")
save_gift = _delegate("save_gift")
get_gifts = _delegate("get_gifts")
get_command_cooldown = _delegate("get_command_cooldown")
mark_command_used = _delegate("mark_command_used")
get_relationship = _delegate("get_relationship")
update_relationship = _delegate("update_relationship")
register_interaction = _delegate("register_interaction")
get_ping_candidates = _delegate("get_ping_candidates")
mark_ping_sent = _delegate("mark_ping_sent")
set_ping_opt_out = _delegate("set_ping_opt_out")
save_social_claim = _delegate("save_social_claim")
get_social_memory_about_user = _delegate("get_social_memory_about_user")
get_social_claims_made_by_user = _delegate("get_social_claims_made_by_user")
get_channel_history = _delegate("get_channel_history")
register_channel_member = _delegate("register_channel_member")
get_channel_members = _delegate("get_channel_members")
save_emotional_memory = _delegate("save_emotional_memory")
get_emotional_memories = _delegate("get_emotional_memories")
get_emotional_memories_layered = _delegate("get_emotional_memories_layered")
add_lasting_consequence = _delegate("add_lasting_consequence")
get_lasting_consequences = _delegate("get_lasting_consequences")
deactivate_lasting_consequence = _delegate("deactivate_lasting_consequence")
open_thread = _delegate("open_thread")
close_open_threads = _delegate("close_open_threads")
expire_old_threads = _delegate("expire_old_threads")
get_open_threads = _delegate("get_open_threads")
touch_open_thread = _delegate("touch_open_thread")
verify_social_claim = _delegate("verify_social_claim")
get_recent_social_claims = _delegate("get_recent_social_claims")


def _now_iso():
    return _store.now_iso()


# Memórias episódicas inseridas pelo administrador. Guardadas na tabela
# compartilhada, isoladas por personagem e usuário Discord.
ADMIN_MEMORY_PREFIX = "admin_memory"


def _admin_memory_scope(user_id):
    user_id = str(user_id or "").strip()
    if not user_id.isdigit() or not 15 <= len(user_id) <= 22:
        raise ValueError("Informe um ID Discord válido (15 a 22 dígitos).")
    return user_id, f"{ADMIN_MEMORY_PREFIX}:echidna:{user_id}:"


def get_admin_user_memories(user_id, limit=25):
    """Lista fatos canônicos da Echidna sobre um membro específico."""
    _, prefix = _admin_memory_scope(user_id)
    result = (
        supabase.table("sisters_shared_memory")
        .select("memory_key, memory_value, source_user_id, created_by, updated_at")
        .like("memory_key", prefix + "%")
        .eq("created_by", "admin_verified")
        .order("updated_at", desc=True)
        .limit(max(1, min(int(limit), 25)))
        .execute()
    )
    return [
        row for row in (result.data or [])
        if str(row.get("memory_key") or "").startswith(prefix)
        and str(row.get("memory_value") or "").strip()
    ]


def add_admin_user_memory(user_id, memory_text):
    """Cria uma lembrança confirmada, exclusiva da Echidna e do usuário."""
    import uuid

    user_id, prefix = _admin_memory_scope(user_id)
    value = str(memory_text or "").strip()
    if not value:
        raise ValueError("A lembrança não pode ficar vazia.")
    if len(value) > 700:
        raise ValueError("A lembrança deve ter no máximo 700 caracteres.")
    key = prefix + uuid.uuid4().hex[:16]
    now = _now_iso()
    supabase.table("sisters_shared_memory").upsert({
        "memory_key": key,
        "memory_value": value,
        "source_user_id": user_id,
        "created_by": "admin_verified",
        "updated_at": now,
    }, on_conflict="memory_key").execute()
    return {
        "memory_key": key,
        "memory_value": value,
        "source_user_id": user_id,
        "created_by": "admin_verified",
        "updated_at": now,
    }


def update_admin_user_memory(user_id, memory_key, memory_text):
    """Edita somente uma lembrança pertencente ao escopo da Echidna."""
    user_id, prefix = _admin_memory_scope(user_id)
    key = str(memory_key or "").strip()
    value = str(memory_text or "").strip()
    if not key.startswith(prefix):
        raise ValueError("A lembrança selecionada não pertence a este usuário/personagem.")
    if not value:
        raise ValueError("A lembrança não pode ficar vazia.")
    if len(value) > 700:
        raise ValueError("A lembrança deve ter no máximo 700 caracteres.")
    result = (
        supabase.table("sisters_shared_memory")
        .update({"memory_value": value, "updated_at": _now_iso()})
        .eq("memory_key", key)
        .eq("source_user_id", user_id)
        .eq("created_by", "admin_verified")
        .select("memory_key, memory_value, source_user_id, created_by, updated_at")
        .execute()
    )
    if not result.data:
        raise ValueError("A lembrança não foi encontrada ou não pertence a este usuário.")
    return result.data[0]


def delete_admin_user_memory(user_id, memory_key):
    """Apaga apenas uma lembrança administrativa do escopo selecionado."""
    user_id, prefix = _admin_memory_scope(user_id)
    key = str(memory_key or "").strip()
    if not key.startswith(prefix):
        raise ValueError("A lembrança selecionada não pertence a este usuário/personagem.")
    supabase.table("sisters_shared_memory").delete().eq(
        "memory_key", key
    ).eq("source_user_id", user_id).eq(
        "created_by", "admin_verified"
    ).execute()
    return True


# ---------------------------------------------------------------------------
# O que ela DESCOBRIU (não é memória afetiva: é conclusão)
# ---------------------------------------------------------------------------

def save_observation(user_id, observation, subject="", category="geral",
                     confidence=50, source="conversa"):
    """Guarda uma conclusão dela sobre alguém.

    Se já existe uma observação parecida, reforça em vez de duplicar: a
    Echidna não repete anotação, ela ajusta a confiança.
    """
    user_id = str(user_id or "").strip()
    text = str(observation or "").strip()
    if not user_id or not text:
        return None
    text = text[:600]
    existing = (
        supabase.table("echidna_observations")
        .select("id, times_seen, confidence")
        .eq("user_id", user_id)
        .eq("category", str(category or "geral")[:40])
        .ilike("observation", text[:60] + "%")
        .limit(1)
        .execute()
    )
    now = _now_iso()
    rows = existing.data or []
    if rows:
        row = rows[0]
        seen = int(row.get("times_seen") or 1) + 1
        confidence = min(95, int(row.get("confidence") or 50) + 5)
        supabase.table("echidna_observations").update({
            "times_seen": seen,
            "confidence": confidence,
            "updated_at": now,
        }).eq("id", row["id"]).execute()
        return {"id": row["id"], "times_seen": seen, "confidence": confidence}
    result = supabase.table("echidna_observations").insert({
        "user_id": user_id,
        "subject": str(subject or "")[:80],
        "observation": text,
        "category": str(category or "geral")[:40],
        "confidence": max(0, min(100, int(confidence))),
        "source": str(source or "conversa")[:40],
        "updated_at": now,
    }).execute()
    return (result.data or [None])[0]


def get_observations(user_id, limit=8):
    """As conclusões mais recentes sobre alguém."""
    result = (
        supabase.table("echidna_observations")
        .select("observation, category, confidence, times_seen, updated_at")
        .eq("user_id", str(user_id))
        .order("updated_at", desc=True)
        .limit(max(1, min(int(limit), 25)))
        .execute()
    )
    return result.data or []


def count_observations(user_id):
    result = (
        supabase.table("echidna_observations")
        .select("id", count="exact")
        .eq("user_id", str(user_id))
        .execute()
    )
    return int(getattr(result, "count", 0) or 0)


# ---------------------------------------------------------------------------
# Experimentos: as perguntas que ela faz para ver a reação
# ---------------------------------------------------------------------------

def create_experiment(user_id, question, theme="geral"):
    user_id = str(user_id or "").strip()
    text = str(question or "").strip()
    if not user_id or not text:
        return None
    result = supabase.table("echidna_experiments").insert({
        "user_id": user_id,
        "question": text[:400],
        "theme": str(theme or "geral")[:40],
    }).execute()
    return (result.data or [None])[0]


def experiment_created_today(user_id) -> bool:
    """Ela já fez uma pergunta hoje? Uma por dia é suficiente."""
    from datetime import datetime, timezone
    hoje = datetime.now(timezone.utc).date().isoformat()
    try:
        result = (
            supabase.table("echidna_experiments")
            .select("created_at")
            .eq("user_id", str(user_id))
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )
    except Exception:
        return False
    rows = result.data or []
    if not rows:
        return False
    return str(rows[0].get("created_at") or "")[:10] >= hoje


def get_open_experiment(user_id):
    """O experimento aguardando resposta, se houver."""
    result = (
        supabase.table("echidna_experiments")
        .select("id, question, theme, created_at")
        .eq("user_id", str(user_id))
        .is_("answered_at", "null")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = result.data or []
    return rows[0] if rows else None


def answer_experiment(experiment_id, answer):
    result = (
        supabase.table("echidna_experiments")
        .update({"answer": str(answer or "")[:900], "answered_at": _now_iso()})
        .eq("id", experiment_id)
        .execute()
    )
    return (result.data or [None])[0]


def get_answered_experiments(user_id, limit=8):
    result = (
        supabase.table("echidna_experiments")
        .select("question, answer, theme, answered_at")
        .eq("user_id", str(user_id))
        .not_.is_("answered_at", "null")
        .order("answered_at", desc=True)
        .limit(max(1, min(int(limit), 25)))
        .execute()
    )
    return result.data or []


def count_open_experiments(user_id):
    result = (
        supabase.table("echidna_experiments")
        .select("id", count="exact")
        .eq("user_id", str(user_id))
        .is_("answered_at", "null")
        .execute()
    )
    return int(getattr(result, "count", 0) or 0)


# ---------------------------------------------------------------------------
# O chá
# ---------------------------------------------------------------------------

def get_tea(user_id):
    result = (
        supabase.table("echidna_tea")
        .select("offered_count, accepted_count, refused_count, last_choice, preference")
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = result.data or []
    return rows[0] if rows else {
        "offered_count": 0, "accepted_count": 0, "refused_count": 0,
        "last_choice": "", "preference": "",
    }


def register_tea_offer(user_id):
    current = get_tea(user_id)
    supabase.table("echidna_tea").upsert({
        "user_id": str(user_id),
        "offered_count": int(current.get("offered_count") or 0) + 1,
        "accepted_count": int(current.get("accepted_count") or 0),
        "refused_count": int(current.get("refused_count") or 0),
        "last_choice": current.get("last_choice") or "",
        "preference": current.get("preference") or "",
        "last_offered_at": _now_iso(),
        "updated_at": _now_iso(),
    }, on_conflict="user_id").execute()


def register_tea_choice(user_id, accepted):
    current = get_tea(user_id)
    key = "accepted_count" if accepted else "refused_count"
    supabase.table("echidna_tea").upsert({
        "user_id": str(user_id),
        "offered_count": int(current.get("offered_count") or 0),
        "accepted_count": int(current.get("accepted_count") or 0) + (1 if accepted else 0),
        "refused_count": int(current.get("refused_count") or 0) + (0 if accepted else 1),
        "last_choice": "accepted" if accepted else "refused",
        "preference": current.get("preference") or "",
        "updated_at": _now_iso(),
    }, on_conflict="user_id").execute()


# ---------------------------------------------------------------------------
# Cartas
# ---------------------------------------------------------------------------

def save_letter(user_id, body):
    result = supabase.table("echidna_letters").insert({
        "user_id": str(user_id),
        "body": str(body or "")[:4000],
    }).execute()
    return (result.data or [None])[0]


def get_last_letter(user_id):
    result = (
        supabase.table("echidna_letters")
        .select("body, created_at")
        .eq("user_id", str(user_id))
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = result.data or []
    return rows[0] if rows else None


# ---------------------------------------------------------------------------
# Omissões: o que ela escondeu e pode admitir depois
# ---------------------------------------------------------------------------

def save_omission(user_id, topic, hidden_part):
    result = supabase.table("echidna_omissions").insert({
        "user_id": str(user_id),
        "topic": str(topic or "")[:60],
        "hidden_part": str(hidden_part or "")[:900],
    }).execute()
    return (result.data or [None])[0]


def get_pending_omission(user_id, topic=None):
    query = (
        supabase.table("echidna_omissions")
        .select("id, topic, hidden_part, created_at")
        .eq("user_id", str(user_id))
        .is_("revealed_at", "null")
        .order("created_at", desc=True)
        .limit(1)
    )
    if topic:
        query = query.eq("topic", str(topic)[:60])
    rows = (query.execute().data or [])
    return rows[0] if rows else None


def mark_omission_hinted(omission_id):
    supabase.table("echidna_omissions").update({
        "hinted_at": _now_iso()
    }).eq("id", omission_id).execute()


def mark_omission_revealed(omission_id):
    supabase.table("echidna_omissions").update({
        "revealed_at": _now_iso()
    }).eq("id", omission_id).execute()


# ---------------------------------------------------------------------------
# /questionar: o placar do quiz
# ---------------------------------------------------------------------------

def get_quiz(user_id):
    """Estado do quiz da pessoa. Cria a linha se não existir."""
    user_id = str(user_id or "").strip()
    result = (
        supabase.table("echidna_quiz")
        .select("difficulty, correct, wrong, streak, best_streak, "
                "asked_question, seen")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    rows = result.data or []
    if rows:
        return rows[0]
    return {
        "difficulty": "facil", "correct": 0, "wrong": 0, "streak": 0,
        "best_streak": 0, "asked_question": None, "seen": [],
    }


def save_quiz(user_id, **campos):
    """Grava o estado do quiz, sem apagar o que não foi passado."""
    user_id = str(user_id or "").strip()
    atual = get_quiz(user_id)
    dados = {
        "user_id": user_id,
        "difficulty": campos.get("difficulty", atual.get("difficulty") or "facil"),
        "correct": int(campos.get("correct", atual.get("correct") or 0)),
        "wrong": int(campos.get("wrong", atual.get("wrong") or 0)),
        "streak": int(campos.get("streak", atual.get("streak") or 0)),
        "best_streak": int(campos.get("best_streak", atual.get("best_streak") or 0)),
        "asked_question": campos.get("asked_question", atual.get("asked_question")),
        "seen": campos.get("seen", atual.get("seen") or []),
        "updated_at": _now_iso(),
    }
    supabase.table("echidna_quiz").upsert(
        dados, on_conflict="user_id"
    ).execute()
    return dados


def clear_quiz(user_id):
    """Zera o placar e volta ao fácil."""
    return save_quiz(
        user_id, difficulty="facil", correct=0, wrong=0, streak=0,
        best_streak=0, asked_question=None, seen=[],
    )


# ---------------------------------------------------------------------------
# A Provação: passado, presente e futuro
# ---------------------------------------------------------------------------

def get_provacao(user_id):
    """Em que provação a pessoa está, e o que já escolheu."""
    result = (
        supabase.table("echidna_provacao")
        .select("current_trial, choices, started_at, completed_at, "
                "final_question_used")
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = result.data or []
    return rows[0] if rows else {
        "current_trial": "", "choices": {}, "completed_at": None,
        "final_question_used": False,
    }


def save_provacao(user_id, **campos):
    """Grava o estado da provação. Campo não passado não é tocado."""
    current = get_provacao(user_id)
    valores = {
        "user_id": str(user_id),
        "current_trial": current.get("current_trial") or "",
        "choices": current.get("choices") or {},
        "completed_at": current.get("completed_at"),
        "final_question_used": bool(current.get("final_question_used")),
        "updated_at": _now_iso(),
    }
    valores.update({k: v for k, v in campos.items() if v is not None})
    supabase.table("echidna_provacao").upsert(
        valores, on_conflict="user_id"
    ).execute()
    return valores


def provacao_completed(user_id) -> bool:
    return bool(get_provacao(user_id).get("completed_at"))


def mark_final_question_used(user_id):
    return save_provacao(user_id, final_question_used=True)
