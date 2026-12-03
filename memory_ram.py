"""Fachada da memória da Ram. A lógica compartilhada vive em memory_store.py."""
import os
from supabase import create_client
from memory_store import CharacterMemory

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SECRET_KEY = os.environ["SUPABASE_SECRET_KEY"]
supabase = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)
MAX_HISTORY = 60
_store = CharacterMemory(
    supabase,
    history_table="ram_conversation_history",
    user_memory_table="ram_user_memory",
    relationships_table="ram_user_relationships",
    social_memory_table="ram_social_memory",
    ping_timestamp_column="last_ram_ping_at",
    ping_opt_out_column="ram_ping_opt_out",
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
get_relationship = _delegate("get_relationship")
update_relationship = _delegate("update_relationship")
register_interaction = _delegate("register_interaction")
get_ping_candidates = _delegate("get_ping_candidates")
mark_ram_ping_sent = _delegate("mark_ping_sent")
set_ram_ping_opt_out = _delegate("set_ping_opt_out")
save_social_claim = _delegate("save_social_claim")
get_social_memory_about_user = _delegate("get_social_memory_about_user")
get_social_claims_made_by_user = _delegate("get_social_claims_made_by_user")


def _now_iso():
    return _store.now_iso()


def get_shared_sisters_memory(limit=80):
    result = (
        supabase.table("sisters_shared_memory")
        .select("memory_key, memory_value, source_user_id, created_by, created_at, updated_at")
        .order("updated_at", desc=True).limit(limit).execute()
    )
    return result.data or []


def save_shared_sisters_memory(memory_key, memory_value, source_user_id=None, created_by="ram"):
    key = str(memory_key or "").strip()[:100]
    value = str(memory_value or "").strip()[:700]
    if not key or not value:
        return
    supabase.table("sisters_shared_memory").upsert({
        "memory_key": key,
        "memory_value": value,
        "source_user_id": str(source_user_id) if source_user_id else None,
        "created_by": str(created_by)[:20],
        "updated_at": _now_iso(),
    }, on_conflict="memory_key").execute()


def get_shared_sisters_memory_item(memory_key):
    result = (
        supabase.table("sisters_shared_memory")
        .select("memory_key, memory_value, source_user_id, created_by, created_at, updated_at")
        .eq("memory_key", str(memory_key)).limit(1).execute()
    )
    return result.data[0] if result.data else None


def remove_shared_user_contributions(user_id):
    """Remove somente entradas identificadas por [user:<id>]; preserva legado anônimo."""
    user_id = str(user_id)
    marker = f"[user:{user_id[:32]}]"
    try:
        supabase.table("sisters_shared_memory").delete().eq("source_user_id", user_id).execute()
    except Exception as error:
        print("Falha ao remover contribuições atribuídas:", type(error).__name__, str(error)[:200])
    changed = []
    keys = (
        "server_recent_events", "sisters_message_to_ram", "sisters_message_to_rem"
    )
    for key in keys:
        row = get_shared_sisters_memory_item(key)
        if not row:
            continue
        original = str(row.get("memory_value") or "")
        kept = [line for line in original.splitlines() if marker not in line]
        if "\n".join(kept).strip() == original.strip():
            continue
        remaining = [line for line in kept if line.strip().startswith("- ")]
        if key == "server_recent_events":
            updated = "\n".join(kept).strip()
        elif remaining:
            target = "RAM" if key.endswith("to_ram") else "REM"
            updated = f"RECADO PENDENTE PARA {target}\n" + "\n".join(remaining[-3:])
            updated += "\nStatus: há recados novos aguardando leitura."
        else:
            target = "Ram" if key.endswith("to_ram") else "Rem"
            updated = f"Status: não há recados pendentes para {target}."
        if updated:
            save_shared_sisters_memory(key, updated, None, "shared")
        else:
            supabase.table("sisters_shared_memory").delete().eq("memory_key", key).execute()
        changed.append(key)
    return changed


def get_verified_sister_episodes(limit=6):
    rows = get_shared_sisters_memory(limit=80)
    verified = [
        row for row in rows
        if str(row.get("memory_key") or "").startswith("verified_episode:")
        and row.get("created_by") == "admin_verified"
        and str(row.get("memory_value") or "").strip()
    ]
    return verified[:max(1, min(int(limit), 12))]
