"""Testes da memória nova: emocional, consequências, assuntos, verificação e backup."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import social_memory  # noqa: E402
from memory_store import CharacterMemory  # noqa: E402


class FakeTable:
    """Tabela falsa mínima: guarda as chamadas e devolve dados combinados."""

    def __init__(self, name, rows=None):
        self.name = name
        self.rows = rows or []
        self.inserted = []
        self.updated = []
        self.filters = {}
        self._limit = None
        self._desc = False

    def select(self, *args, **kwargs):
        return self

    def insert(self, row):
        self.inserted.append(row)
        return self

    def update(self, values):
        self.updated.append(values)
        return self

    def delete(self):
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def order(self, *args, **kwargs):
        self._desc = bool(kwargs.get("desc"))
        return self

    def limit(self, value):
        self._limit = value
        return self

    def range(self, *args):
        return self

    def lt(self, *args, **kwargs):
        return self

    def execute(self):
        class Result:
            def __init__(self, data):
                self.data = data

        if self.inserted:
            data = [{"id": 99, **row} for row in self.inserted]
            self.rows.extend(data)
            return Result(data)
        if self.updated:
            return Result(self.rows)
        rows = [
            row for row in self.rows
            if all(str(row.get(k)) == str(v) for k, v in self.filters.items())
        ]
        if self._limit:
            rows = rows[: self._limit]
        return Result(rows)


class FakeClient:
    def __init__(self, tables=None):
        self.tables = tables or {}

    def table(self, name):
        return self.tables.setdefault(name, FakeTable(name))


def _store(tables=None):
    return CharacterMemory(
        FakeClient(tables),
        history_table="conversation_history",
        user_memory_table="user_memory",
        relationships_table="user_relationships",
        social_memory_table="social_memory",
        ping_timestamp_column="last_ping_at",
        ping_opt_out_column="ping_opt_out",
    )


# ---------------------------------------------------------------------
# save_message / get_channel_history
# ---------------------------------------------------------------------

def test_save_message_stores_channel_and_author():
    store = _store()
    store.save_message("1", "user", "oi", channel_id="42", author_name="Pietro")
    row = store.client.tables["conversation_history"].inserted[0]
    assert row["channel_id"] == "42"
    assert row["author_name"] == "Pietro"


def test_save_message_without_channel_still_works():
    store = _store()
    store.save_message("1", "user", "oi")
    row = store.client.tables["conversation_history"].inserted[0]
    assert "channel_id" not in row


def test_get_channel_history_filters_by_channel():
    rows = [
        {"user_id": "1", "author_name": "Pietro", "role": "user", "content": "a",
         "channel_id": "42"},
        {"user_id": "2", "author_name": "Ana", "role": "user", "content": "b",
         "channel_id": "42"},
    ]
    store = _store({"conversation_history": FakeTable("conversation_history", rows)})
    result = store.get_channel_history("42")
    assert len(result) == 2


def test_get_channel_history_without_channel_returns_empty():
    store = _store()
    assert store.get_channel_history(None) == []


# ---------------------------------------------------------------------
# Memória emocional
# ---------------------------------------------------------------------

def test_save_emotional_memory_inserts_row():
    store = _store()
    store.save_emotional_memory("rem", "1", "Pietro", "desculpa",
                                "pediu desculpas", intensity=4, channel_id="42")
    row = store.client.tables["emotional_memories"].inserted[0]
    assert row["character"] == "rem"
    assert row["kind"] == "desculpa"
    assert row["intensity"] == 4


def test_save_emotional_memory_rejects_unknown_character():
    store = _store()
    try:
        store.save_emotional_memory("roswaal", "1", "x", "afeto", "oi")
    except ValueError:
        return
    raise AssertionError("deveria recusar personagem desconhecida")


def test_save_emotional_memory_ignores_empty_summary():
    store = _store()
    assert store.save_emotional_memory("rem", "1", "x", "afeto", "   ") is None


def test_emotional_intensity_is_clamped():
    store = _store()
    store.save_emotional_memory("rem", "1", "x", "afeto", "oi", intensity=99)
    assert store.client.tables["emotional_memories"].inserted[0]["intensity"] == 5


# ---------------------------------------------------------------------
# Consequências duradouras
# ---------------------------------------------------------------------

def test_add_lasting_consequence_inserts():
    store = _store()
    store.add_lasting_consequence("rem", "1", "Pietro",
                                  "parou de usar apelido com ele", cause="briga")
    row = store.client.tables["lasting_consequences"].inserted[0]
    assert row["consequence"] == "parou de usar apelido com ele"
    assert row["active"] is True


def test_duplicate_consequence_is_not_repeated():
    rows = [{"character": "rem", "user_id": "1", "active": True,
             "consequence": "parou de usar apelido com ele"}]
    store = _store({"lasting_consequences": FakeTable("lasting_consequences", rows)})
    assert store.add_lasting_consequence(
        "rem", "1", "Pietro", "parou de usar apelido com ele") is None


# ---------------------------------------------------------------------
# Assuntos em andamento
# ---------------------------------------------------------------------

def test_open_thread_creates_new_topic():
    store = _store()
    thread_id = store.open_thread("rem", "1", "Pietro", "depois te conto",
                                  detail="viagem")
    table = store.client.tables["open_threads"]
    assert table.inserted
    assert thread_id == 99


def test_open_thread_updates_existing_topic():
    rows = [{"id": 7, "character": "rem", "user_id": "1", "status": "aberto",
             "topic": "depois te conto", "detail": "viagem"}]
    store = _store({"open_threads": FakeTable("open_threads", rows)})
    thread_id = store.open_thread("rem", "1", "Pietro", "depois te conto",
                                  detail="viagem ao litoral")
    table = store.client.tables["open_threads"]
    assert thread_id == 7
    assert not table.inserted
    assert table.updated[0]["detail"] == "viagem ao litoral"


def test_open_thread_requires_topic():
    store = _store()
    assert store.open_thread("rem", "1", "Pietro", "  ") is None


# ---------------------------------------------------------------------
# Verificação de relatos
# ---------------------------------------------------------------------

def test_parse_verification_command():
    assert social_memory.parse_verification_command(
        "!verificar_relato 12 confirmar") == (12, "confirmado")
    assert social_memory.parse_verification_command(
        "!verificar_relato 12 desmentir") == (12, "desmentido")
    assert social_memory.parse_verification_command("!verificar_relato 12") == (None, None)
    assert social_memory.parse_verification_command("!verificar_relato x confirmar") == (None, None)
    assert social_memory.parse_verification_command("oi") == (None, None)


def test_verify_social_claim_updates_row():
    store = _store()
    store.verify_social_claim(5, "confirmado", "admin:1")
    values = store.client.tables["social_memory"].updated[0]
    assert values["verification_status"] == "confirmado"
    assert values["verified_by"] == "admin:1"


def test_verify_social_claim_rejects_bad_status():
    store = _store()
    try:
        store.verify_social_claim(5, "talvez", "admin:1")
    except ValueError:
        return
    raise AssertionError("deveria recusar status inválido")


def test_auto_confirm_own_claims_confirms_pending():
    rows = [{"id": 3, "verification_status": "nao_verificado"}]

    class Module:
        def __init__(self):
            self.calls = []

        def get_social_claims_made_by_user(self, user_id, limit=5):
            return rows

        def verify_social_claim(self, claim_id, status, verified_by):
            self.calls.append((claim_id, status, verified_by))

    module = Module()
    total = social_memory.auto_confirm_own_claims(
        "rem", module, "1", "sim, foi eu que contei isso")
    assert total == 1
    assert module.calls[0][0] == 3


def test_auto_confirm_ignores_unrelated_message():
    class Module:
        def get_social_claims_made_by_user(self, user_id, limit=5):
            raise AssertionError("não deveria consultar")

    assert social_memory.auto_confirm_own_claims("rem", Module(), "1", "bom dia") == 0


# ---------------------------------------------------------------------
# Backup
# ---------------------------------------------------------------------

def test_backup_table_list_includes_new_tables():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import backup_lib

    for table in ("emotional_memories", "lasting_consequences", "open_threads"):
        assert table in backup_lib.TABLES
    assert "rem_shared_memory" not in backup_lib.TABLES


def test_backup_report_formats_rows():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import backup_lib

    text = backup_lib.format_report({
        "user_memory": {"rows": 3, "written": 3, "mode": "upsert"},
        "open_threads": {"rows": 1, "written": 0, "mode": "insert",
                         "error": "timeout"},
    })
    assert "user_memory: 3 linha(s)" in text
    assert "ERRO: timeout" in text


# ---------------------------------------------------------------------------
# Eixos independentes do relacionamento
# ---------------------------------------------------------------------------

def test_update_relationship_persists_all_six_independent_axes():
    class RelationshipTable(FakeTable):
        def __init__(self, name, rows=None):
            super().__init__(name, rows)
            self.upserted = None

        def upsert(self, values):
            self.upserted = dict(values)
            return self

        def execute(self):
            if self.upserted is not None:
                existing = next((row for row in self.rows
                                 if str(row.get("user_id")) == str(self.upserted.get("user_id"))), None)
                if existing is None:
                    self.rows.append(dict(self.upserted))
                else:
                    existing.update(self.upserted)
                class Result:
                    data = [dict(self.upserted)]
                return Result()
            return super().execute()

    table = RelationshipTable("user_relationships", [{
        "user_id": "1", "trust_score": 50, "affinity_score": 50,
        "respect_score": 50, "intimacy_score": 20, "irritation_score": 0,
        "admiration_score": 0, "interaction_count": 2,
        "relationship_summary": "", "updated_at": "2026-12-30T00:00:00+00:00",
        "ping_opt_out": False,
    }])
    store = _store({"user_relationships": table})
    updated = store.update_relationship(
        "1", trust_delta=5, affinity_delta=1, respect_delta=3,
        intimacy_delta=2, irritation_delta=-1, admiration_delta=4,
    )
    assert updated["trust_score"] == 55
    assert updated["affinity_score"] == 51
    assert updated["respect_score"] == 53
    assert updated["intimacy_score"] == 22
    assert updated["irritation_score"] == 0
    assert updated["admiration_score"] == 4

