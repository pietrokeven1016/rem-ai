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


def test_each_character_has_personalized_greeting_with_real_discord_mention():
    expected_fragments = {
        "rem": "Sabe... fico muito feliz por ter você comigo.",
        "ram": "Ram não costuma admitir essas coisas",
        "echidna": "conhecer melhor você foi uma das experiências",
        "shaula": "Ter você por perto em mais um ano!",
    }
    for character, fragment in expected_fragments.items():
        mention, greeting = new_year_events.compose_greeting(
            character, "123456789012345678"
        )
        assert mention == "<@123456789012345678>"
        assert greeting.count(mention) == 1
        assert greeting.startswith("Feliz Ano Novo")
        assert fragment in greeting
        assert "Mestre" not in greeting
        assert "Barusu" not in greeting


def test_invalid_or_missing_user_id_does_not_create_fake_mention():
    for invalid_id in (None, "", "@alguem", "abc123"):
        mention, greeting = new_year_events.compose_greeting("rem", invalid_id)
        assert mention is None
        assert greeting == ""


def test_each_character_uses_the_exact_prepared_romance_image_name(tmp_path):
    expected = {
        "rem": "rem_ano_novo.png",
        "ram": "ram_ano_novo.png",
        "echidna": "echidna_ano_novo.png",
        "shaula": "shaula_ano_novo.png",
    }
    for character, filename in expected.items():
        path = new_year_events.image_path_for(character, tmp_path)
        assert path == tmp_path / filename
        assert path.name == filename


def test_unknown_character_is_rejected_for_greeting_and_image():
    import pytest
    with pytest.raises(ValueError):
        new_year_events.compose_greeting("unknown", "123456789012345678")
    with pytest.raises(ValueError):
        new_year_events.image_path_for("unknown")


def test_asset_preflight_reports_only_real_files(tmp_path):
    (tmp_path / "rem_ano_novo.png").write_bytes(b"rem")
    (tmp_path / "ram_ano_novo.png").write_bytes(b"ram")
    result = new_year_events.validate_image_assets(tmp_path)
    assert result == {
        "rem": True,
        "ram": True,
        "echidna": False,
        "shaula": False,
    }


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


def test_send_uses_real_ping_and_attaches_the_exact_character_image(tmp_path, monkeypatch):
    import asyncio
    import sys
    import types

    selected_user = "123456789012345678"
    image_name = "ram_ano_novo.png"
    image_path = tmp_path / image_name
    image_path.write_bytes(b"fake-image-bytes-for-test")

    sent_payload = {}
    delivery_updates = []

    class FakeEmbed:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.image_url = None
            self.footer = None

        def set_image(self, *, url):
            self.image_url = url

        def set_footer(self, *, text):
            self.footer = text

    class FakeFile:
        def __init__(self, path, *, filename):
            self.path = path
            self.filename = filename
            self.closed = False

        def close(self):
            self.closed = True

    class FakeObject:
        def __init__(self, *, id):
            self.id = id

    class FakeAllowedMentions:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    fake_discord = types.SimpleNamespace(
        Embed=FakeEmbed,
        File=FakeFile,
        Object=FakeObject,
        AllowedMentions=FakeAllowedMentions,
        Color=types.SimpleNamespace(blurple=lambda: "purple"),
    )
    fake_romance = types.SimpleNamespace(
        get_top_romantic_interest=lambda character: {"user_id": selected_user, "interest": 88}
    )
    monkeypatch.setitem(sys.modules, "discord", fake_discord)
    monkeypatch.setitem(sys.modules, "romance", fake_romance)
    monkeypatch.setattr(new_year_events, "_get_delivery", lambda character: None)
    monkeypatch.setattr(
        new_year_events, "_set_delivery",
        lambda character, status, **kwargs: delivery_updates.append((character, status, kwargs)),
    )
    new_year_events._LOCAL_DELIVERED.discard("ram")

    class FakeChannel:
        async def send(self, **kwargs):
            sent_payload.update(kwargs)
            return types.SimpleNamespace(id=987654321)

    channel = FakeChannel()
    client = types.SimpleNamespace(
        is_ready=lambda: True,
        get_channel=lambda channel_id: channel,
        user=types.SimpleNamespace(id=555),
    )

    assert asyncio.run(
        new_year_events._send_character("ram", client, asset_directory=tmp_path)
    ) is True

    assert sent_payload["content"].startswith(f"Feliz Ano Novo, <@{selected_user}>.")
    assert "Barusu" not in sent_payload["content"]
    assert sent_payload["file"].filename == image_name
    assert sent_payload["embed"].image_url == f"attachment://{image_name}"
    allowed = sent_payload["allowed_mentions"]
    assert [user.id for user in allowed.users] == [int(selected_user)]
    assert allowed.roles is False and allowed.everyone is False
    assert any(status == "sent" for _, status, _ in delivery_updates)
    new_year_events._LOCAL_DELIVERED.discard("ram")


def test_send_does_not_publish_incomplete_greeting_when_image_is_missing(tmp_path, monkeypatch):
    import asyncio
    import sys
    import types

    monkeypatch.setitem(
        sys.modules, "discord",
        types.SimpleNamespace(),
    )
    monkeypatch.setitem(
        sys.modules, "romance",
        types.SimpleNamespace(
            get_top_romantic_interest=lambda character: {"user_id": "123456789012345678", "interest": 70}
        ),
    )
    monkeypatch.setattr(new_year_events, "_get_delivery", lambda character: None)

    class FakeChannel:
        sent = False

        async def send(self, **kwargs):
            self.sent = True

    channel = FakeChannel()
    client = types.SimpleNamespace(
        is_ready=lambda: True,
        get_channel=lambda channel_id: channel,
        user=types.SimpleNamespace(id=555),
    )

    result = asyncio.run(
        new_year_events._send_character("echidna", client, asset_directory=tmp_path)
    )
    assert result is False
    assert channel.sent is False
