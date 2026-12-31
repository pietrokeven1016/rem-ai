"""Testes da captura automática, aprovação, marcos e painel da Continuidade Global."""
from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402

import world_capture as capture  # noqa: E402
import world_continuity as world  # noqa: E402
from test_world_continuity import FakeDb  # noqa: E402


@pytest.fixture(autouse=True)
def db(monkeypatch):
    fake = FakeDb()
    world.client = fake
    world.invalidate_cache()
    capture._last_scan.clear()
    for name in ("WORLD_AUTO_CAPTURE", "WORLD_AUTO_APPROVAL", "WORLD_AUTO_AUDIENCE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("WORLD_CAPTURE_COOLDOWN", "0")
    yield fake
    world.client = None
    world.invalidate_cache()


def _ago(**kwargs):
    return (datetime.now(timezone.utc) - timedelta(**kwargs)).isoformat()


REPLY = "Eu aceito namorar com você, Pietro! Estou tão feliz."


def _dating_event(**extra):
    event = {
        "type": "relationship_started",
        "summary": "Rem e Pietro começaram a namorar.",
        "confirmed": True,
        "involves_current_member": True,
        "partner_name": "Pietro",
        "secret": False,
        "details": "Rem ficou muito animada.",
        "evidence": "Eu aceito namorar com você",
    }
    event.update(extra)
    return event


def _ai(*events):
    return lambda system, prompt: json.dumps({"events": list(events)})


def _run(ai, reply=REPLY, user_message="Rem, quer namorar comigo?", **kwargs):
    kwargs.setdefault("visibility", "server")
    return capture.capture(
        "rem", "42", "Pietro", user_message, reply, ai_call=ai,
        channel_id="10", message_id="99", **kwargs,
    )


# ------------------------------------------------------------- gatilhos

def test_scan_only_when_there_is_a_lasting_event_hint():
    assert capture.should_scan_for_events("quer namorar comigo?", "")
    assert not capture.should_scan_for_events("qual o seu doce favorito?", "Gosto de morango.")


def test_no_ai_call_for_ordinary_chat():
    called = []
    assert _run(lambda s, p: called.append(1) or "{}", reply="Oi!", user_message="bom dia") == 0
    assert not called


def test_parser_accepts_fenced_json_and_rejects_garbage():
    raw = '```json\n{"events":[{"type":"other"}]}\n```'
    assert capture.parse_extraction_response(raw) == [{"type": "other"}]
    assert capture.parse_extraction_response("não é json") == []
    assert capture.parse_extraction_response('{"events": "x"}') == []


def test_capture_can_be_disabled(monkeypatch):
    monkeypatch.setenv("WORLD_AUTO_CAPTURE", "0")
    assert _run(_ai(_dating_event())) == 0


def test_cooldown_skips_a_second_scan(monkeypatch):
    monkeypatch.setenv("WORLD_CAPTURE_COOLDOWN", "60")
    assert _run(_ai(_dating_event())) == 1
    assert _run(_ai(_dating_event(summary="Outro fato novo registrado aqui."))) == 0


# ------------------------------------------------------------ verificação

def test_event_without_literal_evidence_is_discarded():
    assert _run(_ai(_dating_event(evidence="Aceito sim, meu amor!"))) == 0
    assert world.list_events() == []


def test_unconfirmed_event_is_discarded():
    assert _run(_ai(_dating_event(confirmed=False))) == 0


def test_model_cannot_inject_a_member_id():
    _run(_ai(_dating_event(involves_current_member=False, user_id="999",
                           subject_user_id="999", partner_name="Outro")))
    row = world.list_events()[0]
    assert row["subject_user_id"] in (None, "")
    assert world.list_states("rem")[0]["state_value"].startswith("Namorando Outro")


# ----------------------------------------------------- gravação e estado

def test_confirmed_dating_creates_event_state_and_marco():
    assert _run(_ai(_dating_event())) == 1
    event = world.list_events("rem")[0]
    assert event["source"] == "auto" and event["status"] == "active"
    assert event["pinned"] is True
    assert event["subject_user_id"] == "42"
    assert event["evidence"] == "Eu aceito namorar com você"
    state = world.list_states("rem")[0]
    assert state["label"] == "Relacionamento"
    assert state["state_value"].startswith("Namorando Pietro")
    assert state["source"] == "auto"


def test_any_member_then_sees_it_through_the_character():
    _run(_ai(_dating_event()))
    world.invalidate_cache()
    context = world.build_world_context("rem", "oi, tudo bem?", user_id="7")
    assert "Namorando Pietro" in context
    assert "MARCOS DA HISTÓRIA" in context


def test_breakup_changes_state_but_keeps_history():
    _run(_ai(_dating_event()))
    ended = {
        "type": "relationship_ended", "summary": "Rem e Pietro terminaram o namoro.",
        "confirmed": True, "involves_current_member": True, "partner_name": "Pietro",
        "details": "Rem ficou triste.", "evidence": "Vamos terminar",
    }
    capture._last_scan.clear()
    assert _run(_ai(ended), reply="Vamos terminar, Pietro.") == 1
    assert world.list_states("rem")[0]["state_value"].startswith("Solteira")
    summaries = [e["summary"] for e in world.list_events("rem")]
    assert any("começaram a namorar" in s for s in summaries)
    assert any("terminaram" in s for s in summaries)
    world.invalidate_cache()
    context = world.build_world_context("rem", "")
    assert "Solteira" in context and "começaram a namorar" in context


def test_same_fact_twice_is_not_duplicated():
    assert _run(_ai(_dating_event())) == 1
    capture._last_scan.clear()
    assert _run(_ai(_dating_event())) == 0
    assert len(world.list_events("rem")) == 1


def test_confirming_an_existing_state_again_creates_nothing_new():
    _run(_ai(_dating_event()))
    again = {
        "type": "relationship_status_confirmed", "relationship_status": "dating",
        "summary": "Rem confirmou que está namorando Pietro.", "confirmed": True,
        "involves_current_member": True, "partner_name": "Pietro",
        "details": "Rem ficou muito animada.", "evidence": "Estou tão feliz",
    }
    capture._last_scan.clear()
    assert _run(_ai(again)) == 0


# ------------------------------------------------------------ privacidade

def test_public_audience_defaults_follow_the_character():
    _run(_ai(_dating_event()))
    assert world.list_events("rem")[0]["audience"] == "sisters"
    capture._last_scan.clear()
    capture.capture(
        "echidna", "42", "Pietro", "quer namorar comigo?", REPLY,
        ai_call=_ai(_dating_event(summary="Echidna e Pietro começaram a namorar.")),
        visibility="server",
    )
    assert world.list_events("echidna")[0]["audience"] == "self"


def test_private_channel_and_secret_stay_with_the_character():
    _run(_ai(_dating_event()), visibility="private")
    assert world.list_events("rem")[0]["audience"] == "self"
    capture._last_scan.clear()
    _run(_ai(_dating_event(summary="Rem guardou um segredo importante, em sigilo.",
                           type="secret_revealed", secret=True)))
    secret = [e for e in world.list_events("rem") if e["event_type"] == "secret_revealed"][0]
    assert secret["audience"] == "self"
    world.invalidate_cache()
    assert "segredo importante" not in world.build_world_context("ram", "")


def test_audience_can_be_widened_by_environment(monkeypatch):
    monkeypatch.setenv("WORLD_AUTO_AUDIENCE", "all")
    _run(_ai(_dating_event()))
    assert world.list_events("rem")[0]["audience"] == "all"
    world.invalidate_cache()
    assert "Namorando Pietro" in world.build_world_context("echidna", "")


# ------------------------------------------------------------- aprovação

def test_approval_mode_keeps_events_pending_and_out_of_the_prompt(monkeypatch):
    monkeypatch.setenv("WORLD_AUTO_APPROVAL", "1")
    assert _run(_ai(_dating_event())) == 1
    event = world.list_events("rem")[0]
    assert event["status"] == "pending"
    assert event["proposed_value"].startswith("Namorando Pietro")
    assert world.list_states("rem") == []
    world.invalidate_cache()
    assert world.build_world_context("rem", "") == ""
    assert world.build_share_hint("rem") == ("", None)


def test_approving_applies_the_proposed_state():
    world.set_state("rem", "Relacionamento", "Solteira")  # decisão do admin
    _run(_ai(_dating_event()))
    pending = world.list_pending("rem")
    assert len(pending) == 1  # o admin tem a palavra final: vira pendente
    assert world.list_states("rem")[0]["state_value"] == "Solteira"
    world.approve_event(pending[0]["id"])
    world.invalidate_cache()
    state = world.list_states("rem")[0]
    assert state["state_value"].startswith("Namorando Pietro")
    assert world.list_pending("rem") == []
    assert "Namorando Pietro" in world.build_world_context("rem", "")


def test_rejecting_a_pending_event_discards_it():
    world.set_state("rem", "Relacionamento", "Solteira")
    _run(_ai(_dating_event()))
    world.delete_event(world.list_pending("rem")[0]["id"])
    assert world.list_events("rem") == []
    assert world.list_states("rem")[0]["state_value"] == "Solteira"


# -------------------------------------------------- limpeza de dados do membro

def test_clearing_member_memory_removes_only_auto_rows_about_them():
    _run(_ai(_dating_event()))
    world.set_state("ram", "Relacionamento", "Solteira", event_text="Ram terminou há tempos.")
    world.remove_user_contributions("42")
    assert world.list_events("rem") == []
    assert world.list_states("rem") == []
    assert len(world.list_events("ram")) == 1
    assert len(world.list_states("ram")) == 1


# ------------------------------------------------- persistência e marcos

def test_old_pinned_event_still_reaches_the_prompt():
    world.add_event("rem", "Rem e Pietro começaram a namorar.", pinned=True)
    # reescreve a data para muito antiga e cria 120 acontecimentos recentes
    for row in world.client.tables["world_events"]:
        row["created_at"] = _ago(days=400)
    for i in range(world.EVENT_FETCH_LIMIT + 20):
        world.add_event("rem", f"Acontecimento comum número {i} sem importância.")
    world.invalidate_cache()
    context = world.build_world_context("rem", "")
    assert "começaram a namorar" in context
    assert "MARCOS DA HISTÓRIA" in context


def test_member_events_come_back_when_that_member_talks():
    world.add_event("rem", "Rem passeou com Pietro pela cidade antiga.",
                    subject_user_id="42", subject_name="Pietro")
    for row in world.client.tables["world_events"]:
        row["created_at"] = _ago(days=90)
    for i in range(12):
        world.add_event("rem", f"Outro acontecimento qualquer, número {i}.")
    world.invalidate_cache()
    assert "passeou com Pietro" not in world.build_world_context("rem", "oi")
    assert "passeou com Pietro" in world.build_world_context("rem", "oi", user_id="42")


def test_context_respects_the_size_cap():
    for i in range(60):
        world.add_event("rem", ("Texto longo " * 30)[:390] + str(i), pinned=(i % 2 == 0))
    world.invalidate_cache()
    context = world.build_world_context("rem", "texto longo")
    assert len(context) <= world.MAX_CONTEXT_CHARS + 50


def test_update_event_and_state():
    ev = world.add_event("rem", "Rem fez um bolo.")
    world.update_event(ev["id"], summary="Rem fez um bolo de morango.", audience="all", pinned=True)
    row = world.list_events("rem")[0]
    assert row["summary"] == "Rem fez um bolo de morango."
    assert row["audience"] == "all" and row["pinned"] is True
    world.set_state("rem", "Humor", "Calma", event_text=None)
    world.update_state("rem", "humor", value="Animada", audience="self")
    state = world.list_states("rem")[0]
    assert state["state_value"] == "Animada" and state["audience"] == "self"
    assert state["source"] == "admin"


def test_pending_events_are_never_shared_spontaneously():
    world.add_event("rem", "Algo ainda não aprovado aconteceu.", source="auto", status="pending")
    world.invalidate_cache()
    assert world.build_share_hint("rem") == ("", None)


# ----------------------------------------------------------------- painel

def test_panel_views_build_and_expose_the_new_controls():
    import admin_memory_panel as panel

    states = [{"character": "rem", "state_key": "relacionamento", "label": "Relacionamento",
               "state_value": "Namorando Pietro", "audience": "sisters", "source": "auto"}]
    events = [
        {"id": 1, "summary": "Ainda não aprovado.", "audience": "self", "source": "auto",
         "status": "pending", "pinned": False},
        {"id": 2, "summary": "Marco.", "audience": "all", "source": "admin",
         "status": "active", "pinned": True},
    ]

    async def build():
        view = panel.WorldItemsView(1, "rem", states, events)
        assert view.selected == "event:1"  # pendentes primeiro
        embed = panel._world_embed("rem", (states, events))
        assert "Pendentes" in " ".join(f.name for f in embed.fields)
        labels = {getattr(c, "label", None) for c in view.children}
        assert {"Editar texto", "Aprovar", "Remover / rejeitar", "Detalhes"} <= labels
        return view

    view = asyncio.run(build())
    assert len(view.children) <= 25


# ------------------------------------------------- integração com o main.py

def _import_main():
    import os
    import types

    os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
    os.environ.setdefault("SUPABASE_SECRET_KEY", "unit-test-only")
    os.environ.setdefault("DISCORD_TOKEN", "x")
    os.environ.setdefault("RAM_DISCORD_TOKEN", "x")
    os.environ.setdefault("GROQ_API_KEY", "x")
    if "supabase" not in sys.modules:
        fake = types.ModuleType("supabase")
        fake.create_client = lambda *_a, **_k: None
        sys.modules["supabase"] = fake
    import main

    return main


def test_main_wires_capture_into_the_shared_context_of_every_bot():
    main = _import_main()
    ctx = main._shared_ctx()
    assert callable(ctx["capture_world_continuity"])
    assert callable(ctx["world_visibility_for_message"])
    for handler in ("bot_rem", "bot_ram", "bot_echidna"):
        source = (Path(__file__).resolve().parents[1] / f"{handler}.py").read_text(encoding="utf-8")
        assert "capture_world_continuity" in source, handler


def test_main_capture_saves_through_call_ai(monkeypatch):
    main = _import_main()
    monkeypatch.setattr(
        main, "call_ai",
        lambda system, prompt, **kw: json.dumps({"events": [_dating_event()]}),
    )
    saved = main.capture_world_continuity(
        "rem", "42", "Pietro", "Rem, quer namorar comigo?", REPLY, "server", "10", "99",
    )
    assert saved == 1
    assert world.list_states("rem")[0]["state_value"].startswith("Namorando Pietro")


def test_main_clearing_member_memory_also_clears_auto_world_rows(monkeypatch):
    main = _import_main()
    _run(_ai(_dating_event()))
    monkeypatch.setattr(main.memory_ram, "remove_shared_user_contributions", lambda uid: 0)
    main.clear_shared_user_contributions("42")
    assert world.list_events("rem") == []


def test_main_world_visibility_is_private_for_dms_and_hidden_channels():
    main = _import_main()
    from types import SimpleNamespace as NS

    assert main.world_visibility_for_message(NS(guild=None, channel=NS())) == "private"
    everyone = object()
    visible = NS(permissions_for=lambda role: NS(view_channel=True))
    hidden = NS(permissions_for=lambda role: NS(view_channel=False))
    guild = NS(default_role=everyone)
    assert main.world_visibility_for_message(NS(guild=guild, channel=visible)) == "server"
    assert main.world_visibility_for_message(NS(guild=guild, channel=hidden)) == "private"
