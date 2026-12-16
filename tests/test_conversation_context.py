"""Testes do contexto de convivência: várias pessoas, emoções, assuntos e consequências."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import conversation_context as cc  # noqa: E402


# ---------------------------------------------------------------------
# Pessoas na conversa
# ---------------------------------------------------------------------

def _rows(*entries):
    """entries: (user_id, author_name, content)"""
    return [
        {"user_id": uid, "author_name": name, "role": "user", "content": content}
        for uid, name, content in entries
    ]


def test_two_people_are_treated_as_two():
    rows = _rows(
        ("1", "Pietro", "sabe que eu tenho um cachorro?"),
        ("2", "Ana", "oi gente"),
        ("1", "Pietro", "ele se chama Rex"),
    )
    text = cc.build_presence_context("rem", rows, "2", "Ana")
    assert "Pietro" in text
    assert "Ana" in text
    assert "MAIS DE UMA PESSOA" in text
    assert "Ana não é a mesma pessoa que Ana" not in text
    # O marcador de "quem falou agora" fica na Ana.
    linha_ana = next(line for line in text.splitlines() if line.startswith("- Ana"))
    assert "quem acabou de falar" in linha_ana


def test_single_person_does_not_invent_others():
    rows = _rows(("1", "Pietro", "oi"), ("1", "Pietro", "tudo bem?"))
    text = cc.build_presence_context("rem", rows, "1", "Pietro")
    assert "Só Pietro" in text
    assert "Não invente outras pessoas" in text


def test_silent_participant_is_named():
    rows = _rows(
        ("2", "Ana", "bom dia"),
        ("1", "Pietro", "a"),
        ("1", "Pietro", "b"),
        ("1", "Pietro", "c"),
        ("1", "Pietro", "d"),
    )
    text = cc.build_presence_context("rem", rows, "1", "Pietro")
    assert "Ana" in text
    assert "silêncio" in text


def test_empty_history_returns_empty():
    assert cc.build_presence_context("rem", [], "1", "Pietro") == ""


# ---------------------------------------------------------------------
# Sinais emocionais e assuntos
# ---------------------------------------------------------------------

def test_detects_apology():
    signal = cc.detect_emotional_signal("me desculpa de verdade, eu errei com você")
    assert signal["kind"] == "desculpa"
    assert signal["intensity"] >= 3


def test_detects_strong_offense():
    signal = cc.detect_emotional_signal("cala a boca sua idiota")
    assert signal["kind"] == "ofensa"


def test_neutral_message_has_no_signal():
    assert cc.detect_emotional_signal("oi, tudo bem?") is None
    assert cc.detect_emotional_signal("que dia bonito") is None


def test_detects_thread_opener():
    assert cc.detect_thread_opener("depois te conto o que aconteceu") is not None
    assert cc.detect_thread_opener("bom dia") is None


# ---------------------------------------------------------------------
# Blocos de contexto
# ---------------------------------------------------------------------

def test_emotional_block_lists_memories():
    memories = [
        {"kind": "desculpa", "intensity": 3, "summary": "pediu desculpas",
         "created_at": "2026-12-01T10:00:00+00:00"},
        {"kind": "afeto", "intensity": 4, "summary": "disse que gosta dela",
         "created_at": "2026-12-02T10:00:00+00:00"},
    ]
    text = cc.build_emotional_context("rem", memories)
    assert "MARCAS EMOCIONAIS" in text
    assert "desculpa" in text
    assert "afeto" in text
    assert "01/12" in text


def test_emotional_block_empty_when_no_memories():
    assert cc.build_emotional_context("rem", []) == ""


def test_consequences_include_stored_and_band():
    stored = [{"consequence": "parou de usar apelido com ele"}]
    hostile = {"trust_score": 20, "affinity_score": 30, "irritation_score": 60}
    text = cc.build_consequences_context("rem", stored, hostile)
    assert "parou de usar apelido com ele" in text
    assert "não confia" in text


def test_consequences_empty_for_neutral_relationship():
    neutral = {"trust_score": 50, "affinity_score": 50, "irritation_score": 0}
    assert cc.build_consequences_context("rem", [], neutral) == ""


def test_threads_block_lists_open_topics():
    threads = [{"topic": "depois te conto o que aconteceu", "detail": "viagem",
                "last_touched_at": "2026-12-10T10:00:00+00:00"}]
    text = cc.build_threads_context("rem", threads)
    assert "ASSUNTOS EM ANDAMENTO" in text
    assert "viagem" in text


def test_combined_context_skips_empty_blocks():
    text = cc.build_conversation_context(
        "rem", "1", "Pietro", [], relationship=None, memories=None,
        threads=None, consequences=None,
    )
    assert text == ""
