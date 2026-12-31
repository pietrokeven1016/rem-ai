import asyncio
from datetime import timedelta
from types import SimpleNamespace

import pytest

import romance
import romance_proposal
from tests.test_romance import FRIEND, NOW, db  # noqa: F401


def _days_to_reach(character, need, per_day):
    """Conversa neutra, com o mesmo ganho de afinidade/confiança do main.py."""
    affinity = trust = 50
    count = day = 0
    step, trust_step = (5, 10) if character == "echidna" else (3, 6)
    while romance.get_row(character, "7")["interest"] < need:
        gained = 0
        for i in range(per_day):
            count += 1
            if count % step == 0 and (character != "echidna" or gained < 18):
                gained += 1
                affinity = min(100, affinity + 1)
                trust += count % trust_step == 0
            romance.register_interaction(
                character, "7", "Ana",
                {"trust_score": trust, "affinity_score": affinity, "irritation_score": 0},
                NOW + timedelta(days=day, seconds=i))
        day += 1
        assert day < 40
    return day


@pytest.mark.parametrize("character,need,low,high", [
    ("rem", 30, 4, 6), ("ram", 30, 4, 6), ("echidna", 30, 4, 6), ("shaula", 35, 5, 7),
])
def test_ritmo_com_50_mensagens(db, character, need, low, high):
    assert low <= _days_to_reach(character, need, 50) <= high


def test_teto_diario(db):
    for i in range(300):
        romance.register_interaction("rem", "7", "Ana", FRIEND, NOW + timedelta(seconds=i))
    assert romance.get_row("rem", "7")["interest"] == romance.INTEREST_DAILY_CAP


def test_irritada_nao_ganha_bonus(db):
    angry = {"trust_score": 60, "affinity_score": 70, "irritation_score": 22}
    for i in range(50):
        romance.register_interaction("rem", "7", "Ana", angry, NOW + timedelta(seconds=i))
    # só o ganho da primeira conversa do dia, sem o bônus por mensagens
    assert romance.get_row("rem", "7")["interest"] == 2


def test_surpresa_uma_vez_por_dia(db):
    assert romance.user_surprise("rem", "7", "Ana", "flor", now=NOW)[0]
    assert not romance.user_surprise("rem", "7", "Ana", "flor", now=NOW + timedelta(hours=13))[0]
    assert romance.user_surprise("rem", "7", "Ana", "flor", now=NOW + timedelta(hours=25))[0]
    assert romance.get_row("rem", "7")["interest"] == 4


def _seed(character, value, user="7"):
    row = romance.get_row(character, user)
    row["interest"] = value
    romance.save_row(row)


@pytest.mark.parametrize("character,base,trigger", [
    ("rem", 30, 35), ("ram", 30, 35), ("echidna", 30, 35), ("shaula", 35, 40),
])
def test_pedido_automatico_exige_cinco_pontos_acima_do_namorar(db, character, base, trigger):
    assert romance.proposal_interest_threshold(character) == trigger
    _seed(character, trigger - 1)
    assert not romance.draw_proposal(character, "7", "Ana", FRIEND, NOW, rng=lambda: 0.0)
    assert not romance.get_row(character, "7")["habits"].get("proposal_drawn")

    _seed(character, trigger)
    # O parâmetro rng é legado: mesmo um valor alto não impede o pedido.
    assert romance.draw_proposal(character, "7", "Ana", FRIEND, NOW, rng=lambda: 0.99)
    assert not romance.draw_proposal(character, "7", "Ana", FRIEND,
                                     NOW + timedelta(days=9), rng=lambda: 0.0)


def test_sorteio_unico(db):
    _seed("rem", 35)
    assert romance.draw_proposal("rem", "7", "Ana", FRIEND, NOW, rng=lambda: 0.99)
    assert not romance.draw_proposal("rem", "7", "Ana", FRIEND,
                                     NOW + timedelta(days=9), rng=lambda: 0.0)


def test_regra_nova_reativa_registros_do_antigo_sorteio(db):
    _seed("rem", 35)
    row = romance.get_row("rem", "7")
    row["habits"] = {"proposal_drawn": True}  # flag antiga podia significar sorteio perdido
    romance.save_row(row)

    assert romance.draw_proposal("rem", "7", "Ana", FRIEND, NOW)
    updated = romance.get_row("rem", "7")
    assert updated["habits"]["proposal_rule_version"] == romance.PROPOSAL_RULE_VERSION
    assert updated["habits"]["proposal_drawn"] is True


def test_pedido_manual_continua_funcionando_no_minimo_original(db):
    _seed("shaula", romance.SHAULA_ACCEPT_INTEREST)
    # O /namorar continua usando o limite original; o +5 vale só para a iniciativa dela.
    assert romance.request_dating("shaula", "7", "Ana", FRIEND, NOW)[1]


@pytest.mark.parametrize("character", romance.ROMANCE_CHARACTERS)
@pytest.mark.parametrize("accept", [True, False])
def test_botoes(db, monkeypatch, character, accept):
    _seed(character, 40)
    original = romance.draw_proposal
    monkeypatch.setattr(romance, "draw_proposal",
                        lambda *a: original(*a, rng=lambda: 0.0))
    sent, saved = [], []

    async def send(text, **kwargs):
        sent.append(text)
        return SimpleNamespace()

    async def nothing(*args, **kwargs):
        return None

    store = SimpleNamespace(get_relationship=lambda uid: FRIEND,
                            save_message=lambda *a: saved.append(a))
    message = SimpleNamespace(
        author=SimpleNamespace(id=7, display_name="Ana"),
        channel=SimpleNamespace(id=1, send=send))

    async def run():
        views = []
        real = romance_proposal.ProposalView

        def build(*args):
            views.append(real(*args))
            return views[-1]

        monkeypatch.setattr(romance_proposal, "ProposalView", build)
        assert await romance_proposal.offer(message, character, store)
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=7),
            response=SimpleNamespace(edit_message=nothing, defer=nothing),
            followup=SimpleNamespace(send=send))
        await views[0].answer(interaction, accept)
        await views[0].answer(interaction, accept)  # clique duplo

    asyncio.run(run())
    assert len(sent) == 2 and len(saved) == 2
    assert (romance.get_row(character, "7")["status"] == "dating") is accept


def test_falha_no_envio_permite_novo_sorteio(db, monkeypatch):
    _seed("rem", 40)
    original = romance.draw_proposal
    monkeypatch.setattr(romance, "draw_proposal",
                        lambda *a: original(*a, rng=lambda: 0.0))

    async def fail(*args, **kwargs):
        raise RuntimeError("sem permissão")

    message = SimpleNamespace(author=SimpleNamespace(id=7, display_name="Ana"),
                              channel=SimpleNamespace(id=1, send=fail))
    store = SimpleNamespace(get_relationship=lambda uid: FRIEND)
    assert not asyncio.run(romance_proposal.offer(message, "rem", store))
    assert not romance.get_row("rem", "7")["habits"].get("proposal_drawn")


def test_espera_da_surpresa_nao_reinicia_com_recusa(db):
    assert romance.user_surprise("rem", "7", "Ana", "flor", now=NOW)[0]
    assert not romance.user_surprise("rem", "7", "Ana", "flor", now=NOW + timedelta(hours=13))[0]
    assert romance.user_surprise("rem", "7", "Ana", "flor", now=NOW + timedelta(hours=24))[0]


@pytest.mark.parametrize("character", ["echidna", "shaula"])
def test_termino_amigavel_nao_fala_como_a_ram(db, character):
    _seed(character, 40)
    assert romance.request_dating(character, "7", "Ana", FRIEND, NOW)[1]
    text, ok = romance.end_relationship(character, "7", "Ana", now=NOW)
    assert ok and "Ram" not in text
    # Depois do término, ela não volta a pedir sozinha.
    assert not romance.draw_proposal(character, "7", "Ana", FRIEND,
                                     NOW + timedelta(days=10), rng=lambda: 0.0)


@pytest.mark.parametrize("character", ["echidna", "shaula"])
def test_sem_opiniao_de_irma(db, character):
    _seed("rem", 40)
    assert romance.request_dating("rem", "7", "Ana", FRIEND, NOW)[1]
    row = romance.get_row(character, "7")
    row["sister_opinion"] = "intocada"
    romance.save_row(row)
    romance._update_sister_opinion(character, "7")
    assert romance.get_row(character, "7")["sister_opinion"] == "intocada"


def test_nao_pede_logo_depois_de_irritada(db):
    _seed("rem", 40)
    upset = {**FRIEND, "irritation_score": 25}
    assert not romance.draw_proposal("rem", "7", "Ana", upset, NOW, rng=lambda: 0.0)
    assert romance.draw_proposal("rem", "7", "Ana", FRIEND, NOW, rng=lambda: 0.0)


@pytest.mark.parametrize("character", ["rem", "ram", "echidna", "shaula"])
def test_contexto_de_relacao_e_da_propria_personagem(character):
    from relationship_engine import describe_relationship
    text = describe_relationship(character, FRIEND)
    others = {"Rem", "Ram", "Echidna", "Shaula"} - {character.title()}
    if character in {"echidna", "shaula"}:
        assert character.title() in text
        assert not any(f"{other} " in text for other in others)


def test_prompt_da_echidna_nao_usa_o_texto_da_rem():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8")
    assert 'character_personality("echidna") + "\\n\\n" + describe_echidna_relationship(' in source
