"""Testes das correções de parsing, nome do autor, reply da Echidna e afinidade."""
import ast
from pathlib import Path
from types import SimpleNamespace

import bot_echidna
import conversation_context
import relationship_engine


def _load_parse_helpers():
    """Carrega parse_character_response e strip_character_label sem importar main.py."""
    import re
    import json

    main_path = Path(__file__).resolve().parents[1] / "main.py"
    source = main_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    ns = {"re": re, "json": json}
    for name in ("strip_character_label", "normalize_sticker_decision", "parse_character_response"):
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(main_path), "exec"), ns)
    return ns["parse_character_response"]


def test_parse_character_response_handles_loose_format_and_outer_quotes():
    parse = _load_parse_helpers()

    msg, sticker = parse(
        'message: "Vamos começar a cozinhar! Rem está à disposição para ajudar." use_sticker: false',
        person_name="MGL",
        character_name="Rem",
    )
    assert msg == "Vamos começar a cozinhar! Rem está à disposição para ajudar."
    assert sticker is False

    msg2, sticker2 = parse(
        'message: "Você está bem?" use_sticker: true',
        person_name="Pietro",
        character_name="Rem",
    )
    assert msg2 == "Você está bem?"
    assert sticker2 is True

    msg3, sticker3 = parse('"Você está bem, Pietro?"', person_name="Pietro", character_name="Rem")
    assert msg3 == "Você está bem, Pietro?"
    assert sticker3 is False


def test_echidna_ignores_reply_to_other_member():
    bot_user = SimpleNamespace(id=999)
    other_user = SimpleNamespace(id=123)
    ctx = {"echidna_bot": SimpleNamespace(user=bot_user)}

    msg_reply_other = SimpleNamespace(
        content="oi tudo bem?",
        mentions=[],
        reference=SimpleNamespace(resolved=SimpleNamespace(author=other_user), message_id=1),
    )
    addressed, reason = bot_echidna._is_addressed(msg_reply_other, ctx)
    assert addressed is False
    assert "resposta" in reason

    msg_reply_echidna = SimpleNamespace(
        content="oi!",
        mentions=[],
        reference=SimpleNamespace(resolved=SimpleNamespace(author=bot_user), message_id=2),
    )
    addressed2, _ = bot_echidna._is_addressed(msg_reply_echidna, ctx)
    assert addressed2 is True


def test_echidna_labels_are_not_mistaken_for_ram():
    assert relationship_engine._has_vocative("Echidna, oi", "echidna") is True
    assert relationship_engine._sister_target("echidna", "sua irmã é chata") is False

    text = conversation_context.build_emotional_context(
        "echidna", [{"kind": "afeto", "intensity": 3, "summary": "Boa conversa", "created_at": "2026-12-30T12:00:00Z"}]
    )
    assert "Echidna" in text
    assert "Ram" not in text
    assert "Echidna" in conversation_context.build_consequences_context(
        "echidna", [], {"trust_score": 30, "affinity_score": 30, "irritation_score": 50}
    )
    assert "Echidna" in conversation_context.build_threads_context(
        "echidna", [{"topic": "experimento", "detail": "chá"}]
    )


def test_main_prompts_include_current_speaker_name():
    main_path = Path(__file__).resolve().parents[1] / "main.py"
    source = main_path.read_text(encoding="utf-8")
    assert source.count("AUTOR DESTA MENSAGEM ATUAL:") == 3
    assert "_apply_convivial_affinity_gain" in source
