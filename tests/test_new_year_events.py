from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import new_year_events
import romance


def test_new_year_target_is_midnight_sao_paulo():
    local = new_year_events.TARGET_AT
    assert local.year == 2027
    assert local.month == 1 and local.day == 1
    assert local.hour == 0 and local.minute == 0
    assert local.tzinfo == ZoneInfo("America/Sao_Paulo")
    assert local.astimezone(timezone.utc).hour == 3


def test_seconds_until_target_is_zero_after_midnight():
    after = datetime(2027, 1, 1, 0, 1, tzinfo=ZoneInfo("America/Sao_Paulo"))
    assert new_year_events.seconds_until_target(after) == 0


def test_delivery_window_allows_six_hour_restart_recovery_only():
    at_target = new_year_events.TARGET_AT
    assert new_year_events.is_within_delivery_window(at_target)
    assert new_year_events.is_within_delivery_window(
        at_target.replace(hour=5, minute=59)
    )
    assert not new_year_events.is_within_delivery_window(
        at_target.replace(hour=6, minute=1)
    )
    assert not new_year_events.is_within_delivery_window(
        datetime(2026, 12, 31, 23, 59, tzinfo=at_target.tzinfo)
    )


def test_each_character_has_a_greeting_and_only_selected_user_is_mentioned():
    for character in ("rem", "ram", "echidna", "shaula"):
        mention, greeting = new_year_events.compose_greeting(character, "123456789012345678")
        assert mention == "<@123456789012345678>"
        assert "Ano Novo" in greeting
        no_mention, _ = new_year_events.compose_greeting(character, None)
        assert no_mention is None


def test_top_romantic_interest_chooses_highest_active_not_ended():
    rows = [
        {"user_id": "100", "interest": 83, "status": "none", "updated_at": "2026-12-30"},
        {"user_id": "101", "interest": 94, "status": "ended", "updated_at": "2026-12-31"},
        {"user_id": "102", "interest": 91, "status": "dating", "updated_at": "2026-12-28"},
        {"user_id": "103", "interest": 0, "status": "none"},
    ]
    selected = romance.choose_top_interest(rows)
    assert selected["user_id"] == "102"
    assert selected["interest"] == 91


def test_top_romantic_interest_returns_none_when_no_positive_active_rows():
    assert romance.choose_top_interest([
        {"user_id": "100", "interest": 0, "status": "none"},
        {"user_id": "101", "interest": 80, "status": "ended"},
        {"user_id": "bad-id", "interest": 99, "status": "dating"},
    ]) is None


def test_carta_is_not_removed_from_common_character_callbacks():
    source = __import__("pathlib").Path(__file__).resolve().parents[1].joinpath("slash_commands.py").read_text(encoding="utf-8")
    removed_block = source[source.index('for removed in (', source.index('async def carta(')):]
    removed_block = removed_block[:removed_block.index('):')]
    assert '"carta"' not in removed_block
    assert 'async def carta(interaction: discord.Interaction, tema: str = "")' in source
