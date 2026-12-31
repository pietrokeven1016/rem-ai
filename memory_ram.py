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
    character="ram",
)

def _delegate(method_name):
    def call(*args, **kwargs):
        # Mantém o cliente sincronizado se testes ou inicialização substituírem supabase.
        _store.client = supabase
        return getattr(_store, method_name)(*args, **kwargs)
    return call


save_message = _delegate("save_message")
get_history = _delegate("get_history")
last_user_message_at = _delegate("last_user_message_at")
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
mark_ram_ping_sent = _delegate("mark_ping_sent")
set_ram_ping_opt_out = _delegate("set_ping_opt_out")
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
get_open_threads = _delegate("get_open_threads")
close_open_threads = _delegate("close_open_threads")
expire_old_threads = _delegate("expire_old_threads")
touch_open_thread = _delegate("touch_open_thread")
verify_social_claim = _delegate("verify_social_claim")
get_recent_social_claims = _delegate("get_recent_social_claims")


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
    result = (
        supabase.table("sisters_shared_memory")
        .select("memory_key, memory_value, source_user_id, created_by, created_at, updated_at")
        .like("memory_key", "verified_episode:%")
        .eq("created_by", "admin_verified")
        .order("updated_at", desc=True)
        .limit(max(1, min(int(limit), 12)))
        .execute()
    )
    return [
        row for row in (result.data or [])
        if str(row.get("memory_value") or "").strip()
    ]


# Memórias episódicas inseridas pelo administrador. São armazenadas na tabela
# compartilhada já existente, mas isoladas por personagem e usuário Discord.
ADMIN_MEMORY_PREFIX = "admin_memory"


def _admin_memory_scope(character, user_id):
    character = str(character or "").strip().casefold()
    user_id = str(user_id or "").strip()
    if character not in {"rem", "ram", "shaula"}:
        raise ValueError("Personagem precisa ser 'rem', 'ram' ou 'shaula'.")
    if not user_id.isdigit() or not 15 <= len(user_id) <= 22:
        raise ValueError("Informe um ID Discord válido (15 a 22 dígitos).")
    return character, user_id, f"{ADMIN_MEMORY_PREFIX}:{character}:{user_id}:"


def get_admin_user_memories(character, user_id, limit=25):
    """Lista fatos canônicos da personagem sobre um membro específico."""
    _, _, prefix = _admin_memory_scope(character, user_id)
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


def add_admin_user_memory(character, user_id, memory_text):
    """Cria uma lembrança confirmada, exclusiva da personagem e do usuário."""
    import uuid

    character, user_id, prefix = _admin_memory_scope(character, user_id)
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


def update_admin_user_memory(character, user_id, memory_key, memory_text):
    """Edita somente uma lembrança pertencente ao escopo informado."""
    _, user_id, prefix = _admin_memory_scope(character, user_id)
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


def delete_admin_user_memory(character, user_id, memory_key):
    """Apaga apenas uma lembrança administrativa do escopo selecionado."""
    _, user_id, prefix = _admin_memory_scope(character, user_id)
    key = str(memory_key or "").strip()
    if not key.startswith(prefix):
        raise ValueError("A lembrança selecionada não pertence a este usuário/personagem.")
    supabase.table("sisters_shared_memory").delete().eq(
        "memory_key", key
    ).eq("source_user_id", user_id).eq(
        "created_by", "admin_verified"
    ).execute()
    return True
