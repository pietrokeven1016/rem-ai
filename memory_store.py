"""Implementação compartilhada dos repositórios de memória Rem/Ram.

As fachadas memory.py e memory_ram.py definem somente os nomes das tabelas e
peculiaridades de cada personagem. Isso mantém regras idênticas sem misturar dados.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class CharacterMemory:
    def __init__(
        self,
        client,
        *,
        history_table: str,
        user_memory_table: str,
        relationships_table: str,
        social_memory_table: str,
        ping_timestamp_column: str,
        ping_opt_out_column: str,
        max_history: int = 60,
        extra_clear_tables: tuple[str, ...] = (),
    ):
        self.client = client
        self.history_table = history_table
        self.user_memory_table = user_memory_table
        self.relationships_table = relationships_table
        self.social_memory_table = social_memory_table
        self.ping_timestamp_column = ping_timestamp_column
        self.ping_opt_out_column = ping_opt_out_column
        self.max_history = max(12, int(max_history))
        self.extra_clear_tables = tuple(extra_clear_tables)

    @staticmethod
    def now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def save_message(self, user_id, role, content):
        user_id = str(user_id)
        if role not in {"user", "assistant"}:
            raise ValueError("role precisa ser 'user' ou 'assistant'.")
        self.client.table(self.history_table).insert({
            "user_id": user_id, "role": role, "content": str(content),
        }).execute()

        result = (
            self.client.table(self.history_table).select("id")
            .eq("user_id", user_id).order("id", desc=True)
            .limit(self.max_history).execute()
        )
        rows = result.data or []
        if len(rows) == self.max_history:
            oldest_id = min(row["id"] for row in rows)
            self.client.table(self.history_table).delete().eq(
                "user_id", user_id
            ).lt("id", oldest_id).execute()

    def get_history(self, user_id):
        result = (
            self.client.table(self.history_table).select("role, content")
            .eq("user_id", str(user_id)).order("id", desc=True)
            .limit(self.max_history).execute()
        )
        return [
            {"role": row["role"], "content": row["content"]}
            for row in reversed(result.data or [])
        ]

    def clear_conversation_history(self, user_id):
        self.client.table(self.history_table).delete().eq(
            "user_id", str(user_id)
        ).execute()

    def get_user_memory(self, user_id):
        result = (
            self.client.table(self.user_memory_table).select("memory_text")
            .eq("user_id", str(user_id)).limit(1).execute()
        )
        return (result.data[0].get("memory_text") or "") if result.data else ""

    def get_pending_user_messages(self, user_id, limit=60):
        user_id = str(user_id)
        saved = (
            self.client.table(self.user_memory_table).select("updated_at")
            .eq("user_id", user_id).limit(1).execute()
        )
        query = (
            self.client.table(self.history_table)
            .select("id, content, created_at")
            .eq("user_id", user_id).eq("role", "user")
            .order("id", desc=False)
            .limit(max(1, min(int(limit), self.max_history)))
        )
        if saved.data and saved.data[0].get("updated_at"):
            query = query.gt("created_at", saved.data[0]["updated_at"])
        result = query.execute()
        return result.data or []

    def save_user_memory(self, user_id, memory_text, processed_through=None):
        self.client.table(self.user_memory_table).upsert({
            "user_id": str(user_id),
            "memory_text": str(memory_text)[:1500],
            "updated_at": processed_through or self.now_iso(),
        }).execute()

    def count_user_messages_since_memory_update(self, user_id):
        return len(self.get_pending_user_messages(user_id, self.max_history))

    def update_user_display_name(self, user_id, display_name):
        user_id = str(user_id)
        display_name = str(display_name or "").strip()[:100]
        if not display_name:
            return
        self.get_relationship(user_id)
        self.client.table(self.relationships_table).update({
            "display_name": display_name,
        }).eq("user_id", user_id).execute()

    def clear_user_data(self, user_id):
        user_id = str(user_id)
        for table in (self.history_table, self.user_memory_table, self.relationships_table):
            self.client.table(table).delete().eq("user_id", user_id).execute()
        self.client.table(self.social_memory_table).delete().eq(
            "source_user_id", user_id
        ).execute()
        self.client.table(self.social_memory_table).delete().eq(
            "subject_user_id", user_id
        ).execute()
        for table in self.extra_clear_tables:
            self.client.table(table).delete().eq("source_user_id", user_id).execute()

    def get_relationship(self, user_id):
        user_id = str(user_id)
        result = (
            self.client.table(self.relationships_table)
            .select(
                "trust_score, affinity_score, irritation_score, relationship_summary, "
                "updated_at, display_name, interaction_count"
            ).eq("user_id", user_id).limit(1).execute()
        )
        if result.data:
            row = result.data[0]
            defaults = {
                "trust_score": 50, "affinity_score": 50,
                "irritation_score": 0, "relationship_summary": "",
                "interaction_count": 0,
            }
            for field, default in defaults.items():
                if row.get(field) is None:
                    row[field] = default
            updated_at = row.get("updated_at")
            if updated_at:
                try:
                    stamp = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
                    elapsed_hours = (datetime.now(timezone.utc) - stamp).total_seconds() / 3600
                    decay = int(elapsed_hours // 24)
                    if decay > 0:
                        row["irritation_score"] = max(0, int(row["irritation_score"]) - decay)
                        self.client.table(self.relationships_table).update({
                            "irritation_score": row["irritation_score"],
                            "updated_at": self.now_iso(),
                        }).eq("user_id", user_id).execute()
                except (ValueError, TypeError):
                    pass
            return row

        neutral = {
            "user_id": user_id, "trust_score": 50, "affinity_score": 50,
            "irritation_score": 0, "relationship_summary": "",
            "updated_at": self.now_iso(),
        }
        self.client.table(self.relationships_table).insert(neutral).execute()
        return {key: value for key, value in neutral.items() if key != "user_id"}

    def update_relationship(
        self, user_id, trust_delta=0, affinity_delta=0,
        irritation_delta=0, summary=None,
    ):
        current = self.get_relationship(user_id)
        defaults = {"trust_score": 50, "affinity_score": 50, "irritation_score": 0}

        def bounded(field, delta):
            return max(0, min(100, int(current.get(field) if current.get(field) is not None else defaults[field]) + int(delta)))

        values = {
            "user_id": str(user_id),
            "trust_score": bounded("trust_score", trust_delta),
            "affinity_score": bounded("affinity_score", affinity_delta),
            "irritation_score": bounded("irritation_score", irritation_delta),
            "relationship_summary": str(summary)[:700] if summary is not None else (current.get("relationship_summary") or ""),
            "updated_at": self.now_iso(),
        }
        if current.get("display_name"):
            values["display_name"] = current["display_name"]
        self.client.table(self.relationships_table).upsert(values).execute()
        return {key: value for key, value in values.items() if key != "user_id"}

    def register_interaction(self, user_id, display_name=None):
        user_id = str(user_id)
        current = self.get_relationship(user_id)
        count = int(current.get("interaction_count") or 0)
        values = {"interaction_count": count + 1, "last_interaction_at": self.now_iso()}
        display_name = str(display_name or "").strip()[:100]
        if display_name:
            values["display_name"] = display_name
        self.client.table(self.relationships_table).update(values).eq(
            "user_id", user_id
        ).execute()

    def get_ping_candidates(self):
        columns = (
            "user_id, display_name, trust_score, affinity_score, irritation_score, "
            f"relationship_summary, interaction_count, last_interaction_at, {self.ping_timestamp_column}, {self.ping_opt_out_column}"
        )
        result = self.client.table(self.relationships_table).select(columns).limit(300).execute()
        return result.data or []

    def mark_ping_sent(self, user_id):
        self.client.table(self.relationships_table).update({
            self.ping_timestamp_column: self.now_iso(),
        }).eq("user_id", str(user_id)).execute()

    def set_ping_opt_out(self, user_id, opted_out):
        user_id = str(user_id)
        self.get_relationship(user_id)
        self.client.table(self.relationships_table).update({
            self.ping_opt_out_column: bool(opted_out),
        }).eq("user_id", user_id).execute()

    def save_social_claim(self, subject_user_id, source_user_id, subject_name,
                          source_name, claim_text, claim_type="relato"):
        subject_user_id, source_user_id = str(subject_user_id), str(source_user_id)
        clean_text = str(claim_text or "").strip()[:1000]
        if not clean_text:
            return False
        recent = (
            self.client.table(self.social_memory_table).select("claim_text")
            .eq("subject_user_id", subject_user_id)
            .eq("source_user_id", source_user_id)
            .order("created_at", desc=True).limit(5).execute()
        )
        if any(str(row.get("claim_text") or "").casefold() == clean_text.casefold() for row in (recent.data or [])):
            return False
        self.client.table(self.social_memory_table).insert({
            "subject_user_id": subject_user_id,
            "source_user_id": source_user_id,
            "subject_name": str(subject_name or "")[:100],
            "source_name": str(source_name or "")[:100],
            "claim_text": clean_text,
            "claim_type": str(claim_type or "relato")[:40],
            "verification_status": "nao_verificado",
            "created_at": self.now_iso(),
        }).execute()
        return True

    def get_social_memory_about_user(self, user_id, limit=12):
        result = (
            self.client.table(self.social_memory_table)
            .select("source_user_id, source_name, subject_name, claim_text, claim_type, verification_status, created_at")
            .eq("subject_user_id", str(user_id))
            .order("created_at", desc=True).limit(max(1, min(int(limit), 20))).execute()
        )
        return result.data or []

    def get_social_claims_made_by_user(self, user_id, limit=12):
        result = (
            self.client.table(self.social_memory_table)
            .select("subject_user_id, subject_name, claim_text, claim_type, verification_status, created_at")
            .eq("source_user_id", str(user_id))
            .order("created_at", desc=True).limit(max(1, min(int(limit), 20))).execute()
        )
        return result.data or []
