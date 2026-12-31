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
    assert romance.interest_delta(FRIEND) == 4
    assert romance.interest_delta({"trust_score": 55, "affinity_score": 60, "irritation_score": 5}) == 2
    assert romance.interest_delta(NEUTRAL) == 1
    assert romance.interest_delta({"trust_score": 50, "affinity_score": 50, "irritation_score": 30}) == -1
    assert romance.interest_delta(ANGRY) == -3


def test_happiness_grows_when_close_and_present():
    assert romance.happiness_delta(FRIEND, 1) == (3, False)


def test_short_absence_does_not_hurt():
    assert romance.happiness_delta(FRIEND, 1) == (3, False)
    assert romance.happiness_delta(FRIEND, 6, excused=True) == (0, False)


def test_long_absence_hurts_only_by_absence():
    assert romance.happiness_delta(FRIEND, 20) == (-12, True)


def test_irritation_hurts_a_lot():
    assert romance.happiness_delta(ANGRY, 0) == (-10, False)


def test_absence_drops_happiness_without_artificial_floor():
    row = _ready_row(status="dating", happiness=36, last_seen_at=_ago(days=40))
    changes, _ = romance.tick_row(row, FRIEND, NOW)
    assert changes["happiness"] == 24


@pytest.mark.parametrize("rel,row_extra,occupied,expected", [
    (FRIEND, {}, False, (True, "aceita")),
    (FRIEND, {"interest": 10}, False, (False, "cedo")),
    (NEUTRAL, {}, False, (True, "aceita")),
    (ANGRY, {}, False, (False, "magoada")),
    (FRIEND, {}, True, (False, "ocupada")),
    (FRIEND, {"status": "dating"}, False, (False, "ja_namoram")),
    (FRIEND, {"last_refusal_at": _ago(hours=6)}, False, (False, "espera")),
    (FRIEND, {"last_refusal_at": _ago(days=5)}, False, (True, "aceita")),
    (FRIEND, {"status": "ended", "ended_at": _ago(days=1)}, False, (False, "termino_recente")),
    (FRIEND, {"status": "ended", "ended_at": _ago(days=30)}, False, (True, "aceita")),
])
def test_proposal_decision(rel, row_extra, occupied, expected):
    row = _ready_row(**row_extra)
    assert romance.proposal_decision(rel, row, occupied=occupied, now=NOW) == expected


# ----------------------------------------------- estágios de tristeza

def test_unhappiness_goes_through_every_stage():
    row = _ready_row(status="dating", happiness=35)
    changes, action = romance.advance_unhappiness(row, 35, NOW, auto=True)
    assert action == "warn1" and changes["warning_stage"] == 1
    row.update(changes)

    # Antes de 1 dia nada acontece.
    assert romance.advance_unhappiness(row, 35, NOW + timedelta(hours=12), auto=True) == ({}, None)

    later = NOW + timedelta(days=1)
    changes, action = romance.advance_unhappiness(row, 35, later, auto=True)
    assert action == "warn2" and changes["warning_stage"] == 2
    row.update(changes)

    # Felicidade 35 ainda não basta para o aviso final (precisa <= 30).
    assert romance.advance_unhappiness(row, 35, later + timedelta(days=1), auto=True) == ({}, None)

    last = later + timedelta(days=1)
    changes, action = romance.advance_unhappiness(row, 28, last, auto=True)
    assert action == "notice" and changes["warning_stage"] == 3
    row.update(changes)

    # Só termina depois das 12 h de aviso ao dono.
    assert romance.advance_unhappiness(row, 28, last + timedelta(hours=5), auto=True) == ({}, None)
    _, action = romance.advance_unhappiness(row, 28, last + timedelta(hours=13), auto=True)
    assert action == "end"


def test_auto_breakup_off_never_ends():
    row = _ready_row(status="dating", warning_stage=3, breakup_notice_at=_ago(days=5),
                     stage_at=_ago(days=5))
    assert romance.advance_unhappiness(row, 10, NOW, auto=False) == ({}, None)


def test_recovery_resets_the_warnings():
    row = _ready_row(status="dating", warning_stage=2, stage_at=_ago(days=1))
    changes, action = romance.advance_unhappiness(row, 60, NOW, auto=True)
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
    assert romance.get_row("rem", "42")["interest"] == 4
    romance.register_interaction("rem", "42", "Ana", FRIEND, NOW + timedelta(days=1))
    assert romance.get_row("rem", "42")["interest"] == 8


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
    assert "gostar de Ana" in block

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


# ------------------------------------------------- recursos do namoro v17

def _dating_row(character="rem", user="42", since=None):
    row = romance.set_protected(character, user, "Ana", True, NOW)
    row.update({"since": since or NOW.isoformat(), "happiness": 80})
    romance.save_row(row)
    return row


def test_romantic_memories_are_separate_and_idempotent(db):
    _dating_row()
    first = romance.record_romantic_memory(
        "rem", "42", "desafio", "Assunto para acompanhar: competição",
        "Hoje perdi uma competição importante.", importance=4, follow_up_status="open", now=NOW)
    second = romance.record_romantic_memory(
        "rem", "42", "desafio", "Assunto para acompanhar: competição",
        "Texto duplicado", importance=4, follow_up_status="open", now=NOW)
    assert first and second
    assert len([m for m in db.tables["romance_memories"] if m["character"] == "rem"]) == 1
    assert not db.tables.get("emotional_memories")


def test_romantic_memory_is_not_saved_without_dating(db):
    assert romance.record_romantic_memory("rem", "42", "desafio", "Prova", "Texto") is None
    assert db.tables.get("romance_memories", []) == []


def test_conversation_captures_life_event_as_follow_up(db):
    _dating_row()
    count = romance.capture_romantic_message(
        "rem", "42", "Hoje foi um dia horrível, perdi uma competição que estava tentando vencer há semanas.", now=NOW)
    memories = romance.get_romantic_memories("rem", "42")
    assert count == 1
    assert memories[0]["kind"] == "desafio"
    assert memories[0]["follow_up_status"] == "open"
    assert "competição" in memories[0]["context"]


def test_conversation_learns_affection_preference_and_habit(db):
    _dating_row()
    romance.capture_romantic_message("rem", "42", "Eu gosto quando você se lembra das pequenas coisas.", now=NOW)
    romance.capture_romantic_message("rem", "42", "Eu gosto quando você se lembra de algo que eu contei.", now=NOW + timedelta(days=1))
    row = romance.get_row("rem", "42")
    assert "gestos" in row["preferences"]
    assert "gestos" in row["habits"]


def test_explicit_inside_joke_is_remembered_but_laughter_alone_is_not(db):
    _dating_row()
    assert romance.capture_romantic_message("rem", "42", "kkkkkkkk isso foi engraçado", now=NOW) == 0
    assert romance.capture_romantic_message("rem", "42", "Lembra daquela vez que você queimou o jantar? Nossa piada interna!", now=NOW) >= 1
    row = romance.get_row("rem", "42")
    assert row["inside_jokes"]


def test_sensitive_personal_information_is_not_captured(db):
    _dating_row()
    count = romance.capture_romantic_message(
        "rem", "42", "Recebi um diagnóstico e comecei um medicamento novo.", now=NOW)
    assert count == 0
    assert not [m for m in db.tables.get("romance_memories", []) if m["character"] == "rem"]


def test_encounter_creates_event_and_increases_happiness(db):
    row = _dating_row()
    old_happiness = row["happiness"]
    scene = romance.create_date("rem", "42", "Ana", NOW + timedelta(days=1))
    current = romance.get_row("rem", "42")
    memories = romance.get_romantic_memories("rem", "42")
    assert "Rem" in scene
    assert current["happiness"] == old_happiness + 6
    assert {m["kind"] for m in memories} >= {"encontro", "primeiro_encontro"}


def test_gifts_increase_happiness_and_keep_only_one_first_gift_milestone(db):
    row = _dating_row()
    before = row["happiness"]

    assert romance.register_gift("rem", "42", "um buquê", NOW)
    assert romance.register_gift("rem", "42", "um livro", NOW + timedelta(days=1))

    current = romance.get_row("rem", "42")
    gifts = romance.get_romantic_memories("rem", "42", limit=100, kind="presente")
    firsts = romance.get_romantic_memories("rem", "42", limit=100, kind="primeiro_presente")
    assert current["happiness"] == before + 10
    assert len(firsts) == 1
    assert len(gifts) == 2
    assert any(item["title"] == "Primeiro presente" for item in gifts)
    assert any(item["title"].startswith("Presente: um livro —") for item in gifts)


def test_nickname_and_preference_can_be_set(db):
    _dating_row()
    success, _ = romance.set_nickname("rem", "42", "meu raio de sol")
    assert success is True
    success, _ = romance.set_preference("rem", "42", "conversar sobre meu dia")
    assert success is True
    assert romance.get_row("rem", "42")["nickname"] == "meu raio de sol"
    assert "conversar sobre meu dia" in romance.preferences_text("rem", "42")


def test_anniversary_is_registered_only_once_and_time_together_is_calculated(db):
    since = (NOW - timedelta(days=30)).isoformat()
    row = _dating_row(since=since)
    row["last_tick_day"] = NOW.date().isoformat()
    row["last_anniversary_months"] = 0
    romance.save_row(row)
    result = romance.daily_tick("rem", lambda _uid: FRIEND, NOW)
    assert len([item for item in result if item["action"] == "anniversary"]) == 1
    result_again = romance.daily_tick("rem", lambda _uid: FRIEND, NOW)
    assert not [item for item in result_again if item["action"] == "anniversary"]
    assert "1 mês completo" in romance.time_together_text("rem", "42", NOW)


def test_monthly_count_handles_end_of_month_dates():
    jan_31 = datetime(2026, 1, 31, 12, 0, tzinfo=timezone.utc)
    feb_28 = datetime(2026, 2, 28, 12, 0, tzinfo=timezone.utc)
    assert romance.months_together(jan_31, feb_28) == 1


def test_good_breakup_can_end_as_friendship(db):
    _dating_row()
    text, ended = romance.end_relationship("rem", "42", "Ana", reason="membro", now=NOW)
    row = romance.get_row("rem", "42")
    assert ended and "amizade" in text.lower()
    assert row["end_tone"] == "amigavel"
    assert "[Amizade após o namoro]" in romance.build_prompt_block("rem", "42", "Ana")


def test_new_relationship_after_breakup_clears_old_conflict_and_end_state(db):
    row = _dating_row(since=(NOW - timedelta(days=90)).isoformat())
    row["conflict_reason"] = "um comentário antigo a deixou magoada"
    row["reconciliation_pending"] = True
    romance.save_row(row)
    romance.end_relationship("rem", "42", "Ana", reason="membro", now=NOW)

    _, accepted = romance.request_dating("rem", "42", "Ana", FRIEND, now=NOW + timedelta(days=30))
    current = romance.get_row("rem", "42")
    assert accepted is True
    assert current["since"] == (NOW + timedelta(days=30)).isoformat()
    assert current["end_tone"] == ""
    assert current["ended_at"] is None
    assert current["conflict_reason"] == ""
    assert current["reconciliation_pending"] is False


def test_ended_relationship_does_not_reactivate_romantic_prompt():
    row = romance._fresh_row("rem", "42", "Ana")
    row.update({"status": "ended", "interest": 100, "end_tone": "amigavel"})
    romance.save_row(row)
    prompt = romance.build_prompt_block("rem", "42", "Ana")
    assert "[Amizade após o namoro]" in prompt
    assert "começa a gostar" not in prompt


def test_sister_reacts_with_protection_without_romantic_triangle(db):
    _dating_row("ram")
    own = romance.get_row("rem", "42")
    own["interest"] = 100
    romance.save_row(own)

    prompt = romance.build_prompt_block("rem", "42", "Ana")
    assert "[Relacionamento da irmã]" in prompt
    assert "Não dispute romanticamente" in prompt
    assert "começa a gostar" not in prompt


def test_deep_relationship_phase_changes_prompt_guidance(db):
    _dating_row(since=(NOW - timedelta(days=100)).isoformat())
    for index in range(8):
        romance.record_romantic_memory("rem", "42", "momento", f"Momento {index}",
            "Um momento importante do casal.", now=NOW - timedelta(days=20-index))
    row = romance.get_row("rem", "42")
    assert romance.relationship_phase(row, NOW) == "profundo"
    prompt = romance.build_prompt_block("rem", "42", "Ana")
    assert "A relação tem história" in prompt


def test_sister_opinion_needs_positive_relationship_events(db):
    _dating_row("ram")
    romance._update_sister_opinion("rem", "42")
    assert romance.get_row("rem", "42")["sister_opinion"] == "observando"
    romance.record_romantic_memory("ram", "42", "encontro", "Passeio juntos", "Tiveram um passeio bom.", now=NOW)
    romance.record_romantic_memory("ram", "42", "presente", "Um presente", "Ela recebeu um presente.", now=NOW + timedelta(days=1))
    romance._update_sister_opinion("rem", "42")
    assert romance.get_row("rem", "42")["sister_opinion"] == "aprovando"


def test_sister_becomes_concerned_when_relationship_has_unresolved_conflict(db):
    row = _dating_row("ram")
    row["happiness"] = 95
    row["conflict_reason"] = "um comentário recente a deixou magoada"
    romance.save_row(row)
    romance.record_romantic_memory("ram", "42", "encontro", "Passeio juntos", "Tiveram um passeio bom.", now=NOW)
    romance.record_romantic_memory("ram", "42", "presente", "Um presente", "Ela recebeu um presente.", now=NOW)
    romance._update_sister_opinion("rem", "42")
    assert romance.get_row("rem", "42")["sister_opinion"] == "preocupada"


def test_sister_is_notified_when_a_relationship_ends(db):
    _dating_row("ram")
    romance.end_relationship("ram", "42", "Ana", reason="tristeza", now=NOW)
    news = romance.get_romantic_memories("rem", "42", kind="noticia_termino_irma")
    assert news and "terminou com Ana" in news[0]["title"]
    assert romance.get_row("rem", "42")["sister_opinion"] == "preocupada"
    assert "terminou o relacionamento" in romance.build_prompt_block("rem", "42", "Ana")


def test_anniversary_message_is_written_as_a_personal_letter():
    rem = romance.anniversary_line("rem", "Ana", 1)
    ram = romance.anniversary_line("ram", "Ana", 2)
    assert "carta da Rem" in rem and "1 mês" in rem
    assert "carta que Ram" in ram and "2 meses" in ram


def test_reconciliation_sets_prompt_state(db):
    _dating_row()
    row = romance.get_row("rem", "42")
    row["conflict_reason"] = "um comentário recente a deixou magoada"
    romance.save_row(row)
    text = romance.start_reconciliation("rem", "42")
    assert "ouvir" in text.lower()
    assert romance.get_row("rem", "42")["reconciliation_pending"] is True


def test_apology_starts_reconciliation_without_erasing_the_hurt(db):
    row = _dating_row()
    row["conflict_reason"] = "um comentário recente a deixou magoada"
    romance.save_row(row)
    romance.capture_romantic_message("rem", "42", "Desculpa.", now=NOW)
    current = romance.get_row("rem", "42")
    assert current["reconciliation_pending"] is True
    assert current["conflict_reason"]
    assert "ainda sensível" in romance.build_prompt_block("rem", "42", "Ana")


def test_later_commitment_completes_reconciliation_gradually(db):
    row = _dating_row()
    row["conflict_reason"] = "um comentário recente a deixou magoada"
    row["reconciliation_pending"] = True
    romance.save_row(row)
    romance.capture_romantic_message(
        "rem", "42", "Prometo que não vou repetir e vou fazer diferente.", now=NOW)
    current = romance.get_row("rem", "42")
    assert current["conflict_reason"] == ""
    assert current["reconciliation_pending"] is False
    assert romance.get_romantic_memories("rem", "42", kind="reconciliacao")


def test_long_absence_gets_a_one_time_relationship_greeting(db):
    row = _dating_row()
    row["last_seen_at"] = _ago(days=10)
    romance.save_row(row)
    romance.register_interaction("rem", "42", "Ana", FRIEND, NOW)
    first = romance.build_prompt_block("rem", "42", "Ana")
    second = romance.build_prompt_block("rem", "42", "Ana")
    assert "sentiu sua falta" in first
    assert "sentiu sua falta" not in second


def test_unrelated_good_news_does_not_resolve_an_open_romantic_memory(db):
    _dating_row()
    romance.capture_romantic_message(
        "rem", "42", "Hoje perdi uma competição importante que tentei vencer por semanas.", now=NOW)
    romance.capture_romantic_message(
        "rem", "42", "Consegui preparar uma receita nova para o jantar.", now=NOW + timedelta(days=15))
    challenge = next(m for m in romance.get_romantic_memories("rem", "42", 30) if m["kind"] == "desafio")
    assert challenge["follow_up_status"] == "open"


def test_due_surprise_is_added_to_prompt_once_and_uses_variable_delay(db):
    row = _dating_row()
    row["next_surprise_at"] = _ago(days=1)
    romance.save_row(row)
    romance.register_interaction("rem", "42", "Ana", FRIEND, NOW, user_message="Oi, Rem!")
    updated = romance.get_row("rem", "42")
    assert updated["surprise_pending"] is True
    assert romance._parse(updated["next_surprise_at"]) > NOW
    assert "Prepare agora uma pequena surpresa" in romance.build_prompt_block("rem", "42", "Ana")


def test_sister_receives_separate_romantic_news(db):
    _seed_interest("ram", "42", 80)
    text, accepted = romance.request_dating("ram", "42", "Ana", FRIEND, NOW)
    assert accepted is True
    memories = romance.get_romantic_memories("rem", "42", kind="noticia_irma")
    assert memories and "Ram começou a namorar Ana" in memories[0]["title"]


def test_same_member_cannot_date_both_sisters(db):
    _seed_interest("rem", "42", 80)
    _, first = romance.request_dating("rem", "42", "Ana", FRIEND, NOW)
    _seed_interest("ram", "42", 80)
    response, second = romance.request_dating("ram", "42", "Ana", FRIEND, NOW)
    assert first is True and second is False
    assert "Rem já está" in response


def test_register_interaction_preserves_preferences_and_jokes_together(db):
    _dating_row()
    message = (
        "Eu gosto quando você se lembra das pequenas coisas. "
        "Lembra daquela vez que você queimou o jantar? Nossa piada interna!"
    )
    romance.register_interaction("rem", "42", "Ana", FRIEND, NOW, user_message=message)
    row = romance.get_row("rem", "42")
    assert row["preferences"]
    assert row["inside_jokes"]
    assert row["last_seen_at"] == NOW.isoformat()


def test_follow_up_event_can_be_resolved_in_a_later_conversation(db):
    _dating_row()
    romance.capture_romantic_message(
        "rem", "42", "Hoje perdi uma competição importante que tentei vencer por semanas.", now=NOW)
    romance.capture_romantic_message(
        "rem", "42", "Consegui vencer aquela competição depois de treinar bastante!", now=NOW + timedelta(days=15))
    memories = romance.get_romantic_memories("rem", "42", limit=20)
    challenge = next(m for m in memories if m["kind"] == "desafio")
    assert challenge["follow_up_status"] == "resolved"
    assert "Consegui vencer aquela competição" in challenge["resolution_context"]


def test_generic_follow_up_resolves_recently_recalled_challenge(db):
    _dating_row()
    romance.capture_romantic_message(
        "rem", "42", "Hoje perdi uma competição importante que tentei vencer por semanas.", now=NOW)
    prompt = romance.build_prompt_block("rem", "42", "Ana")
    assert "Lembrança romântica" in prompt
    romance.capture_romantic_message("rem", "42", "Consegui sim!", now=NOW + timedelta(hours=1))
    challenge = next(m for m in romance.get_romantic_memories("rem", "42", 30) if m["kind"] == "desafio")
    assert challenge["follow_up_status"] == "resolved"


def test_irrelevant_loss_is_not_captured_as_a_romantic_event(db):
    _dating_row()
    count = romance.capture_romantic_message(
        "rem", "42", "Perdi minha chave de casa hoje e fiquei procurando por toda parte.", now=NOW)
    assert count == 0
    assert not [m for m in db.tables.get("romance_memories", []) if m["character"] == "rem"]


def test_one_time_surprise_instruction_is_consumed_after_prompt(db):
    row = _dating_row()
    row["surprise_pending"] = True
    romance.save_row(row)
    first_prompt = romance.build_prompt_block("rem", "42", "Ana")
    second_prompt = romance.build_prompt_block("rem", "42", "Ana")
    assert "Prepare agora uma pequena surpresa" in first_prompt
    assert "Prepare agora uma pequena surpresa" not in second_prompt


def test_romantic_memory_cleanup_only_removes_selected_character(db):
    _dating_row("rem")
    _dating_row("ram")
    romance.record_romantic_memory("rem", "42", "momento", "Rem moment", "Memória Rem")
    romance.record_romantic_memory("ram", "42", "momento", "Ram moment", "Memória Ram")
    romance.clear_user_romance_data("rem", "42")
    assert romance.get_row("rem", "42")["status"] == "none"
    assert romance.get_row("ram", "42")["status"] == "dating"
    assert romance.get_romantic_memories("rem", "42") == []
    ram_memories = romance.get_romantic_memories("ram", "42")
    assert ram_memories
    assert not [item for item in ram_memories if item["kind"] == "noticia_irma"]


def test_romance_media_embeds_attach_all_four_images():
    import romance_media

    for char in ("rem", "ram"):
        for kind in ("encontro", "surpresa"):
            embed, file = romance_media.build_romance_embed(char, kind, "Cena especial")
            assert embed.image.url == f"attachment://{kind}_{char}.png"
            assert file is not None
            assert file.filename == f"{kind}_{char}.png"


def test_create_date_and_surprise_support_ai_and_fallback(db):
    _dating_row("rem")

    text_ai, ok = romance.create_date(
        "rem", "42", "Pietro",
        ai_generator=lambda *a, **kw: "Rem segurou sua mão sob as lanternas da vila.",
        return_status=True,
    )
    assert ok is True
    assert "lanternas da vila" in text_ai

    # Se a IA falhar, cai no fallback variado sem quebrar
    def broken_ai(*a, **kw):
        raise RuntimeError("offline")

    text_fb, ok_fb = romance.trigger_surprise(
        "rem", "42", user_name="Pietro", ai_generator=broken_ai, return_status=True
    )
    assert ok_fb is True
    assert "Rem" in text_fb


def test_spontaneous_initiatives_fire_when_due(db):
    now = datetime(2026, 12, 19, 20, 0, tzinfo=timezone.utc)
    past = (now - timedelta(hours=2)).isoformat()
    row = _dating_row("ram")
    row["habits"] = {"next_initiative_at": past}
    romance.save_row(row)

    initiatives = romance.spontaneous_initiatives("ram", now=now)
    assert len(initiatives) == 1
    assert initiatives[0]["kind"] in {"surprise", "date_invite", "gift"}
    assert initiatives[0]["text"]
    # Na sequência imediata, respeita o cooldown e não dispara de novo
    assert romance.spontaneous_initiatives("ram", now=now) == []


def test_echidna_romance_and_images_work(db):
    import romance_media

    for kind in ("encontro", "surpresa"):
        embed, file = romance_media.build_romance_embed("echidna", kind, "Cena especial")
        assert embed.image.url == f"attachment://{kind}_echidna.png"
        assert file is not None

    _seed_interest("echidna", "99", value=50)
    text, accepted = romance.request_dating("echidna", "99", "Pietro", FRIEND, NOW)
    assert accepted is True
    assert "experimento" in text.lower() or "interesse" in text.lower()


def test_excuse_absence_user_surprise_and_competition(db):
    _seed_interest("rem", "1", value=40)
    _seed_interest("rem", "2", value=25)
    comp_text, uids = romance.crush_competition_text("rem")
    assert "<@1>" in comp_text and "<@2>" in comp_text
    assert uids == ["1", "2"]

    ok, msg = romance.user_surprise("rem", "2", "Lucas", "flores azuis", now=NOW)
    assert ok is True
    assert romance.get_row("rem", "2")["interest"] == 27

    # Namorando: avisar ausência na própria conversa pausa penalidade
    romance.request_dating("rem", "1", "Pietro", FRIEND, NOW)
    romance.register_interaction(
        "rem", "1", "Pietro", FRIEND, NOW,
        user_message="vou ficar fora 3 dias porque vou viajar",
    )
    row = romance.get_row("rem", "1")
    assert row["habits"].get("excused_until")
    row["last_seen_at"] = (NOW - timedelta(days=2)).isoformat()
    changes, _ = romance.tick_row(row, FRIEND, NOW)
    assert changes["happiness"] == row["happiness"]

    # Competição espontânea aparece nas iniciativas da personagem
    romance._LAST_COMPETITION_AT.clear()
    _seed_interest("ram", "10", value=35)
    _seed_interest("ram", "11", value=25)
    inits = romance.spontaneous_initiatives("ram", now=NOW)
    comps = [i for i in inits if i["kind"] == "competition"]
    assert len(comps) == 1
    assert "<@10>" in comps[0]["text"] and "<@11>" in comps[0]["text"]
