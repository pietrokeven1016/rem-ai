"""Testes do romance entre personagens e membros."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

import romance
import world_continuity as world
from tests.test_world_continuity import FakeDb

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)

FRIEND = {"trust_score": 70, "affinity_score": 75, "irritation_score": 0}
NEUTRAL = {"trust_score": 50, "affinity_score": 50, "irritation_score": 0}
ANGRY = {"trust_score": 50, "affinity_score": 50, "irritation_score": 70}


@pytest.fixture(autouse=True)
def db(monkeypatch):
    fake = FakeDb()
    world.client = fake
    romance.client = fake
    world.invalidate_cache()
    monkeypatch.delenv("ROMANCE_ENABLED", raising=False)
    monkeypatch.delenv("ROMANCE_AUTO_BREAKUP", raising=False)
    monkeypatch.delenv("WORLD_AUTO_APPROVAL", raising=False)
    yield fake
    world.client = None
    romance.client = None
    world.invalidate_cache()


def _ago(**kw):
    return (NOW - timedelta(**kw)).isoformat()


def _ready_row(**extra):
    row = romance._fresh_row("rem", "42", "Ana")
    row["interest"] = 70
    row.update(extra)
    return row


# --------------------------------------------------------- regras puras

@pytest.mark.parametrize("text,expected", [
    ("Namorando Pietro", True),
    ("Rem está namorando o Pietro e muito apaixonada", True),
    ("Noiva do Pietro", True),
    ("Terminou o namoro com Pietro", False),
    ("Solteira", False),
    ("Ex-namorada do Pietro", False),
    ("Não está namorando ninguém", False),
    ("", False),
    ("Investigando o mistério da mansão", False),
])
def test_is_dating_text(text, expected):
    assert romance.is_dating_text(text) is expected


def test_interest_delta_levels():
    assert romance.interest_delta(FRIEND) == 2
    assert romance.interest_delta({"trust_score": 55, "affinity_score": 60, "irritation_score": 5}) == 1
    assert romance.interest_delta(NEUTRAL) == 0
    assert romance.interest_delta({"trust_score": 50, "affinity_score": 50, "irritation_score": 30}) == -1
    assert romance.interest_delta(ANGRY) == -2


def test_happiness_grows_when_close_and_present():
    assert romance.happiness_delta(FRIEND, 1) == (1, False)


def test_short_absence_does_not_hurt():
    assert romance.happiness_delta(FRIEND, 6) == (0, False)


def test_long_absence_hurts_only_by_absence():
    assert romance.happiness_delta(FRIEND, 20) == (-1, True)


def test_irritation_hurts_a_lot():
    assert romance.happiness_delta(ANGRY, 0) == (-5, False)


def test_absence_never_pushes_below_floor():
    row = _ready_row(status="dating", happiness=36, last_seen_at=_ago(days=40))
    changes, _ = romance.tick_row(row, FRIEND, NOW)
    assert changes["happiness"] == romance.ABSENCE_FLOOR


@pytest.mark.parametrize("rel,row_extra,occupied,expected", [
    (FRIEND, {}, False, (True, "aceita")),
    (FRIEND, {"interest": 10}, False, (False, "cedo")),
    (NEUTRAL, {}, False, (False, "cedo")),
    (ANGRY, {}, False, (False, "magoada")),
    (FRIEND, {}, True, (False, "ocupada")),
    (FRIEND, {"status": "dating"}, False, (False, "ja_namoram")),
    (FRIEND, {"last_refusal_at": _ago(days=1)}, False, (False, "espera")),
    (FRIEND, {"last_refusal_at": _ago(days=5)}, False, (True, "aceita")),
    (FRIEND, {"status": "ended", "ended_at": _ago(days=3)}, False, (False, "termino_recente")),
    (FRIEND, {"status": "ended", "ended_at": _ago(days=30)}, False, (True, "aceita")),
])
def test_proposal_decision(rel, row_extra, occupied, expected):
    row = _ready_row(**row_extra)
    assert romance.proposal_decision(rel, row, occupied=occupied, now=NOW) == expected


# ----------------------------------------------- estágios de tristeza

def test_unhappiness_goes_through_every_stage():
    row = _ready_row(status="dating", happiness=28)
    changes, action = romance.advance_unhappiness(row, 28, NOW, auto=True)
    assert action == "warn1" and changes["warning_stage"] == 1
    row.update(changes)

    # Antes de 3 dias nada acontece.
    assert romance.advance_unhappiness(row, 28, NOW + timedelta(days=1), auto=True) == ({}, None)

    later = NOW + timedelta(days=3)
    changes, action = romance.advance_unhappiness(row, 28, later, auto=True)
    assert action == "warn2" and changes["warning_stage"] == 2
    row.update(changes)

    # Felicidade 28 ainda não basta para o aviso final (precisa <= 25).
    assert romance.advance_unhappiness(row, 28, later + timedelta(days=3), auto=True) == ({}, None)

    last = later + timedelta(days=3)
    changes, action = romance.advance_unhappiness(row, 24, last, auto=True)
    assert action == "notice" and changes["warning_stage"] == 3
    row.update(changes)

    # Só termina depois das 24 h de aviso ao dono.
    assert romance.advance_unhappiness(row, 24, last + timedelta(hours=5), auto=True) == ({}, None)
    _, action = romance.advance_unhappiness(row, 24, last + timedelta(hours=25), auto=True)
    assert action == "end"


def test_auto_breakup_off_never_ends():
    row = _ready_row(status="dating", warning_stage=3, breakup_notice_at=_ago(days=5),
                     stage_at=_ago(days=5))
    assert romance.advance_unhappiness(row, 10, NOW, auto=False) == ({}, None)


def test_recovery_resets_the_warnings():
    row = _ready_row(status="dating", warning_stage=2, stage_at=_ago(days=1))
    changes, action = romance.advance_unhappiness(row, 50, NOW, auto=True)
    assert action == "recovered" and changes["warning_stage"] == 0


def test_protected_never_advances():
    row = _ready_row(status="dating", protected=True, warning_stage=0)
    assert romance.advance_unhappiness(row, 5, NOW, auto=True) == ({}, None)


# --------------------------------------------------------- /namorar

def _seed_interest(character="rem", user="42", value=70):
    row = romance.get_row(character, user)
    row["interest"] = value
    romance.save_row(row)


def test_accepting_writes_world_state_and_pinned_marco(db):
    _seed_interest()
    text, accepted = romance.request_dating("rem", "42", "Ana", FRIEND, NOW)
    assert accepted is True and "Ana" in text
    assert romance.get_row("rem", "42")["status"] == "dating"
    state = world.get_state("rem", "relacionamento")
    assert state["state_value"] == "Namorando Ana"
    events = db.tables["world_events"]
    assert events[-1]["pinned"] is True
    assert events[-1]["event_type"] == "relationship_started"


def test_refusal_sets_cooldown_and_writes_nothing_in_world(db):
    text, accepted = romance.request_dating("ram", "42", "Ana", FRIEND, NOW)  # interesse 0
    assert accepted is False
    row = romance.get_row("ram", "42")
    assert row["status"] == "none" and row["last_refusal_at"]
    assert "world_state" not in db.tables or db.tables["world_state"] == []

    _seed_interest("ram", "42", 90)
    text, accepted = romance.request_dating("ram", "42", "Ana", FRIEND, NOW + timedelta(hours=1))
    assert accepted is False  # ainda no tempo de espera


def test_character_in_another_relationship_refuses(db):
    world.set_state("rem", "Relacionamento", "Namorando Pietro", source="admin",
                    subject_user_id="999", subject_name="Pietro")
    _seed_interest()
    _, accepted = romance.request_dating("rem", "42", "Ana", FRIEND, NOW)
    assert accepted is False


def test_exclusivity_between_members(db):
    _seed_interest("rem", "42")
    _seed_interest("rem", "43")
    _, first = romance.request_dating("rem", "42", "Ana", FRIEND, NOW)
    _, second = romance.request_dating("rem", "43", "Bia", FRIEND, NOW)
    assert first is True and second is False


def test_existing_couple_is_recognized_not_rewritten(db):
    """O namoro que já existe na Continuidade Global (Ram + dono)."""
    world.set_state("ram", "Relacionamento", "Namorando Pietro e muito apaixonada",
                    source="admin", subject_user_id="777", subject_name="Pietro")
    before = [dict(r) for r in db.tables["world_state"]]
    text, accepted = romance.request_dating("ram", "777", "Pietro", NEUTRAL, NOW)
    assert accepted is False and "já" in text.lower()
    row = romance.get_row("ram", "777")
    assert row["status"] == "dating" and row["protected"] is True
    assert db.tables["world_state"] == before          # memória intacta
    assert not db.tables.get("world_events")           # nenhum evento novo


def test_disabled_by_env(monkeypatch):
    monkeypatch.setenv("ROMANCE_ENABLED", "0")
    text, accepted = romance.request_dating("rem", "42", "Ana", FRIEND, NOW)
    assert accepted is False
    assert romance.register_interaction("rem", "42", "Ana", FRIEND, NOW) is None
    assert romance.build_prompt_block("rem", "42", "Ana") == ""


# ------------------------------------------------ regra de ouro (proteção)

def _owner_world(db):
    world.set_state("ram", "Relacionamento", "Namorando Pietro", source="admin",
                    subject_user_id="777", subject_name="Pietro")
    return [dict(r) for r in db.tables["world_state"]]


def test_golden_rule_admin_state_is_never_overwritten_on_end(db):
    """Mesmo que o namoro romance termine, a situação do dono vira PENDENTE."""
    before = _owner_world(db)
    romance.set_protected("ram", "777", "Pietro", True, NOW)
    romance.set_protected("ram", "777", "Pietro", False, NOW)  # dono tira a proteção
    romance.end_relationship("ram", "777", "Pietro", reason="tristeza", now=NOW)
    assert db.tables["world_state"] == before
    pending = [e for e in db.tables["world_events"] if e["status"] == "pending"]
    assert pending and pending[0]["proposed_value"].startswith("Terminou")


def test_protected_couple_survives_any_unhappiness(db):
    before = _owner_world(db)
    romance.set_protected("ram", "777", "Pietro", True, NOW)
    row = romance.get_row("ram", "777")
    row.update({"happiness": 1, "last_seen_at": _ago(days=90)})
    romance.save_row(row)
    for day in range(0, 40):
        results = romance.daily_tick("ram", lambda uid: ANGRY, NOW + timedelta(days=day))
        assert all(r["action"] != "end" for r in results)
    final = romance.get_row("ram", "777")
    assert final["status"] == "dating" and final["warning_stage"] == 0
    assert db.tables["world_state"] == before
    assert not [e for e in db.tables.get("world_events", []) if "terminou" in e["summary"].lower()]


def test_set_protected_creates_row_without_touching_world(db):
    before = _owner_world(db)
    row = romance.set_protected("ram", "777", "Pietro", True, NOW)
    assert row["status"] == "dating" and row["protected"] is True
    assert db.tables["world_state"] == before
    assert not db.tables.get("world_events")


# ----------------------------------------------------- término por tristeza

def test_unprotected_couple_ends_after_warnings_and_notice(db):
    _seed_interest()
    romance.request_dating("rem", "42", "Ana", FRIEND, NOW)
    row = romance.get_row("rem", "42")
    row.update({"happiness": 20, "last_seen_at": _iso_now()})
    romance.save_row(row)

    actions = []
    for day in range(0, 14):
        moment = NOW + timedelta(days=day)
        row = romance.get_row("rem", "42")
        row["last_seen_at"] = moment.isoformat()      # ela a vê, mas está infeliz
        romance.save_row(row)
        for item in romance.daily_tick("rem", lambda uid: {"trust_score": 50,
                "affinity_score": 50, "irritation_score": 45}, moment):
            actions.append(item["action"])
        if "end" in actions:
            break
    assert actions[:3] == ["warn1", "warn2", "notice"]
    assert actions[-1] == "end"
    assert romance.get_row("rem", "42")["status"] == "ended"
    assert world.get_state("rem", "relacionamento")["state_value"].startswith("Terminou")


def _iso_now():
    return NOW.isoformat()


def test_tick_runs_once_per_day(db):
    row = romance.set_protected("rem", "42", "Ana", True, NOW)
    first = romance.daily_tick("rem", lambda uid: FRIEND, NOW)
    saved = romance.get_row("rem", "42")["happiness"]
    romance.daily_tick("rem", lambda uid: FRIEND, NOW + timedelta(hours=3))
    assert romance.get_row("rem", "42")["happiness"] == saved


# ------------------------------------------------------------ convivência

def test_interest_changes_once_per_day(db):
    romance.register_interaction("rem", "42", "Ana", FRIEND, NOW)
    romance.register_interaction("rem", "42", "Ana", FRIEND, NOW + timedelta(hours=2))
    assert romance.get_row("rem", "42")["interest"] == 2
    romance.register_interaction("rem", "42", "Ana", FRIEND, NOW + timedelta(days=1))
    assert romance.get_row("rem", "42")["interest"] == 4


def test_end_relationship_requires_dating(db):
    text, ended = romance.end_relationship("rem", "42", "Ana", now=NOW)
    assert ended is False


def test_member_can_end_and_marco_is_written(db):
    _seed_interest()
    romance.request_dating("rem", "42", "Ana", FRIEND, NOW)
    text, ended = romance.end_relationship("rem", "42", "Ana", reason="membro", now=NOW)
    assert ended is True
    assert romance.get_row("rem", "42")["status"] == "ended"
    assert db.tables["world_events"][-1]["event_type"] == "relationship_ended"


# ----------------------------------------------------------------- prompt

def test_prompt_block_by_stage(db):
    assert romance.build_prompt_block("rem", "42", "Ana") == ""
    _seed_interest(value=45)
    block = romance.build_prompt_block("rem", "42", "Ana")
    assert "NÃO se declara" in block

    row = romance.get_row("rem", "42")
    row.update({"status": "dating", "happiness": 80})
    romance.save_row(row)
    block = romance.build_prompt_block("rem", "42", "Ana")
    assert "namora Ana" in block and "feliz" in block
    assert "Nada sexual" in block
    assert "80" not in block  # nunca revela números

    row.update({"warning_stage": 2, "happiness": 20})
    romance.save_row(row)
    assert "precisa conversar" in romance.build_prompt_block("rem", "42", "Ana")


def test_status_text_never_shows_numbers():
    text = romance.status_text("rem", {"status": "dating", "happiness": 72}, "Ana")
    assert "feliz" in text and "72" not in text
