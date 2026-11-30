
import os
from supabase import create_client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SECRET_KEY = os.environ["SUPABASE_SECRET_KEY"]

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_SECRET_KEY
)

MAX_HISTORY = 12


def save_message(user_id, role, content):
    """Salva uma mensagem no histórico."""

    user_id = str(user_id)

    supabase.table("conversation_history").insert({
        "user_id": user_id,
        "role": role,
        "content": content
    }).execute()

    # Mantém somente as 12 mensagens mais recentes.
    result = (
        supabase.table("conversation_history")
        .select("id")
        .eq("user_id", user_id)
        .order("id", desc=True)
        .limit(MAX_HISTORY)
        .execute()
    )

    rows = result.data or []

    if len(rows) == MAX_HISTORY:
        oldest_id = min(row["id"] for row in rows)

        (
            supabase.table("conversation_history")
            .delete()
            .eq("user_id", user_id)
            .lt("id", oldest_id)
            .execute()
        )


def get_history(user_id):
    """Recupera o histórico individual."""

    result = (
        supabase.table("conversation_history")
        .select("role, content")
        .eq("user_id", str(user_id))
        .order("id", desc=True)
        .limit(MAX_HISTORY)
        .execute()
    )

    rows = list(reversed(result.data or []))

    return [
        {
            "role": row["role"],
            "content": row["content"]
        }
        for row in rows
    ]


def get_user_memory(user_id):
    """Recupera as lembranças permanentes."""

    result = (
        supabase.table("user_memory")
        .select("memory_text")
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )

    if not result.data:
        return ""

    return result.data[0]["memory_text"]


def save_user_memory(user_id, memory_text):
    """Salva ou atualiza as lembranças permanentes."""

    (
        supabase.table("user_memory")
        .upsert({
            "user_id": str(user_id),
            "memory_text": memory_text
        })
        .execute()
    )
