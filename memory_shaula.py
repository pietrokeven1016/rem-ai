"""Fachada da memória da Shaula. A lógica compartilhada vive em memory_store.py.

Histórico, memória, relações e relatos sociais são só dela.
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
    history_table="shaula_conversation_history",
    user_memory_table="shaula_user_memory",
    relationships_table="shaula_user_relationships",
    # Caderno de relatos só dela: não lê nem apaga o das outras.
    social_memory_table="shaula_social_memory",
    ping_timestamp_column="last_shaula_ping_at",
    ping_opt_out_column="shaula_ping_opt_out",
    max_history=MAX_HISTORY,
    character="shaula",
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
get_affinity_ranking = _delegate("get_affinity_ranking")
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
    return user_id, f"{ADMIN_MEMORY_PREFIX}:shaula:{user_id}:"


def get_admin_user_memories(user_id, limit=25):
    """Lista fatos canônicos da Shaula sobre um membro específico."""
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
    """Cria uma lembrança confirmada, exclusiva da Shaula e do usuário."""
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
    """Edita somente uma lembrança pertencente ao escopo da Shaula."""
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
