"""Fachada da memória da Rem. A lógica compartilhada vive em memory_store.py."""
import os
from supabase import create_client
from memory_store import CharacterMemory

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SECRET_KEY = os.environ["SUPABASE_SECRET_KEY"]
supabase = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)
MAX_HISTORY = 60
_store = CharacterMemory(
    supabase,
    history_table="conversation_history",
    user_memory_table="user_memory",
    relationships_table="user_relationships",
    social_memory_table="social_memory",
    ping_timestamp_column="last_rem_ping_at",
    ping_opt_out_column="rem_ping_opt_out",
    max_history=MAX_HISTORY,
    extra_clear_tables=("rem_shared_memory",),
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
get_relationship = _delegate("get_relationship")
update_relationship = _delegate("update_relationship")
register_interaction = _delegate("register_interaction")
get_ping_candidates = _delegate("get_ping_candidates")
mark_rem_ping_sent = _delegate("mark_ping_sent")
set_rem_ping_opt_out = _delegate("set_ping_opt_out")
save_social_claim = _delegate("save_social_claim")
get_social_memory_about_user = _delegate("get_social_memory_about_user")
get_social_claims_made_by_user = _delegate("get_social_claims_made_by_user")


def _now_iso():
    return _store.now_iso()


def get_shared_rem_memory(limit=80):
    result = (
        supabase.table("rem_shared_memory")
        .select("memory_key, memory_value, source_user_id, updated_at")
        .order("updated_at", desc=True).limit(limit).execute()
    )
    return result.data or []


def save_shared_rem_memory(memory_key, memory_value, source_user_id=None):
    key = str(memory_key or "").strip()[:100]
    value = str(memory_value or "").strip()[:700]
    if not key or not value:
        return
    supabase.table("rem_shared_memory").upsert({
        "memory_key": key,
        "memory_value": value,
        "source_user_id": str(source_user_id) if source_user_id else None,
        "updated_at": _now_iso(),
    }, on_conflict="memory_key").execute()
