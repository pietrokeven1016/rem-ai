"""Testes das melhorias do roadmap: decaimento, ausência, grupo, cache, teto, repetição."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import conversation_context as cc  # noqa: E402
import context_cache  # noqa: E402
import relationship_engine as re_engine  # noqa: E402
from character_voice import detect_repetition  # noqa: E402


# ---------------------------------------------------------------------
# Decaimento de irritação
# ---------------------------------------------------------------------

def test_irritation_decays_one_point_per_day():
    assert re_engine.decay_irritation({"irritation_score": 20}, 3) == 3


def test_irritation_decay_is_capped_at_ten():
    assert re_engine.decay_irritation({"irritation_score": 40}, 30) == 10


def test_no_decay_without_time_passing():
    assert re_engine.decay_irritation({"irritation_score": 20}, 0.2) == 0
    assert re_engine.decay_irritation({"irritation_score": 20}, None) == 0


def test_no_decay_when_already_calm():
    assert re_engine.decay_irritation({"irritation_score": 0}, 30) == 0


def test_decay_never_goes_below_zero():
    assert re_engine.decay_irritation({"irritation_score": 2}, 30) == 2


# ---------------------------------------------------------------------
# Faixa e consequência
# ---------------------------------------------------------------------

def test_band_is_public():
    assert re_engine.relationship_band(
        {"trust_score": 20, "affinity_score": 30, "irritation_score": 60}) == "hostile"
    assert re_engine.relationship_band(
        {"trust_score": 80, "affinity_score": 80, "irritation_score": 0}) == "close"


def test_consequence_only_on_worsening():
    assert cc.consequence_from_band_change("rem", "friendly", "strained")
    assert cc.consequence_from_band_change("rem", "strained", "hostile")
    assert cc.consequence_from_band_change("rem", "strained", "friendly") is None
    assert cc.consequence_from_band_change("rem", "close", "close") is None


def test_consequence_mentions_reason():
    text = cc.consequence_from_band_change("rem", "friendly", "strained", event="ofensa")
    assert "motivo: ofensa" in text


# ---------------------------------------------------------------------
# Encerramento de assunto
# ---------------------------------------------------------------------

def test_detects_thread_closer():
    assert cc.detect_thread_closer("ja resolvi, obrigado")
    assert cc.detect_thread_closer("deu certo!")
    assert not cc.detect_thread_closer("bom dia, tudo bem?")


# ---------------------------------------------------------------------
# Ausência
# ---------------------------------------------------------------------

def test_return_context_after_a_week():
    text = cc.build_return_context("rem", {"trust_score": 50}, 23)
    assert "23 dias" in text
    assert "não falava" in text


def test_no_return_context_for_recent_talk():
    assert cc.build_return_context("rem", {}, 3) == ""


def test_return_context_warns_on_strained_relationship():
    text = cc.build_return_context(
        "rem", {"trust_score": 30, "affinity_score": 30, "irritation_score": 20}, 40)
    assert "desgastada" in text


# ---------------------------------------------------------------------
# Grupo do canal
# ---------------------------------------------------------------------

def test_channel_group_lists_recurring_people():
    members = [
        {"user_id": "2", "user_name": "Ana", "message_count": 40},
        {"user_id": "3", "user_name": "Lucas", "message_count": 12},
    ]
    text = cc.build_channel_group_context("rem", members, "1")
    assert "Ana" in text and "Lucas" in text
    assert "grupo recorrente" in text


def test_channel_group_needs_at_least_two_others():
    members = [{"user_id": "2", "user_name": "Ana", "message_count": 40}]
    assert cc.build_channel_group_context("rem", members, "1") == ""


def test_channel_group_skips_current_person():
    members = [
        {"user_id": "1", "user_name": "Pietro", "message_count": 99},
        {"user_id": "2", "user_name": "Ana", "message_count": 40},
        {"user_id": "3", "user_name": "Lucas", "message_count": 12},
    ]
    text = cc.build_channel_group_context("rem", members, "1")
    assert "Pietro" not in text


# ---------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------

def test_cache_returns_stored_value():
    cache = context_cache.ContextCache(ttl=60)
    cache.set("rem", "1", "42", "valor")
    assert cache.get("rem", "1", "42") == "valor"


def test_cache_expires():
    agora = [0.0]
    cache = context_cache.ContextCache(ttl=10, clock=lambda: agora[0])
    cache.set("rem", "1", "42", "valor")
    agora[0] = 11.0
    assert cache.get("rem", "1", "42") is None


def test_cache_invalidate_user_clears_all_channels():
    cache = context_cache.ContextCache(ttl=60)
    cache.set("rem", "1", "42", "a")
    cache.set("ram", "1", "99", "b")
    cache.set("rem", "2", "42", "c")
    cache.invalidate_user("1")
    assert cache.get("rem", "1", "42") is None
    assert cache.get("ram", "1", "99") is None
    assert cache.get("rem", "2", "42") == "c"


def test_cache_stats():
    cache = context_cache.ContextCache(ttl=60)
    cache.set("rem", "1", "42", "a")
    cache.get("rem", "1", "42")
    cache.get("rem", "9", "42")
    stats = cache.stats()
    assert stats["hits"] == 1 and stats["misses"] == 1


# ---------------------------------------------------------------------
# Repetição de bordão
# ---------------------------------------------------------------------

def test_detects_repeated_opener():
    answers = [
        "Claro, eu acho que sim.",
        "Claro, eu acho que não.",
        "Claro, eu acho que talvez.",
    ]
    assert detect_repetition(answers) is not None


def test_no_repetition_with_varied_openers():
    answers = ["Bom dia!", "Que dia estranho.", "Hmph."]
    assert detect_repetition(answers) is None


def test_repetition_needs_three_answers():
    assert detect_repetition(["Claro que sim.", "Claro que não."]) is None
