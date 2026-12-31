"""Testes das interações divertidas: diário, humor, ranking, linha do tempo etc."""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import interactions as it  # noqa: E402


# ---------------------------------------------------------------------
# Humor
# ---------------------------------------------------------------------

def test_mood_report_shows_activity():
    text = it.mood_report("rem", {"activity": "Preparando o chá",
                                  "local_time": "2026-12-16 18:00 -03",
                                  "mood_instruction": "Está tranquila."})
    assert "Preparando o chá" in text
    assert "Rem" in text


# ---------------------------------------------------------------------
# Relação pública
# ---------------------------------------------------------------------

def test_public_relationship_hides_numbers():
    text = it.relationship_public(
        "rem", {"trust_score": 91, "affinity_score": 88,
                "irritation_score": 3, "interaction_count": 40},
        "close", "Ana",
    )
    assert "muito próximas" in text
    assert "91" not in text
    assert "88" not in text
    assert "40" in text  # contagem de conversas é pública


def test_public_relationship_bands():
    for band, word in (("hostile", "hostis"), ("strained", "desgastadas"),
                       ("neutral", "neutras"), ("friendly", "próximas"),
                       ("close", "muito próximas")):
        assert word in it.relationship_public("ram", {}, band, "Lucas")


# ---------------------------------------------------------------------
# Consequências e assuntos
# ---------------------------------------------------------------------

def test_consequences_report_lists_items():
    text = it.consequences_report("rem", [{"consequence": "não confia fácil"}])
    assert "não confia fácil" in text


def test_consequences_empty_state():
    assert "não guarda nada" in it.consequences_report("ram", [])


def test_threads_report_lists_topics():
    text = it.threads_report("rem", [{"topic": "a viagem", "created_at": "2026-12-01"}])
    assert "a viagem" in text
    assert "2026-12-01" in text


def test_threads_empty_state():
    assert "nenhum assunto" in it.threads_report("ram", [])


# ---------------------------------------------------------------------
# Linha do tempo
# ---------------------------------------------------------------------

def test_timeline_orders_newest_first():
    text = it.timeline_report(
        "rem",
        [{"created_at": "2026-12-01T10:00:00Z", "kind": "alegria", "summary": "riu"}],
        [{"created_at": "2026-12-10T10:00:00Z", "consequence": "confia mais"}],
        [{"created_at": "2026-12-05T10:00:00Z", "topic": "o livro"}],
    )
    lines = text.splitlines()
    assert "2026-12-10" in lines[1]
    assert "2026-12-05" in lines[2]
    assert "2026-12-01" in lines[3]


def test_timeline_empty_state():
    assert "ainda não tem uma história" in it.timeline_report("ram", [], [], [])


def test_timeline_respects_limit():
    memories = [{"created_at": f"2026-12-{day:02d}T10:00:00Z", "kind": "x",
                 "summary": f"evento {day}"} for day in range(1, 21)]
    text = it.timeline_report("rem", memories, [], [], limit=5)
    assert len(text.splitlines()) == 6  # título + 5 eventos


# ---------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------

def test_ranking_uses_medals():
    rows = [{"display_name": "Pietro", "interaction_count": 120},
            {"display_name": "Ana", "interaction_count": 80},
            {"display_name": "Lucas", "interaction_count": 5}]
    text = it.ranking_report("rem", rows)
    assert "🥇" in text and "Pietro" in text
    assert "🥈" in text and "Ana" in text
    assert "🥉" in text


def test_ranking_skips_zero_interactions():
    rows = [{"display_name": "Zé", "interaction_count": 0}]
    assert "ainda não conversou" in it.ranking_report("ram", rows)


def test_affinity_ranking_orders_by_affinity_and_uses_medals():
    rows = [
        {"display_name": "Ana", "interaction_count": 50, "affinity_score": 72, "trust_score": 60},
        {"display_name": "Pietro", "interaction_count": 20, "affinity_score": 94, "trust_score": 80},
        {"display_name": "Lucas", "interaction_count": 10, "affinity_score": 61, "trust_score": 55},
    ]
    text = it.affinity_ranking_report("echidna", rows)
    assert "Ranking de afinidade com a Echidna" in text
    assert text.index("Pietro") < text.index("Ana") < text.index("Lucas")
    assert "🥇 Pietro — afinidade 94/100" in text
    assert "🥈 Ana — afinidade 72/100" in text
    assert "🥉 Lucas — afinidade 61/100" in text


def test_affinity_ranking_skips_zero_interactions():
    rows = [{"display_name": "Zé", "interaction_count": 0, "affinity_score": 50}]
    assert "não criou afinidade" in it.affinity_ranking_report("rem", rows)


def test_affinity_ranking_includes_low_and_negative_scores():
    rows = [
        {"display_name": "Pietro", "interaction_count": 10, "affinity_score": 80, "trust_score": 70},
        {"display_name": "Vilao", "interaction_count": 2, "affinity_score": -5, "trust_score": 10},
        {"display_name": "Zero", "interaction_count": 0, "affinity_score": 12, "trust_score": 30},
    ]
    text = it.affinity_ranking_report("echidna", rows)
    assert "Vilao — afinidade -5/100" in text
    assert "Zero — afinidade 12/100" in text
    assert text.index("Pietro") < text.index("Zero") < text.index("Vilao")


# ---------------------------------------------------------------------
# Aniversário
# ---------------------------------------------------------------------

def test_parse_birthday_accepts_day_month():
    assert it.parse_birthday("25/12") == (12, 25)
    assert it.parse_birthday("01/01/2000") == (1, 1)
    assert it.parse_birthday("25-12") == (12, 25)


def test_parse_birthday_rejects_garbage():
    assert it.parse_birthday("") is None
    assert it.parse_birthday("32/13") is None
    assert it.parse_birthday("abc") is None


def test_days_until_birthday_counts_forward():
    today = date(2026, 12, 16)
    assert it.days_until_birthday(12, 20, today) == 4


def test_days_until_birthday_wraps_year():
    today = date(2026, 12, 30)
    assert it.days_until_birthday(1, 2, today) == 3


def test_days_until_birthday_today():
    today = date(2026, 12, 16)
    assert it.days_until_birthday(12, 16, today) == 0


def test_birthday_report_without_data():
    assert "não sabe" in it.birthday_report("rem", None, None)


def test_birthday_report_today():
    today = date(2026, 12, 16)
    assert "Hoje é o seu aniversário" in it.birthday_report("rem", 12, 16, today)


def test_birthdays_today_filters():
    today = date(2026, 12, 16)
    rows = [{"user_id": "1", "birthday_month": 12, "birthday_day": 16},
            {"user_id": "2", "birthday_month": 12, "birthday_day": 17},
            {"user_id": "3", "birthday_month": None, "birthday_day": None}]
    assert [row["user_id"] for row in it.birthdays_today(rows, today)] == ["1"]


# ---------------------------------------------------------------------
# Presentes
# ---------------------------------------------------------------------

def test_gift_reactions_differ_by_character():
    rem = it.gift_reaction("rem", "livro")
    ram = it.gift_reaction("ram", "livro")
    bea = it.gift_reaction("beatrice", "livro")
    assert "livro" in rem and "livro" in ram and "livro" in bea
    assert len({rem, ram, bea}) == 3


def test_gift_without_item_still_works():
    assert "alguma coisa" in it.gift_reaction("rem", "")


# ---------------------------------------------------------------------
# Freio dos comandos de IA
# ---------------------------------------------------------------------

def test_cooldown_blocks_immediately_after_use():
    now = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
    remaining = it.cooldown_remaining("carta", now - timedelta(seconds=10), now)
    assert remaining > 1700


def test_cooldown_expires():
    now = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
    assert it.cooldown_remaining("carta", now - timedelta(seconds=1900), now) == 0


def test_every_witch_has_a_cooldown():
    """Sem freio, dava para spammar /satella e gastar a cota de IA."""
    import echidna_lore
    for bruxa in echidna_lore.WITCH_ORDER:
        assert it.COOLDOWN_SECONDS.get(f"conselho_{bruxa}"), bruxa
    assert it.COOLDOWN_SECONDS.get("conselho"), "falta o freio geral do conselho"


def test_cooldown_unknown_command_is_free():
    assert it.cooldown_remaining("diario", datetime.now(timezone.utc)) == 0


def test_cooldown_without_record_is_free():
    assert it.cooldown_remaining("aposta", None) == 0


# ---------------------------------------------------------------------------
# Aniversário guardado e relação pública consultável
# ---------------------------------------------------------------------------

def test_birthday_saved_mentions_the_user():
    text = it.birthday_saved("rem", 8, 16, "<@123>")
    assert "<@123>" in text
    assert "16/08" in text
    assert "Rem" in text


def test_birthday_saved_without_mention():
    text = it.birthday_saved("ram", 12, 25)
    assert "25/12" in text
    assert "<@" not in text


def test_relationship_public_shows_viewer_only_when_asked():
    base = it.relationship_public("rem", {"interaction_count": 3}, "neutras", "Lucas")
    assert "Consultado por" not in base
    assert "/" not in base  # nunca mostra números
    seen = it.relationship_public(
        "rem", {"interaction_count": 3}, "neutras", "Lucas", "Pietro"
    )
    assert "Consultado por Pietro" in seen


# ---------------------------------------------------------------------------
# /fofoca
# ---------------------------------------------------------------------------

def test_gossip_never_exposes_numbers():
    for band in ("close", "friendly", "neutral", "strained", "hostile"):
        text = it.gossip_report(
            "rem", "Alexandre", {"interaction_count": 12}, band,
            [{"summary": "Gosta de café"}],
        )
        assert "12" in text or "conversa" in text
        assert "trust" not in text.lower()
        assert "afinidade" not in text.lower()
        assert "irritação" not in text.lower()


def test_gossip_softens_hostile():
    text = it.gossip_report("rem", "Alexandre", {}, "hostile", [])
    assert "prefiro não falar" in text
    assert "odeio" not in text.lower()


def test_gossip_uses_character_voice():
    rem = it.gossip_report("rem", "Ana", {}, "close", [])
    ram = it.gossip_report("ram", "Ana", {}, "close", [])
    assert rem != ram
    assert "insuportável" in ram


def test_gossip_lists_memory():
    text = it.gossip_report("rem", "Ana", {}, "neutral", [{"summary": "Trabalha de madrugada"}])
    assert "Trabalha de madrugada" in text
