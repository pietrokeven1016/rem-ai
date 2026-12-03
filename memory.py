
import os
from datetime import datetime, timezone
from supabase import create_client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SECRET_KEY = os.environ["SUPABASE_SECRET_KEY"]
supabase = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)

MAX_HISTORY = 60


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


# =========================
# HISTÓRICO DE CONVERSAS
# =========================

def save_message(user_id, role, content):
    user_id = str(user_id)
    supabase.table("conversation_history").insert({
        "user_id": user_id,
        "role": role,
        "content": content,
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
        supabase.table("conversation_history").delete().eq(
            "user_id", user_id
        ).lt("id", oldest_id).execute()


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
    return [{"role": row["role"], "content": row["content"]} for row in rows]


def clear_conversation_history(user_id):
    """Apaga somente o histórico recente desta personagem para o usuário."""
    supabase.table("conversation_history").delete().eq(
        "user_id", str(user_id)
    ).execute()


# =========================
# MEMÓRIA INDIVIDUAL
# =========================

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
    return result.data[0].get("memory_text") or ""


def get_pending_user_messages(user_id, limit=60):
    """Retorna mensagens ainda não incluídas na última consolidação."""
    user_id = str(user_id)
    saved = (
        supabase.table("user_memory")
        .select("updated_at")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    query = (
        supabase.table("conversation_history")
        .select("id, content, created_at")
        .eq("user_id", user_id)
        .eq("role", "user")
        .order("id", desc=False)
        .limit(max(1, min(int(limit), MAX_HISTORY)))
    )
    if saved.data and saved.data[0].get("updated_at"):
        query = query.gt("created_at", saved.data[0]["updated_at"])
    result = query.execute()
    return result.data or []


def save_user_memory(user_id, memory_text, processed_through=None):
    """Salva a memória e, quando informado, o último evento efetivamente resumido."""
    supabase.table("user_memory").upsert({
        "user_id": str(user_id),
        "memory_text": str(memory_text)[:1500],
        "updated_at": processed_through or _now_iso(),
    }).execute()


def count_user_messages_since_memory_update(user_id):
    """Conta mensagens ainda não processadas pela memória de longo prazo."""
    return len(get_pending_user_messages(user_id, limit=MAX_HISTORY))


# =========================
# NOME DE EXIBIÇÃO DO DISCORD
# =========================

def update_user_display_name(user_id, display_name):
    """
    Atualiza o nome de exibição sem alterar o ID
    nem sobrescrever os dados do relacionamento.
    """
    user_id = str(user_id)
    display_name = str(display_name or "").strip()[:100]

    if not display_name:
        return

    # Garante que exista um relacionamento para atualizar.
    get_relationship(user_id)

    supabase.table("user_relationships").update({
        "display_name": display_name,
    }).eq("user_id", user_id).execute()


# =========================
# LIMPEZA DE DADOS INDIVIDUAIS
# =========================

def clear_user_data(user_id):
    user_id = str(user_id)
    for table in ("conversation_history", "user_memory", "user_relationships"):
        supabase.table(table).delete().eq("user_id", user_id).execute()

    # Remove relatos sociais em que esta pessoa era a fonte ou o alvo.
    supabase.table("social_memory").delete().eq(
        "source_user_id", user_id
    ).execute()
    supabase.table("social_memory").delete().eq(
        "subject_user_id", user_id
    ).execute()

    # Shared Rem records explicitly sourced from this user are also personal
    # contributions. Other members' and global canon records are preserved.
    supabase.table("rem_shared_memory").delete().eq(
        "source_user_id", user_id
    ).execute()


# =========================
# RELACIONAMENTOS
# =========================

def get_relationship(user_id):
    user_id = str(user_id)
    result = (
        supabase.table("user_relationships")
        .select(
            "trust_score, affinity_score, irritation_score, "
            "relationship_summary, updated_at, display_name, interaction_count"
        )
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )

    if result.data:
        row = result.data[0]
        # Compatibilidade com linhas antigas/incompletas: algumas colunas
        # relacionais podem vir vazias em registros legados.
        defaults = {
            "trust_score": 50,
            "affinity_score": 50,
            "irritation_score": 0,
            "relationship_summary": "",
            "interaction_count": 0,
        }
        for field, default in defaults.items():
            if row.get(field) is None:
                row[field] = default
        updated_at = row.get("updated_at")

        if updated_at:
            try:
                stamp = datetime.fromisoformat(
                    updated_at.replace("Z", "+00:00")
                )
                elapsed_hours = (
                    datetime.now(timezone.utc) - stamp
                ).total_seconds() / 3600

                decay = int(elapsed_hours // 24)

                if decay > 0:
                    row["irritation_score"] = max(
                        0,
                        int(row.get("irritation_score") or 0) - decay
                    )

                    supabase.table("user_relationships").update({
                        "irritation_score": row["irritation_score"],
                        "updated_at": _now_iso(),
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
        "updated_at": _now_iso(),
    }

    supabase.table("user_relationships").insert(neutral).execute()

    return {
        key: value
        for key, value in neutral.items()
        if key != "user_id"
    }


def update_relationship(
    user_id,
    trust_delta=0,
    affinity_delta=0,
    irritation_delta=0,
    summary=None
):
    current = get_relationship(user_id)

    def bounded(field, delta):
        return max(
            0,
            min(100, int(current.get(field) if current.get(field) is not None else {
                "trust_score": 50, "affinity_score": 50, "irritation_score": 0
            }[field]) + int(delta))
        )

    values = {
        "user_id": str(user_id),
        "trust_score": bounded("trust_score", trust_delta),
        "affinity_score": bounded("affinity_score", affinity_delta),
        "irritation_score": bounded("irritation_score", irritation_delta),
        "relationship_summary": (
            str(summary)[:700]
            if summary is not None
            else (current.get("relationship_summary") or "")
        ),
        "updated_at": _now_iso(),
    }

    # Preserva o nome já salvo durante atualizações emocionais.
    if current.get("display_name"):
        values["display_name"] = current["display_name"]

    supabase.table("user_relationships").upsert(values).execute()

    return {
        key: value
        for key, value in values.items()
        if key != "user_id"
    }


# =========================
# REGISTRO DE INTERAÇÕES
# =========================

def register_interaction(user_id, display_name=None):
    """Atualiza nome e última interação com o mínimo de consultas."""
    user_id = str(user_id)
    current = get_relationship(user_id)
    count = int(current.get("interaction_count") or 0)
    values = {
        "interaction_count": count + 1,
        "last_interaction_at": _now_iso(),
    }
    display_name = str(display_name or "").strip()[:100]
    if display_name:
        values["display_name"] = display_name
    supabase.table("user_relationships").update(values).eq("user_id", user_id).execute()


# =========================
# MENÇÕES ESPONTÂNEAS
# =========================

def get_ping_candidates():
    result = supabase.table("user_relationships").select(
        "user_id, display_name, trust_score, affinity_score, "
        "irritation_score, relationship_summary, interaction_count, "
        "last_interaction_at, last_rem_ping_at, rem_ping_opt_out"
    ).limit(300).execute()

    return result.data or []


def mark_rem_ping_sent(user_id):
    supabase.table("user_relationships").update({
        "last_rem_ping_at": _now_iso(),
    }).eq("user_id", str(user_id)).execute()


def set_rem_ping_opt_out(user_id, opted_out):
    user_id = str(user_id)
    get_relationship(user_id)

    supabase.table("user_relationships").update({
        "rem_ping_opt_out": bool(opted_out),
    }).eq("user_id", user_id).execute()


# =========================
# MEMÓRIA SOCIAL E MEMÓRIA COMPARTILHADA DA REM
# =========================

def get_shared_rem_memory(limit=80):
    """Fatos persistentes sobre Rem que devem ser consistentes entre usuários."""
    result = (
        supabase.table("rem_shared_memory")
        .select("memory_key, memory_value, source_user_id, updated_at")
        .order("updated_at", desc=True)
        .limit(limit)
        .execute()
    )
    return result.data or []


def save_shared_rem_memory(memory_key, memory_value, source_user_id=None):
    key = str(memory_key).strip()[:100]
    value = str(memory_value).strip()[:700]

    if not key or not value:
        return

    supabase.table("rem_shared_memory").upsert({
        "memory_key": key,
        "memory_value": value,
        "source_user_id": str(source_user_id) if source_user_id else None,
        "updated_at": _now_iso(),
    }, on_conflict="memory_key").execute()


def save_social_claim(
    subject_user_id,
    source_user_id,
    subject_name,
    source_name,
    claim_text,
    claim_type="relato"
):
    """Guarda uma afirmação sobre alguém como relato não verificado."""
    supabase.table("social_memory").insert({
        "subject_user_id": str(subject_user_id),
        "source_user_id": str(source_user_id),
        "subject_name": str(subject_name)[:100],
        "source_name": str(source_name)[:100],
        "claim_text": str(claim_text)[:1000],
        "claim_type": str(claim_type)[:40],
        "verification_status": "nao_verificado",
        "created_at": _now_iso(),
    }).execute()


def get_social_memory_about_user(user_id, limit=12):
    result = (
        supabase.table("social_memory")
        .select(
            "source_user_id, source_name, subject_name, claim_text, "
            "claim_type, verification_status, created_at"
        )
        .eq("subject_user_id", str(user_id))
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return result.data or []


def get_social_claims_made_by_user(user_id, limit=12):
    result = (
        supabase.table("social_memory")
        .select(
            "subject_user_id, subject_name, claim_text, "
            "claim_type, verification_status, created_at"
        )
        .eq("source_user_id", str(user_id))
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return result.data or []
