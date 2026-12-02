import os
from datetime import datetime, timezone
from supabase import create_client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SECRET_KEY = os.environ["SUPABASE_SECRET_KEY"]

supabase = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)

MAX_HISTORY = 12


def save_message(user_id, role, content):
    user_id = str(user_id)

    supabase.table("conversation_history").insert({
        "user_id": user_id,
        "role": role,
        "content": content
    }).execute()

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
        {"role": row["role"], "content": row["content"]}
        for row in rows
    ]


def get_user_memory(user_id):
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
    (
        supabase.table("user_memory")
        .upsert({
            "user_id": str(user_id),
            "memory_text": memory_text
        })
        .execute()
    )


def clear_user_data(user_id):
    user_id = str(user_id)

    # Apaga somente o histórico desse usuário.
    (
        supabase.table("conversation_history")
        .delete()
        .eq("user_id", user_id)
        .execute()
    )

    # Apaga somente a memória de longo prazo desse usuário.
    (
        supabase.table("user_memory")
        .delete()
        .eq("user_id", user_id)
        .execute()
    )

    # Apaga também a relação emocional e os indicadores associados.
    (
        supabase.table("user_relationships")
        .delete()
        .eq("user_id", user_id)
        .execute()
    )


def get_relationship(user_id):
    """Retorna o estado do relacionamento ou cria valores neutros."""
    user_id = str(user_id)
    result = (
        supabase.table("user_relationships")
        .select("trust_score, affinity_score, irritation_score, relationship_summary, updated_at")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )

    if result.data:
        row = result.data[0]
        # A irritação diminui lentamente com o tempo, sem apagar
        # automaticamente a história do relacionamento.
        updated_at = row.get("updated_at")
        if updated_at:
            try:
                stamp = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
                elapsed_hours = (datetime.now(timezone.utc) - stamp).total_seconds() / 3600
                decay = int(elapsed_hours // 24)
                if decay > 0:
                    row["irritation_score"] = max(0, int(row.get("irritation_score", 0)) - decay)
                    supabase.table("user_relationships").update({
                        "irritation_score": row["irritation_score"],
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    }).eq("user_id", user_id).execute()
            except (ValueError, TypeError):
                pass
        return row

    neutral = {
        "user_id": user_id,
        "trust_score": 50,
        "affinity_score": 50,
        "irritation_score": 0,
        "relationship_summary": "",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    supabase.table("user_relationships").insert(neutral).execute()
    return {key: value for key, value in neutral.items() if key != "user_id"}


def update_relationship(user_id, trust_delta=0, affinity_delta=0,
                        irritation_delta=0, summary=None):
    """Atualiza os indicadores dentro dos limites permitidos."""
    current = get_relationship(user_id)

    def bounded(field, delta):
        return max(0, min(100, int(current.get(field, 0)) + int(delta)))

    values = {
        "user_id": str(user_id),
        "trust_score": bounded("trust_score", trust_delta),
        "affinity_score": bounded("affinity_score", affinity_delta),
        "irritation_score": bounded("irritation_score", irritation_delta),
    }
    if summary is not None:
        values["relationship_summary"] = str(summary)[:700]
    else:
        values["relationship_summary"] = current.get("relationship_summary", "")

    supabase.table("user_relationships").upsert(values).execute()
    return {key: value for key, value in values.items() if key != "user_id"}



def register_interaction(user_id):
    """Registra uma mensagem recebida para medir a familiaridade com a pessoa."""
    user_id = str(user_id)
    get_relationship(user_id)
    result = (
        supabase.table("user_relationships")
        .select("interaction_count")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    count = 0
    if result.data:
        count = int(result.data[0].get("interaction_count") or 0)

    now = datetime.now(timezone.utc).isoformat()
    supabase.table("user_relationships").update({
        "interaction_count": count + 1,
        "last_interaction_at": now,
    }).eq("user_id", user_id).execute()


def get_ping_candidates():
    """Lista relações que podem ser consideradas para uma menção espontânea."""
    result = (
        supabase.table("user_relationships")
        .select(
            "user_id, trust_score, affinity_score, irritation_score, "
            "relationship_summary, interaction_count, last_interaction_at, "
            "last_rem_ping_at, rem_ping_opt_out"
        )
        .execute()
    )
    return result.data or []


def mark_rem_ping_sent(user_id):
    now = datetime.now(timezone.utc).isoformat()
    supabase.table("user_relationships").update({
        "last_rem_ping_at": now,
    }).eq("user_id", str(user_id)).execute()


def set_rem_ping_opt_out(user_id, opted_out):
    user_id = str(user_id)
    get_relationship(user_id)
    supabase.table("user_relationships").update({
        "rem_ping_opt_out": bool(opted_out),
    }).eq("user_id", user_id).execute()
