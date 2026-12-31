"""Testes da Shaula: registro, fluxo de conversa, tratamento, marcação e banco."""
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import discord

import bot_shaula
import character_voice
import relationship_engine
import romance
import shaula_service
import shaula_voice
import slash_commands

NOW = datetime(2026, 12, 30, 15, tzinfo=timezone.utc)


def _row(user_id="123456789012345678", affinity=80, away_hours=72, **extra):
    row = {"user_id": user_id, "affinity_score": affinity, "irritation_score": 0,
           "interaction_count": 10,
           "last_interaction_at": (NOW - timedelta(hours=away_hours)).isoformat()}
    row.update(extra)
    return row


def test_mestre_so_para_quem_namora():
    assert '"Mestre"' in shaula_voice.address_rule(True, "Ana")
    assert "NUNCA" in shaula_voice.address_rule(False, "Ana")
    assert "nenhum" in shaula_voice.flirt_rule(False, 0, 50, 1)
    assert "alto" in shaula_voice.flirt_rule(True, 40, 70, 30)


def test_echidna_nao_cita_mamae():
    assert "mamãe" not in character_voice.character_personality("echidna")


def test_relacionamento_aceita_shaula():
    for key in ("shaula",):
        event = relationship_engine.classify_relationship_event(key, "Shaula, sua idiota")
        assert event["event"] != "neutral"
        assert "INDIVIDUAL" in relationship_engine.describe_relationship(key, {})


def test_comandos_sem_rem_ram_ambas():
    names = set(slash_commands._build_character_commands("shaula", {}))
    rem = set(slash_commands._build_character_commands("rem", {}))
    assert names == rem - {"rem", "ram", "ambas"}


def test_namoro_pede_interesse_35():
    relationship = {"trust_score": 60, "affinity_score": 60}
    low = {"character": "shaula", "interest": 34}
    ok = {"character": "shaula", "interest": 35}
    assert romance.proposal_decision(relationship, low, occupied=False) == (False, "cedo")
    assert romance.proposal_decision(relationship, ok, occupied=False) == (True, "aceita")


def test_marcacao_prefere_namorado_e_respeita_limites():
    a, b = "111111111111111111", "222222222222222222"
    rows = [_row(a, affinity=95), _row(b, affinity=50)]
    assert shaula_service.pick_ping_candidate(rows, {b}, NOW)[0]["user_id"] == b
    assert shaula_service.pick_ping_candidate([_row(away_hours=5)], set(), NOW) is None
    recent = _row(last_shaula_ping_at=(NOW - timedelta(hours=2)).isoformat())
    assert shaula_service.pick_ping_candidate([recent], set(), NOW) is None
    assert shaula_service.pick_ping_candidate([_row(affinity=50)], set(), NOW) is None


def test_ignora_quando_fala_com_outra_pessoa():
    me, other = SimpleNamespace(id=1), SimpleNamespace(id=2)

    def msg(mentions=(), reply_to=None):
        ref = None if reply_to is None else SimpleNamespace(
            resolved=SimpleNamespace(author=reply_to), message_id=9)
        return SimpleNamespace(mentions=list(mentions), reference=ref)

    run = lambda m: asyncio.run(bot_shaula.is_addressed(m, me))
    assert run(msg())
    assert run(msg([me]))
    assert not run(msg([other]))
    assert not run(msg(reply_to=other))
    assert run(msg([], reply_to=me))


def test_fluxo_completo_com_main(monkeypatch):
    """Gera e envia uma resposta passando pelo main.py, sem rede."""
    import supabase
    for key in ("DISCORD_TOKEN", "RAM_DISCORD_TOKEN", "SUPABASE_SECRET_KEY", "GROQ_API_KEY"):
        monkeypatch.setenv(key, "x")
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")

    class Empty:
        data = []
        count = 0

        def __getattr__(self, name):
            return lambda *a, **k: self

    monkeypatch.setattr(supabase, "create_client", lambda *a, **k: Empty())
    import main

    saved, replies = [], []

    class Store:
        def __getattr__(self, name):
            return lambda *a, **k: []

        def save_message(self, user_id, role, content, *a):
            saved.append({"role": role, "content": content})

        def get_history(self, *a):
            return [dict(x) for x in saved]

        def get_relationship(self, *a):
            return {"trust_score": 50, "affinity_score": 50,
                    "irritation_score": 0, "interaction_count": 1}

        def get_user_memory(self, *a):
            return ""

    prompts = []

    def fake_ai(system, user, **kwargs):
        prompts.append(system)
        return '{"message": "Eiii! Chegou visita!", "use_sticker": false}'

    monkeypatch.setattr(main, "memory_shaula", Store())
    monkeypatch.setattr(main, "call_ai", fake_ai)
    monkeypatch.setattr(main, "burst_buffer", None)

    class Channel(discord.TextChannel):
        def __init__(self):
            self.name, self.id, self.guild = "guardia-da-torre-pleiades", 5, None

        def typing(self):
            class T:
                async def __aenter__(self):
                    return None

                async def __aexit__(self, *a):
                    return False
            return T()

    async def reply(text, **kwargs):
        replies.append(text)

    message = SimpleNamespace(
        author=SimpleNamespace(bot=False, id=123456789012345678, display_name="Ana"),
        channel=Channel(), content="oi", mentions=[], reference=None, id=7,
        guild=None, reply=reply)
    asyncio.run(bot_shaula.handle_shaula_message(message, vars(main)))
    assert replies == ["Eiii! Chegou visita!"]
    assert [x["role"] for x in saved] == ["user", "assistant"]
    assert "Shaula" in prompts[0] and "TRATAMENTO" in prompts[0]


def test_migracao_cria_as_tabelas_usadas():
    sql = Path("supabase/migracao_v18_shaula.sql").read_text(encoding="utf-8")
    for table in ("shaula_conversation_history", "shaula_user_memory",
                  "shaula_user_relationships"):
        assert f"public.{table}" in sql


def test_ofensa_a_echidna_nao_quebra_mais():
    event = relationship_engine.classify_relationship_event("Echidna", "Echidna, sua idiota")
    assert event["event"] == "insult"
