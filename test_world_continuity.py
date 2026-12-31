"""Testes da Memória de Continuidade Global."""
from __future__ import annotations

import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

import world_continuity as world  # noqa: E402


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, db, table):
        self.db = db
        self.table_name = table
        self.rows = db.tables.setdefault(table, [])
        self.op = "select"
        self.filters = {}
        self.payload = None
        self.conflict = None
        self.desc = False
        self.max = None

    def select(self, *_a):
        self.op = "select"
        return self

    def eq(self, column, value):
        self.filters[column] = value
        return self

    def order(self, column, desc=False):
        self.order_by = column
        self.desc = desc
        return self

    def limit(self, n):
        self.max = n
        return self

    def upsert(self, payload, on_conflict=None):
        self.op, self.payload, self.conflict = "upsert", payload, on_conflict
        return self

    def insert(self, payload):
        self.op, self.payload = "insert", payload
        return self

    def update(self, payload):
        self.op, self.payload = "update", payload
        return self

    def delete(self):
        self.op = "delete"
        return self

    def _match(self, row):
        return all(str(row.get(k)) == str(v) for k, v in self.filters.items())

    def execute(self):
        if self.op == "select":
            out = [dict(r) for r in self.rows if self._match(r)]
            col = getattr(self, "order_by", None)
            if col:
                out.sort(key=lambda r: str(r.get(col) or ""), reverse=self.desc)
            return _Result(out[: self.max] if self.max else out)
        if self.op == "upsert":
            keys = [k.strip() for k in self.conflict.split(",")]
            for row in self.rows:
                if all(row.get(k) == self.payload.get(k) for k in keys):
                    row.update(self.payload)
                    return _Result([dict(row)])
            row = dict(self.payload)
            row.setdefault("created_at", datetime.now(timezone.utc).isoformat())
            self.rows.append(row)
            return _Result([dict(row)])
        if self.op == "insert":
            row = dict(self.payload)
            row["id"] = self.db.next_id
            self.db.next_id += 1
            row.setdefault("share_count", 0)
            row.setdefault("created_at", datetime.now(timezone.utc).isoformat())
            self.rows.append(row)
            return _Result([dict(row)])
        if self.op == "update":
            changed = []
            for row in self.rows:
                if self._match(row):
                    row.update(self.payload)
                    changed.append(dict(row))
            return _Result(changed)
        if self.op == "delete":
            self.rows[:] = [r for r in self.rows if not self._match(r)]
            return _Result([])
        raise AssertionError(self.op)


class FakeDb:
    def __init__(self):
        self.tables = {}
        self.next_id = 1

    def table(self, name):
        return _Query(self, name)


@pytest.fixture(autouse=True)
def db():
    fake = FakeDb()
    world.client = fake
    world.invalidate_cache()
    yield fake
    world.client = None
    world.invalidate_cache()


def _ago(**kwargs):
    return (datetime.now(timezone.utc) - timedelta(**kwargs)).isoformat()


# ---------------------------------------------------------------- validação

def test_character_must_be_known():
    with pytest.raises(ValueError):
        world.set_state("beatrice", "Relacionamento", "Solteira")


def test_state_needs_name_and_value():
    with pytest.raises(ValueError):
        world.set_state("rem", "  ", "Namorando")
    with pytest.raises(ValueError):
        world.set_state("rem", "Relacionamento", "  ")
    with pytest.raises(ValueError):
        world.set_state("rem", "Relacionamento", "x" * (world.MAX_STATE_VALUE + 1))


def test_event_needs_text_and_respects_limit():
    with pytest.raises(ValueError):
        world.add_event("rem", " ")
    with pytest.raises(ValueError):
        world.add_event("rem", "x" * (world.MAX_EVENT_SUMMARY + 1))


def test_invalid_audience_is_rejected():
    with pytest.raises(ValueError):
        world.add_event("rem", "Algo aconteceu", audience="mundo")


def test_slugify_removes_accents_and_symbols():
    assert world.slugify("Relacionamento Amoroso!") == "relacionamento_amoroso"
    assert world.slugify("Situação") == "situacao"


# -------------------------------------------------------------- visibilidade

def test_default_audience_is_sisters_for_rem_and_self_for_echidna():
    assert world.set_state("rem", "Relacionamento", "Namorando Pietro")["audience"] == "sisters"
    assert world.set_state("echidna", "Estudo", "Investigando")["audience"] == "self"


@pytest.mark.parametrize("viewer,owner,audience,expected", [
    ("rem", "rem", "self", True),
    ("ram", "rem", "sisters", True),
    ("ram", "rem", "self", False),
    ("echidna", "rem", "sisters", False),
    ("echidna", "rem", "all", True),
    ("rem", "echidna", "sisters", False),
    ("rem", "echidna", "all", True),
])
def test_is_visible_to(viewer, owner, audience, expected):
    assert world.is_visible_to(viewer, owner, audience) is expected


# ------------------------------------------------------ o caso do namoro

def test_rem_dating_is_known_by_rem_and_ram_for_any_member():
    """O caso central: a vida da Rem vale para qualquer conversa."""
    world.set_state("rem", "Relacionamento", "Namorando Pietro",
                    event_text="Rem começou a namorar Pietro.")

    rem_prompt = world.build_world_context("rem")
    ram_prompt = world.build_world_context("ram")

    assert "Namorando Pietro" in rem_prompt
    assert "Rem começou a namorar Pietro" in rem_prompt
    assert "VOCÊ — Relacionamento" in rem_prompt
    # Ram sabe do namoro da irmã, e sabe que é da irmã.
    assert "Namorando Pietro" in ram_prompt
    assert "REM (sua irmã gêmea)" in ram_prompt
    # Nada disso exige saber quem é o membro: a função nem recebe um usuário.


def test_echidna_does_not_know_sisters_private_life_by_default():
    world.set_state("rem", "Relacionamento", "Namorando Pietro")
    assert world.build_world_context("echidna") == ""


def test_all_audience_reaches_echidna():
    world.set_state("rem", "Relacionamento", "Namorando Pietro", audience="all")
    assert "Namorando Pietro" in world.build_world_context("echidna")


def test_self_audience_stays_private_from_sister():
    world.set_state("rem", "Segredo", "Guarda um segredo", audience="self")
    assert world.build_world_context("ram") == ""
    assert "Guarda um segredo" in world.build_world_context("rem")


# ---------------------------------------------- estado muda, histórico fica

def test_breakup_replaces_state_but_keeps_history():
    world.set_state("rem", "Relacionamento", "Namorando Pietro",
                    event_text="Rem começou a namorar Pietro.")
    world.set_state("rem", "Relacionamento", "Solteira, magoada com o término",
                    event_text="Rem e Pietro terminaram.")

    states = world.list_states("rem")
    assert len(states) == 1
    assert states[0]["state_value"].startswith("Solteira")

    events = [e["summary"] for e in world.list_events("rem")]
    assert "Rem começou a namorar Pietro." in events
    assert "Rem e Pietro terminaram." in events

    prompt = world.build_world_context("rem")
    assert "Solteira, magoada" in prompt
    assert "Namorando Pietro" not in prompt.split("ACONTECIMENTOS")[0]


def test_clear_state_can_log_an_event():
    world.set_state("rem", "Relacionamento", "Namorando Pietro")
    world.clear_state("rem", "relacionamento", event_text="Rem e Pietro terminaram.")
    assert world.list_states("rem") == []
    assert [e["summary"] for e in world.list_events("rem")] == ["Rem e Pietro terminaram."]


def test_delete_event():
    row = world.add_event("rem", "Algo aconteceu")
    world.delete_event(row["id"])
    assert world.list_events("rem") == []


# ------------------------------------------------------------------ prompt

def test_empty_world_gives_empty_context():
    assert world.build_world_context("rem") == ""


def test_unknown_viewer_gives_empty_context():
    assert world.build_world_context("beatrice") == ""


def test_prompt_tells_character_not_to_mention_the_panel():
    world.add_event("rem", "Rem ficou feliz")
    prompt = world.build_world_context("rem")
    assert "CONTINUIDADE GLOBAL" in prompt
    assert "QUALQUER membro" in prompt
    assert "painel" in prompt  # a regra proíbe citar o painel


def test_database_failure_never_breaks_the_answer():
    class Broken:
        def table(self, _):
            raise RuntimeError("supabase fora do ar")

    world.client = Broken()
    world.invalidate_cache()
    assert world.build_world_context("rem") == ""


def test_old_events_return_when_related_to_the_message(db):
    db.tables["world_events"] = [
        {"id": 100, "character": "rem", "summary": "Rem ganhou um broche de Pietro",
         "audience": "sisters", "created_at": _ago(days=300), "share_count": 0},
    ]
    for i in range(world.RECENT_EVENTS_IN_PROMPT):
        db.tables["world_events"].append({
            "id": i, "character": "rem", "summary": f"Evento recente número {i}",
            "audience": "sisters", "created_at": _ago(hours=i + 1), "share_count": 0,
        })
    assert "broche" not in world.build_world_context("rem", "oi, tudo bem?")
    world.invalidate_cache()
    assert "broche" in world.build_world_context("rem", "cadê aquele broche?")


def test_context_lists_most_recent_first():
    world.add_event("rem", "Primeiro")
    db_rows = world.client.tables["world_events"]
    db_rows[0]["created_at"] = _ago(days=5)
    world.add_event("rem", "Segundo")
    world.invalidate_cache()
    text = world.build_world_context("rem")
    assert text.index("Segundo") < text.index("Primeiro")


def test_sisters_context_is_neutral_and_skips_private(db):
    world.add_event("rem", "Rem começou a namorar Pietro.")
    world.add_event("ram", "Ram segredo", audience="self")
    world.add_event("echidna", "Echidna estudou", audience="all")
    text = world.build_sisters_context()
    assert "REM: Rem começou" in text
    assert "VOCÊ" not in text
    assert "Ram segredo" not in text
    assert "Echidna estudou" not in text


# -------------------------------------------------- iniciativa espontânea

def test_fresh_event_can_be_picked_and_counted():
    row = world.add_event("rem", "Rem começou a namorar Pietro.")
    picked = world.pick_event_to_share("rem")
    assert picked and picked["id"] == row["id"]
    hint, event_id = world.build_share_hint("rem")
    assert "namorar Pietro" in hint and event_id == row["id"]

    world.mark_event_shared(event_id)
    world.mark_event_shared(event_id)
    assert world.pick_event_to_share("rem") is None  # limite de 2 comentários


def test_old_event_is_not_picked():
    world.add_event("rem", "Algo antigo")
    world.client.tables["world_events"][0]["created_at"] = _ago(hours=100)
    world.invalidate_cache()
    assert world.pick_event_to_share("rem") is None


def test_character_does_not_comment_on_other_characters_event():
    world.add_event("ram", "Ram fez algo")
    assert world.pick_event_to_share("rem") is None


def test_no_share_hint_when_nothing_happened():
    assert world.build_share_hint("rem") == ("", None)


# ------------------------------------------------- integração com o main.py

def test_every_character_prompt_includes_the_continuity_block():
    """Se alguém tirar a chamada de um dos geradores, este teste acusa."""
    import inspect
    import os

    os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
    os.environ.setdefault("SUPABASE_SECRET_KEY", "unit-test-only")
    os.environ.setdefault("DISCORD_TOKEN", "x")
    os.environ.setdefault("RAM_DISCORD_TOKEN", "x")
    os.environ.setdefault("GROQ_API_KEY", "x")
    if "supabase" not in sys.modules:
        fake = types.ModuleType("supabase")
        fake.create_client = lambda *_a, **_k: None
        sys.modules["supabase"] = fake
    import main

    for fn, marker in (
        (main.generate_response, '_world_continuity_prompt_section("rem"'),
        (main.generate_ram_response, '_world_continuity_prompt_section("ram"'),
        (main.generate_echidna_response, '_world_continuity_prompt_section("echidna"'),
        (main.generate_spontaneous_response, '_world_spontaneous_blocks("rem")'),
        (main.generate_ram_spontaneous_response, '_world_spontaneous_blocks("ram")'),
        (main.generate_private_sister_conversation, "build_sisters_context"),
        (main.generate_sister_interjection, "_world_continuity_prompt_section(other_sister)"),
        (main.generate_idle_sister_turn, "_world_continuity_prompt_section(speaker"),
    ):
        assert marker in inspect.getsource(fn), fn.__name__


def test_echidna_protects_the_continuity_block_from_trimming():
    import inspect

    import main

    assert '"CONTINUIDADE GLOBAL"' in inspect.getsource(main.generate_echidna_response)
