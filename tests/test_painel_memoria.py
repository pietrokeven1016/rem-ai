"""Testes do painel de memórias: nome e foto do membro em vez do ID cru."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import discord  # noqa: E402

import admin_memory_panel as panel  # noqa: E402


class FakeAvatar:
    url = "https://cdn.discordapp.com/avatars/1/abc.png"


class FakeUser:
    def __init__(self, uid=928304614594449459, name="Pietro", with_avatar=True):
        self.id = uid
        self.display_name = name
        self.name = name
        self.display_avatar = FakeAvatar() if with_avatar else None
        self.avatar = FakeAvatar() if with_avatar else None


def test_user_display_shows_name_and_id():
    text = panel._user_display(FakeUser(), "928304614594449459")
    assert "Pietro" in text
    assert "928304614594449459" in text


def test_user_display_falls_back_to_id_without_user():
    text = panel._user_display(None, "928304614594449459")
    assert text == "`928304614594449459`"


def test_user_display_uses_name_when_display_name_missing():
    class NoDisplay(FakeUser):
        display_name = None
    text = panel._user_display(NoDisplay(name="pietro_user"), "1")
    assert "pietro_user" in text


def test_panel_embed_shows_name_and_avatar():
    embed = panel._panel_embed("rem", "928304614594449459", FakeUser())
    target_field = next(f for f in embed.fields if f.name == "Usuário-alvo")
    assert "Pietro" in target_field.value
    assert embed.thumbnail.url == FakeAvatar.url


def test_panel_embed_without_user_keeps_id():
    embed = panel._panel_embed("rem", "928304614594449459", None)
    target_field = next(f for f in embed.fields if f.name == "Usuário-alvo")
    assert "928304614594449459" in target_field.value
    assert embed.thumbnail.url is None


def test_memory_list_embed_shows_name_and_avatar():
    embed = panel._memory_list_embed("rem", "1", [], FakeUser(1, "Ana"))
    assert "Ana" in embed.description
    assert embed.thumbnail.url == FakeAvatar.url


def test_memory_list_embed_survives_user_without_avatar():
    embed = panel._memory_list_embed("rem", "1", [], FakeUser(1, "Ana", with_avatar=False))
    assert "Ana" in embed.description
    assert embed.thumbnail.url is None


def test_view_starts_with_owner_as_target():
    view = panel.AdminMemoryPanelView(1, object(), FakeUser(1, "Pietro"))
    embed = view.make_embed()
    target_field = next(f for f in embed.fields if f.name == "Usuário-alvo")
    assert "Pietro" in target_field.value


def test_view_without_target_user_does_not_break():
    view = panel.AdminMemoryPanelView(1, object(), None)
    embed = view.make_embed()
    assert embed is not None
