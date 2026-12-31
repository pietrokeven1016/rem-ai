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
    character="rem",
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
mark_rem_ping_sent = _delegate("mark_ping_sent")
set_rem_ping_opt_out = _delegate("set_ping_opt_out")
save_social_claim = _delegate("save_social_claim")
get_social_memory_about_user = _delegate("get_social_memory_about_user")
get_social_claims_made_by_user = _delegate("get_social_claims_made_by_user")
get_channel_history = _delegate("get_channel_history")
save_observed_conversation = _delegate("save_observed_conversation")
get_observed_conversations = _delegate("get_observed_conversations")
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
