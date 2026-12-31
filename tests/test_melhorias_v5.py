"""Testes das melhorias: familiaridade, acontecimentos offline, boas-vindas,
álbum visual, roteamento inteligente de modelos e orçamento por funcionalidade.
"""
from datetime import date

import ai_router
import feature_budget
import offscreen_events
import presence_mood
import relationship_engine
import romance_media
import welcome_events


def test_familiarity_style_changes_between_close_and_neutral():
    close = relationship_engine.familiarity_style(
        "rem", {"trust_score": 85, "affinity_score": 90, "irritation_score": 0}
    )
    neutral = relationship_engine.familiarity_style(
        "rem", {"trust_score": 50, "affinity_score": 50, "irritation_score": 0}
    )
    assert close != neutral
    assert "brincadeiras" in close
    assert "educada" in neutral

    prompt = relationship_engine.describe_relationship(
        "ram", {"trust_score": 85, "affinity_score": 90, "irritation_score": 0}
    )
    assert "Adaptação por familiaridade:" in prompt


def test_offscreen_events_feed_presence_prompt():
    day = date(2026, 12, 19)
    rem_ev = offscreen_events.daily_event("rem", day)
    ram_ev = offscreen_events.daily_event("ram", day)
    assert rem_ev and ram_ev
    assert rem_ev != ram_ev
    # Determinístico no mesmo dia
    assert offscreen_events.daily_event("rem", day) == rem_ev
    line = presence_mood.mood_prompt_line("rem")
    assert "Acontecimento de hoje fora da conversa:" in line


def test_welcome_events_have_images_and_distinct_lines():
    rem_path = welcome_events.welcome_image_path("rem")
    ram_path = welcome_events.welcome_image_path("ram")
    assert rem_path is not None and rem_path.name == "boas_vindas_rem.png"
    assert ram_path is not None and ram_path.name == "boas_vindas_ram.png"

    rem_text, ram_text = welcome_events.pick_welcome_pair("<@123>")
    assert "<@123>" in rem_text and "<@123>" in ram_text
    assert rem_text != ram_text

    embed, file = welcome_events.build_welcome_embed("rem", "Pietro", rem_text)
    assert embed.image.url == "attachment://boas_vindas_rem.png"
    assert file is not None


def test_album_visual_cards_build_embeds_with_dates_and_images():
    memories = [
        {"kind": "primeiro_encontro", "title": "Primeiro encontro", "context": "Passeio à noite.", "created_at": "2026-12-19T20:00:00Z"},
        {"kind": "surpresa", "title": "Surpresa de inverno", "context": "Chá quente.", "occurred_at": "2026-12-18T18:00:00Z"},
        {"kind": "apelido", "title": "Apelido do casal", "context": "Estrela", "created_at": "2026-12-17T12:00:00Z"},
    ]
    embeds, files = romance_media.build_album_cards("rem", memories)
    assert len(embeds) == 3
    assert embeds[0].description == "Passeio à noite."
    assert embeds[1].description == "Chá quente."
    assert "19/12/2026" in embeds[0].footer.text
    assert "18/12/2026" in embeds[1].footer.text
    assert embeds[0].image.url == "attachment://encontro_rem.png"
    assert embeds[1].image.url == "attachment://surpresa_rem.png"
    assert len(files) == 2

    # Todas as imagens de /beijar e /abracar existem para as 3 bots
    for char in ("rem", "ram", "echidna"):
        for action in ("beijar", "abracar"):
            embed, file = romance_media.build_romance_embed(char, action, "Momento especial")
            assert file is not None
            assert embed.image.url == f"attachment://{action}_{char}.png"


def test_ai_router_classifies_simple_and_complex():
    assert ai_router.classify_task_difficulty("", "oi tudo bem?") == "simple"
    assert ai_router.classify_task_difficulty("", "Explique a lore completa da Echidna e compare com a Rem.") == "complex"
    assert ai_router.classify_task_difficulty("", "Qual a história por trás da mansão?", feature="stories") == "complex"
    assert ai_router.provider_order_for("simple")[0] == "Groq"
    assert ai_router.provider_order_for("complex")[0] == "Gemini"
    assert "NVIDIA" in ai_router.provider_order_for("normal")


def test_feature_budget_does_not_block_daily_calls(monkeypatch):
    feature_budget.reset_all()
    # Variáveis antigas devem ser ignoradas: não há teto diário interno.
    monkeypatch.setenv("BUDGET_ROMANCE_DAILY", "2")
    monkeypatch.setenv("BUDGET_CONVERSATIONS_DAILY", "5")
    try:
        for _ in range(600):
            assert feature_budget.consume("conversations", today="2026-12-19") is True
        for _ in range(20):
            assert feature_budget.consume("romance", today="2026-12-19") is True
        assert feature_budget.can_consume("romance", today="2026-12-19") is True
        assert feature_budget.remaining("conversations", today="2026-12-19") is None
        status = feature_budget.snapshot(today="2026-12-19")
        assert status["conversations"]["used"] == 600
        assert status["conversations"]["limit"] is None
        assert status["conversations"]["remaining"] is None
    finally:
        feature_budget.reset_all()
