"""Implementação compartilhada dos repositórios de memória Rem/Ram.

As fachadas memory.py e memory_ram.py definem somente os nomes das tabelas e
peculiaridades de cada personagem. Isso mantém regras idênticas sem misturar dados.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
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
        character: str = "",
        extra_user_tables: tuple = (),
    ):
        self.client = client
        self.history_table = history_table
        self.user_memory_table = user_memory_table
        self.relationships_table = relationships_table
        self.social_memory_table = social_memory_table
        self.ping_timestamp_column = ping_timestamp_column
        self.ping_opt_out_column = ping_opt_out_column
        self.max_history = max(12, int(max_history))
        self.character = str(character).casefold()
        self.extra_user_tables = tuple(extra_user_tables)

    @staticmethod
    def now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def save_message(self, user_id, role, content, channel_id=None, author_name=None):
        user_id = str(user_id)
        if role not in {"user", "assistant"}:
            raise ValueError("role precisa ser 'user' ou 'assistant'.")
        row = {"user_id": user_id, "role": role, "content": str(content)}
        if channel_id:
            row["channel_id"] = str(channel_id)
        if author_name:
            row["author_name"] = str(author_name)[:100]
        self.client.table(self.history_table).insert(row).execute()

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

    def get_channel_history(self, channel_id, limit=20):
        """Mensagens recentes do canal, de todas as pessoas.

        Usado para a personagem saber quem está na conversa: quem falou,
        quem acabou de chegar e quem estava no assunto anterior.
        """
        if not channel_id:
            return []
        result = (
            self.client.table(self.history_table)
            .select("user_id, role, content, author_name, created_at")
            .eq("channel_id", str(channel_id)).order("id", desc=True)
            .limit(max(1, min(int(limit), 40))).execute()
        )
        return list(reversed(result.data or []))

    def save_observed_conversation(
        self, *, message_id, guild_id=None, channel_id, occurred_at,
        participants, author_user_id, author_name, content,
        interaction_kind="reply", reply_to_message_id=None,
        reply_to_user_id=None, reply_to_name=None, reply_to_content=None,
    ):
        """Registra conversa pública em tabela nova, sem alterar memórias antigas.

        Cada participante recebe uma linha identificada pela mensagem Discord.
        O upsert serve apenas para evitar duplicação do mesmo evento; nenhum
        registro anterior é apagado ou substituído por outro evento.
        """
        if self.character != "rem":
            return 0
        message_id = str(message_id or "").strip()
        channel_id = str(channel_id or "").strip()
        author_user_id = str(author_user_id or "").strip()
        clean_content = str(content or "").strip()[:1200]
        if not message_id or not channel_id or not author_user_id or not clean_content:
            return 0
        if interaction_kind not in {"reply", "mention"}:
            raise ValueError("interaction_kind precisa ser 'reply' ou 'mention'.")

        normalized = []
        seen = set()
        for item in participants or []:
            if not isinstance(item, dict):
                continue
            uid = str(item.get("id") or "").strip()
            if not uid or uid in seen:
                continue
            seen.add(uid)
            normalized.append({
                "id": uid,
                "name": str(item.get("name") or "membro").strip()[:100] or "membro",
            })
        if author_user_id not in seen or len(normalized) < 2:
            return 0

        base = {
            "character": "rem",
            "guild_id": str(guild_id) if guild_id else None,
            "channel_id": channel_id,
            "message_id": message_id,
            "interaction_kind": interaction_kind,
            "occurred_at": str(occurred_at or self.now_iso()),
            "participants": normalized,
            "author_user_id": author_user_id,
            "author_name": str(author_name or "membro")[:100],
            "content": clean_content,
            "reply_to_message_id": str(reply_to_message_id) if reply_to_message_id else None,
            "reply_to_user_id": str(reply_to_user_id) if reply_to_user_id else None,
            "reply_to_name": str(reply_to_name or "")[:100] or None,
            "reply_to_content": str(reply_to_content or "")[:1200] or None,
        }
        rows = [{**base, "observed_user_id": item["id"]} for item in normalized]
        self.client.table("observed_conversations").upsert(
            rows,
            on_conflict="character,observed_user_id,message_id",
            ignore_duplicates=True,
        ).execute()
        return len(rows)

    def get_observed_conversations(self, user_id, limit=8, days=180):
        """Recupera observações públicas recentes apenas do membro solicitado."""
        user_id = str(user_id or "").strip()
        if self.character != "rem" or not user_id:
            return []
        cutoff = (datetime.now(timezone.utc) - timedelta(days=max(1, min(int(days), 365)))).isoformat()
        result = (
            self.client.table("observed_conversations")
            .select(
                "observed_user_id, guild_id, channel_id, message_id, interaction_kind, "
                "occurred_at, participants, author_user_id, author_name, content, "
                "reply_to_message_id, reply_to_user_id, reply_to_name, reply_to_content"
            )
            .eq("character", "rem")
            .eq("observed_user_id", user_id)
            .gte("occurred_at", cutoff)
            .order("occurred_at", desc=True)
            .limit(max(1, min(int(limit), 12)))
            .execute()
        )
        return result.data or []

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

    def set_birthday(self, user_id, month, day):
        """Guarda o aniversário do membro (mês e dia, sem ano)."""
        user_id = str(user_id)
        self.get_relationship(user_id)
        self.client.table(self.relationships_table).update({
            "birthday_month": int(month) if month else None,
            "birthday_day": int(day) if day else None,
        }).eq("user_id", user_id).execute()

    def get_ranking(self, limit=10):
        """Quem mais conversou com esta personagem."""
        result = (
            self.client.table(self.relationships_table)
            .select("user_id, display_name, interaction_count, trust_score, affinity_score, "
                    "respect_score, intimacy_score, irritation_score, admiration_score")
            .order("interaction_count", desc=True)
            .limit(int(limit))
            .execute()
        )
        return result.data or []

    def get_affinity_ranking(self, limit=10):
        """Quem tem maior afinidade com esta personagem."""
        result = (
            self.client.table(self.relationships_table)
            .select("user_id, display_name, interaction_count, trust_score, affinity_score, "
                    "respect_score, intimacy_score, irritation_score, admiration_score")
            .order("affinity_score", desc=True)
            .order("trust_score", desc=True)
            .order("interaction_count", desc=True)
            .limit(int(limit))
            .execute()
        )
        return result.data or []

    def get_birthdays_today(self, month, day):
        """Membros que fazem aniversário neste dia."""
        result = (
            self.client.table(self.relationships_table)
            .select("user_id, display_name, birthday_month, birthday_day")
            .eq("birthday_month", int(month))
            .eq("birthday_day", int(day))
            .limit(50)
            .execute()
        )
        return result.data or []

    def save_gift(self, character, user_id, item, note=""):
        row = {
            "character": str(character).casefold(),
            "user_id": str(user_id),
            "item": str(item or "").strip()[:80],
            "note": str(note or "").strip()[:200],
        }
        if not row["item"]:
            return False
        self.client.table("gifts").insert(row).execute()
        return True

    def get_gifts(self, character, user_id, limit=10):
        result = (
            self.client.table("gifts")
            .select("item, note, created_at")
            .eq("character", str(character).casefold())
            .eq("user_id", str(user_id))
            .order("created_at", desc=True)
            .limit(int(limit))
            .execute()
        )
        return result.data or []

    def get_command_cooldown(self, user_id, command, character):
        """Segundos restantes de espera para um comando que gasta IA (0 = liberado)."""
        from datetime import datetime, timezone
        result = (
            self.client.table("command_cooldowns")
            .select("last_used_at")
            .eq("user_id", str(user_id))
            .eq("command", str(command).casefold())
            .eq("character", str(character).casefold())
            .limit(1)
            .execute()
        )
        if not result.data:
            return 0
        import interactions
        return interactions.cooldown_remaining(
            command, result.data[0].get("last_used_at"),
            now=datetime.now(timezone.utc),
        )

    def mark_command_used(self, user_id, command, character):
        self.client.table("command_cooldowns").upsert({
            "user_id": str(user_id),
            "command": str(command).casefold(),
            "character": str(character).casefold(),
            "last_used_at": self.now_iso(),
        }, on_conflict="user_id,command,character").execute()

    def count_rows(self):
        """Número aproximado de linhas de memória — usado pelo /admin_status."""
        total = 0
        for table in (self.history_table, self.user_memory_table, self.relationships_table):
            try:
                result = self.client.table(table).select("user_id", count="exact").limit(1).execute()
                total += int(getattr(result, "count", 0) or 0)
            except Exception:
                pass
        return total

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
        # Marcas, assuntos, consequências e presentes também são "o que ela
        # guardou". Uma tabela ausente não pode interromper a limpeza.
        if self.character:
            for table in ("emotional_memories", "lasting_consequences",
                          "open_threads", "gifts"):
                try:
                    self.client.table(table).delete().eq(
                        "character", self.character
                    ).eq("user_id", user_id).execute()
                except Exception as error:
                    print(f"[MEMÓRIA] Falha ao limpar {table}: {type(error).__name__}")
        for table in self.extra_user_tables:
            try:
                self.client.table(table).delete().eq("user_id", user_id).execute()
            except Exception as error:
                print(f"[MEMÓRIA] Falha ao limpar {table}: {type(error).__name__}")

    def get_relationship(self, user_id):
        user_id = str(user_id)
        result = (
            self.client.table(self.relationships_table)
            .select(
                "trust_score, affinity_score, respect_score, intimacy_score, "
                "irritation_score, admiration_score, relationship_summary, "
                "updated_at, display_name, interaction_count, "
                "birthday_month, birthday_day, last_interaction_at, "
                f"{self.ping_opt_out_column}"
            ).eq("user_id", user_id).limit(1).execute()
        )
        if result.data:
            row = result.data[0]
            defaults = {
                "trust_score": 50, "affinity_score": 50,
                "respect_score": 50, "intimacy_score": 20,
                "irritation_score": 0, "admiration_score": 0,
                "relationship_summary": "",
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
            "respect_score": 50, "intimacy_score": 20,
            "irritation_score": 0, "admiration_score": 0,
            "relationship_summary": "",
            "updated_at": self.now_iso(),
        }
        self.client.table(self.relationships_table).insert(neutral).execute()
        return {key: value for key, value in neutral.items() if key != "user_id"}

    def update_relationship(
        self, user_id, trust_delta=0, affinity_delta=0,
        irritation_delta=0, summary=None, respect_delta=0,
        intimacy_delta=0, admiration_delta=0,
    ):
        current = self.get_relationship(user_id)
        defaults = {
            "trust_score": 50, "affinity_score": 50,
            "respect_score": 50, "intimacy_score": 20,
            "irritation_score": 0, "admiration_score": 0,
        }

        def bounded(field, delta):
            return max(0, min(100, int(current.get(field) if current.get(field) is not None else defaults[field]) + int(delta)))

        values = {
            "user_id": str(user_id),
            "trust_score": bounded("trust_score", trust_delta),
            "affinity_score": bounded("affinity_score", affinity_delta),
            "respect_score": bounded("respect_score", respect_delta),
            "intimacy_score": bounded("intimacy_score", intimacy_delta),
            "irritation_score": bounded("irritation_score", irritation_delta),
            "admiration_score": bounded("admiration_score", admiration_delta),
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
            .select("id, source_user_id, source_name, subject_name, claim_text, claim_type, verification_status, created_at")
            .eq("subject_user_id", str(user_id))
            .order("created_at", desc=True).limit(max(1, min(int(limit), 20))).execute()
        )
        return result.data or []

    def get_social_claims_made_by_user(self, user_id, limit=12):
        result = (
            self.client.table(self.social_memory_table)
            .select("id, subject_user_id, subject_name, claim_text, claim_type, verification_status, created_at")
            .eq("source_user_id", str(user_id))
            .order("created_at", desc=True).limit(max(1, min(int(limit), 20))).execute()
        )
        return result.data or []

    # -----------------------------------------------------------------
    # Memória emocional, consequências duradouras e assuntos em andamento
    # -----------------------------------------------------------------
    # Os métodos recebem a personagem ('rem'/'ram') porque as tabelas são
    # compartilhadas e separadas por coluna, não por tabela.

    def last_user_message_at(self, user_id):
        """Data da última mensagem do membro, ou None."""
        result = (
            self.client.table(self.history_table).select("created_at")
            .eq("user_id", str(user_id)).eq("role", "user")
            .order("id", desc=True).limit(1).execute()
        )
        return result.data[0].get("created_at") if result.data else None

    def register_channel_member(self, channel_id, user_id, user_name):
        """Marca presença da pessoa no canal, somando a contagem de mensagens."""
        if not channel_id:
            return None
        channel_id, user_id = str(channel_id), str(user_id)
        current = (
            self.client.table("channel_members")
            .select("id, message_count")
            .eq("channel_id", channel_id).eq("user_id", user_id)
            .limit(1).execute()
        ).data or []
        now = self.now_iso()
        if current:
            row = current[0]
            self.client.table("channel_members").update({
                "message_count": int(row.get("message_count") or 0) + 1,
                "last_seen_at": now,
                "user_name": str(user_name or "")[:100],
            }).eq("id", row.get("id")).execute()
            return row.get("id")
        inserted = self.client.table("channel_members").insert({
            "channel_id": channel_id,
            "user_id": user_id,
            "user_name": str(user_name or "")[:100],
            "message_count": 1,
            "first_seen_at": now,
            "last_seen_at": now,
        }).select("id").execute().data or []
        return inserted[0].get("id") if inserted else None

    def get_channel_members(self, channel_id, limit=8, days=30):
        """Quem costuma conversar neste canal, dos mais ativos para os menos."""
        if not channel_id:
            return []
        cutoff = datetime.now(timezone.utc) - timedelta(days=float(days))
        result = (
            self.client.table("channel_members")
            .select("user_id, user_name, message_count, last_seen_at")
            .eq("channel_id", str(channel_id))
            .gte("last_seen_at", cutoff.isoformat())
            .order("message_count", desc=True)
            .limit(max(1, min(int(limit), 20))).execute()
        )
        return result.data or []

    def save_emotional_memory(self, character, user_id, user_name, kind,
                              summary, intensity=1, channel_id=None,
                              source_text=None):
        character = str(character or "").casefold()
        if character not in {"rem", "ram", "echidna", "shaula"}:
            raise ValueError("Personagem precisa ser 'rem', 'ram', 'echidna' ou 'shaula'.")
        summary = str(summary or "").strip()[:500]
        if not summary:
            return None
        # A mensagem pode ser reprocessada por retries do Discord. Não duplique
        # a mesma lembrança emocional para o mesmo personagem/membro no mesmo dia.
        try:
            recent = (
                self.client.table("emotional_memories")
                .select("summary")
                .eq("character", character)
                .eq("user_id", str(user_id))
                .eq("kind", str(kind or "afeto")[:30])
                .order("created_at", desc=True)
                .limit(12).execute()
            ).data or []
            if any(str(item.get("summary") or "").casefold() == summary.casefold()
                   for item in recent):
                return None
        except Exception:
            # A gravação principal continua sendo tentada mesmo se a consulta
            # de deduplicação falhar por indisponibilidade temporária.
            pass
        row = {
            "character": character,
            "user_id": str(user_id),
            "user_name": str(user_name or "")[:100],
            "channel_id": str(channel_id) if channel_id else None,
            "kind": str(kind or "afeto")[:30],
            "intensity": max(1, min(5, int(intensity))),
            "summary": summary,
            "source_text": str(source_text or "")[:700] or None,
        }
        result = self.client.table("emotional_memories").insert(row).select("id").execute()
        rows = result.data or []
        return rows[0].get("id") if rows else None

    def get_emotional_memories(self, character, user_id, limit=6,
                               recent_days=None, strong_min_intensity=None):
        """Marcas emocionais da pessoa.

        Com `recent_days`, filtra por data (usado para o bloco "recente").
        Sem filtro, devolve as mais recentes — o chamador combina com as
        marcantes de qualquer época.
        """
        character = str(character or "").casefold()
        query = (
            self.client.table("emotional_memories")
            .select("kind, intensity, summary, created_at")
            .eq("character", character).eq("user_id", str(user_id))
        )
        if recent_days is not None:
            cutoff = datetime.now(timezone.utc) - timedelta(days=float(recent_days))
            query = query.gte("created_at", cutoff.isoformat())
        if strong_min_intensity is not None:
            query = query.gte("intensity", int(strong_min_intensity))
        result = query.order("created_at", desc=True).limit(
            max(1, min(int(limit), 20))
        ).execute()
        return result.data or []

    def get_emotional_memories_layered(self, character, user_id,
                                       recent_days=30, recent_limit=4,
                                       strong_limit=3, strong_min_intensity=4):
        """Combina marcas recentes com marcas fortes de qualquer época.

        Assim uma desculpa de seis meses atrás não desaparece só porque
        entraram quatro marcas novas.
        """
        recent = self.get_emotional_memories(
            character, user_id, limit=recent_limit, recent_days=recent_days,
        )
        try:
            strong = self.get_emotional_memories(
                character, user_id, limit=strong_limit,
                strong_min_intensity=strong_min_intensity,
            )
        except Exception:
            strong = []
        seen = {(row.get("summary"), row.get("created_at")) for row in recent}
        merged = list(recent)
        for row in strong:
            key = (row.get("summary"), row.get("created_at"))
            if key not in seen:
                merged.append(row)
                seen.add(key)
        return merged

    def add_lasting_consequence(self, character, user_id, user_name,
                                consequence, cause=None):
        character = str(character or "").casefold()
        if character not in {"rem", "ram", "echidna", "shaula"}:
            raise ValueError("Personagem precisa ser 'rem', 'ram', 'echidna' ou 'shaula'.")
        consequence = str(consequence or "").strip()[:500]
        if not consequence:
            return None
        existing = self.get_lasting_consequences(character, user_id, limit=20)
        if any(
            str(row.get("consequence") or "").casefold() == consequence.casefold()
            for row in existing
        ):
            return None
        row = {
            "character": character,
            "user_id": str(user_id),
            "user_name": str(user_name or "")[:100],
            "consequence": consequence,
            "cause": str(cause or "")[:500] or None,
            "active": True,
        }
        result = self.client.table("lasting_consequences").insert(row).select("id").execute()
        rows = result.data or []
        return rows[0].get("id") if rows else None

    def get_lasting_consequences(self, character, user_id, limit=5):
        character = str(character or "").casefold()
        result = (
            self.client.table("lasting_consequences")
            .select("consequence, cause, created_at")
            .eq("character", character).eq("user_id", str(user_id))
            .eq("active", True)
            .order("created_at", desc=True)
            .limit(max(1, min(int(limit), 20))).execute()
        )
        return result.data or []

    def deactivate_lasting_consequence(self, character, consequence_id):
        self.client.table("lasting_consequences").update({
            "active": False, "updated_at": self.now_iso(),
        }).eq("id", consequence_id).eq("character", str(character).casefold()).execute()

    def open_thread(self, character, user_id, user_name, topic,
                    detail=None, channel_id=None):
        character = str(character or "").casefold()
        if character not in {"rem", "ram", "echidna", "shaula"}:
            raise ValueError("Personagem precisa ser 'rem', 'ram', 'echidna' ou 'shaula'.")
        topic = str(topic or "").strip()[:200]
        if not topic:
            return None
        for row in self.get_open_threads(character, user_id, limit=10):
            if str(row.get("topic") or "").casefold() == topic.casefold():
                self.client.table("open_threads").update({
                    "detail": str(detail or "")[:700] or row.get("detail"),
                    "last_touched_at": self.now_iso(),
                    "updated_at": self.now_iso(),
                }).eq("id", row.get("id")).execute()
                return row.get("id")
        row = {
            "character": character,
            "user_id": str(user_id),
            "user_name": str(user_name or "")[:100],
            "channel_id": str(channel_id) if channel_id else None,
            "topic": topic,
            "detail": str(detail or "")[:700] or None,
            "status": "aberto",
            "last_touched_at": self.now_iso(),
        }
        result = self.client.table("open_threads").insert(row).select("id").execute()
        rows = result.data or []
        return rows[0].get("id") if rows else None

    def get_open_threads(self, character, user_id, limit=5, status="aberto",
                         max_age_days=None):
        """Assuntos em andamento. Com max_age_days, ignora os antigos demais."""
        character = str(character or "").casefold()
        query = (
            self.client.table("open_threads")
            .select("id, topic, detail, status, last_touched_at")
            .eq("character", character).eq("user_id", str(user_id))
        )
        if status:
            query = query.eq("status", status)
        if max_age_days is not None:
            cutoff = datetime.now(timezone.utc) - timedelta(days=float(max_age_days))
            query = query.gte("last_touched_at", cutoff.isoformat())
        result = query.order("last_touched_at", desc=True).limit(
            max(1, min(int(limit), 20))
        ).execute()
        return result.data or []

    def expire_old_threads(self, character, user_id, max_age_days=14):
        """Encerra assuntos que ninguém tocou há mais de max_age_days."""
        try:
            old = self.get_open_threads(character, user_id, limit=20)
        except Exception:
            return 0
        cutoff = datetime.now(timezone.utc) - timedelta(days=float(max_age_days))
        closed = 0
        for row in old:
            touched = row.get("last_touched_at")
            if not touched:
                continue
            try:
                when = datetime.fromisoformat(str(touched).replace("Z", "+00:00"))
            except (ValueError, TypeError):
                continue
            if when < cutoff:
                self.touch_open_thread(row.get("id"), status="encerrado")
                closed += 1
        return closed

    def close_open_threads(self, character, user_id):
        """Encerra todos os assuntos abertos desta pessoa (ela disse que resolveu)."""
        try:
            open_rows = self.get_open_threads(character, user_id, limit=20)
        except Exception:
            return 0
        closed = 0
        for row in open_rows:
            self.touch_open_thread(row.get("id"), status="encerrado")
            closed += 1
        return closed

    def touch_open_thread(self, thread_id, status="aberto"):
        self.client.table("open_threads").update({
            "status": str(status)[:20],
            "last_touched_at": self.now_iso(),
            "updated_at": self.now_iso(),
        }).eq("id", thread_id).execute()

    def get_recent_social_claims(self, limit=10):
        """Relatos mais recentes do canal, para a administração conferir o id."""
        result = (
            self.client.table(self.social_memory_table)
            .select("id, subject_user_id, subject_name, source_name, claim_text, "
                    "claim_type, verification_status, created_at")
            .order("created_at", desc=True).limit(max(1, min(int(limit), 30))).execute()
        )
        return result.data or []

    def verify_social_claim(self, claim_id, status, verified_by):
        """Marca um relato social como confirmado ou desmentido."""
        status = str(status or "").casefold()
        if status not in {"confirmado", "desmentido", "nao_verificado"}:
            raise ValueError("status precisa ser 'confirmado', 'desmentido' ou 'nao_verificado'.")
        self.client.table(self.social_memory_table).update({
            "verification_status": status,
            "verified_by": str(verified_by or "")[:100] or None,
            "verified_at": self.now_iso(),
        }).eq("id", claim_id).execute()
