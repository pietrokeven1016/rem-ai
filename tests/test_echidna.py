"""Testes da Echidna: voz, limites de conhecimento, spoiler e integração."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_SECRET_KEY", "test-key")

import character_voice as cv
import interactions
import presence_mood
import routing


# ---------------------------------------------------------------------------
# Voz
# ---------------------------------------------------------------------------

def test_personality_exists_and_has_no_sister_rules():
    prompt = cv.character_personality("echidna")
    assert "Echidna" in prompt
    assert "Bruxa da Ganância" in prompt
    # Ela não é irmã de ninguém: as regras das gêmeas não podem vazar.
    assert "Nee-sama" not in prompt
    assert "sua irmã" not in prompt.casefold()


def test_personality_forbids_third_person_and_catchphrases():
    prompt = cv.character_personality("echidna").casefold()
    assert "nunca na terceira pessoa" in prompt
    assert "não tem bordão" in prompt or "nao tem bordao" in prompt
    assert "kashira" in prompt  # citado como proibição


def test_personality_does_not_use_common_identity_rules():
    """As regras comuns falam de Subaru e das irmãs; a Echidna não entra nelas."""
    prompt = cv.character_personality("echidna")
    assert "Rem chama a irmã de" not in prompt
    assert "O membro do Discord não é Subaru" not in prompt


def test_voice_guide_mentions_curiosity_and_no_catchphrase():
    guide = cv.ECHIDNA_VOICE_GUIDE.casefold()
    assert "curiosidade" in guide
    assert "bordão" in guide or "bordao" in guide


# ---------------------------------------------------------------------------
# Conhecimento
# ---------------------------------------------------------------------------

def test_knowledge_block_injected_on_lore_question():
    block = cv.echidna_knowledge_context("o que você sabe sobre as bruxas do pecado?")
    assert block
    assert "Satella" in block
    assert "Minerva" in block


def test_knowledge_block_absent_on_small_talk():
    assert cv.echidna_knowledge_context("oi, tudo bem?") == ""


def test_knowledge_limits_to_arc_six():
    block = cv.ECHIDNA_KNOWLEDGE.casefold()
    assert "arco 6" in block
    assert "nada depois do fim do arco 6" in block


def test_knowledge_covers_arc_five_and_six():
    block = cv.ECHIDNA_KNOWLEDGE
    assert "Priestella" in block
    assert "Capella" in block
    assert "Julius" in block
    assert "Shaula" in block
    assert "Reid Astrea" in block
    assert "Foxidna" in block
    assert "Volcanica" in block


def test_authority_over_world_knowledge():
    """Ela precisa saber de muita coisa: os seis atributos e as sete bruxas."""
    block = cv.ECHIDNA_KNOWLEDGE
    for attribute in ("fogo", "vento", "água", "terra", "yin", "yang"):
        assert attribute in block
    for witch in ("Satella", "Minerva", "Sekhmet", "Daphne", "Typhon", "Carmilla"):
        assert witch in block


# ---------------------------------------------------------------------------
# Vocativo e roteamento
# ---------------------------------------------------------------------------

def test_strip_own_vocative_removes_echidna_name():
    assert cv.strip_own_vocative("Echidna, o que você sabe?", "echidna") == "o que você sabe?"


def test_routing_recognises_echidna_by_name():
    assert routing.is_calling_echidna_by_name("Echidna, você está aí?")
    assert routing.is_calling_echidna_by_name("oi Echidna")
    assert routing.is_calling_echidna_by_name("boa noite, Echidna")


def test_routing_ignores_mid_sentence_reference():
    assert not routing.is_calling_echidna_by_name("eu estava lendo sobre a Echidna ontem")


def test_routing_does_not_confuse_sisters():
    assert not routing.is_calling_echidna_by_name("Ram, boa noite")
    assert not routing.is_calling_ram_by_name("Echidna, bom dia")


# ---------------------------------------------------------------------------
# Humor e presença
# ---------------------------------------------------------------------------

def test_ambient_works_for_echidna():
    from datetime import datetime
    data = presence_mood.character_ambient("echidna", datetime(2026, 3, 10, 14, 0))
    assert data["character"] == "echidna"
    assert data["activity"]
    assert "Echidna" in presence_mood.mood_prompt_line("echidna", datetime(2026, 3, 10, 14, 0))


def test_ambient_echidna_never_claims_daily_chores():
    """Ela não cozinha, não limpa, não serve a mansão."""
    from datetime import datetime
    for hour in (7, 12, 17, 21, 2):
        data = presence_mood.character_ambient("echidna", datetime(2026, 3, 10, hour, 0))
        text = (data["activity"] + " " + data["mood_instruction"]).casefold()
        assert "mansão" not in text and "mansao" not in text


# ---------------------------------------------------------------------------
# Interações
# ---------------------------------------------------------------------------

def test_gift_reaction_does_not_thank():
    text = interactions.gift_reaction("echidna", "lenço").casefold()
    assert "lenço" in text
    assert "não agradece" in text


def test_gossip_is_observation_not_attack():
    report = interactions.gossip_report(
        "echidna", "Fulano", {"interaction_count": 4}, "strained", []
    )
    assert "Fulano" in report
    assert "4 conversas" in report
    # Nunca expor números de pontuação.
    assert "irritação" not in report.casefold()
    assert "confiança" not in report.casefold()


def test_gossip_singular_plural():
    one = interactions.gossip_report("echidna", "A", {"interaction_count": 1}, "new", [])
    two = interactions.gossip_report("echidna", "B", {"interaction_count": 2}, "new", [])
    assert "1 conversa" in one
    assert "2 conversas" in two


# ---------------------------------------------------------------------------
# Roteamento no canal dela
# ---------------------------------------------------------------------------

def _fake_message(content, mentions=()):
    class _Msg:
        pass
    msg = _Msg()
    msg.content = content
    msg.mentions = list(mentions)
    return msg


def _ctx_with_bot_id(bot_id="999"):
    return {"echidna_bot": type("B", (), {"user": type("U", (), {"id": bot_id})()})()}


def test_responds_to_any_message_in_her_channel():
    import bot_echidna
    addressed, _ = bot_echidna._is_addressed(_fake_message("qualquer coisa"), _ctx_with_bot_id())
    assert addressed


def test_ignores_message_that_mentions_another_member():
    import bot_echidna
    other = type("M", (), {"id": "123"})()
    addressed, _ = bot_echidna._is_addressed(
        _fake_message("oi <@123>", [other]), _ctx_with_bot_id()
    )
    assert not addressed


def test_mentioning_only_the_bot_still_answers():
    import bot_echidna
    bot = type("M", (), {"id": "999"})()
    addressed, _ = bot_echidna._is_addressed(
        _fake_message("oi <@999>", [bot]), _ctx_with_bot_id()
    )
    assert addressed


# ---------------------------------------------------------------------------
# A voz da Echidna tem direção própria (bug: ValueError quebrava a resposta)
# ---------------------------------------------------------------------------

def test_turn_guidance_accepts_echidna():
    """Antes build_turn_voice_guidance só aceitava rem e ram e estourava."""
    guidance = cv.build_turn_voice_guidance("echidna", "o que você acha das bruxas?")
    assert "DIREÇÃO PARA A MENSAGEM ATUAL" in guidance
    assert "opinião" in guidance.casefold()


def test_turn_guidance_still_works_for_the_sisters():
    assert cv.build_turn_voice_guidance("rem", "oi")
    assert cv.build_turn_voice_guidance("ram", "oi")


def test_turn_guidance_rejects_unknown_character():
    import pytest
    with pytest.raises(ValueError):
        cv.build_turn_voice_guidance("beatrice", "oi")


# ---------------------------------------------------------------------------
# Voz: as regras da pesquisa (docs/ECHIDNA_VOZ.md)
# ---------------------------------------------------------------------------

def test_voice_guide_forbids_beatrice_verbal_tic():
    guide = cv.ECHIDNA_VOICE_GUIDE.casefold()
    assert "kashira" in guide
    assert "beatrice" in guide


def test_voice_guide_forbids_third_person():
    guide = cv.ECHIDNA_VOICE_GUIDE.casefold()
    assert "terceira pessoa" in guide


def test_voice_guide_forbids_exclamations():
    guide = cv.ECHIDNA_VOICE_GUIDE.casefold()
    assert "exclamação" in guide


def test_voice_guide_has_the_structural_pattern():
    """Responder, expandir, antecipar a objeção, se oferecer, admitir, perguntar."""
    guide = cv.ECHIDNA_VOICE_GUIDE.casefold()
    assert "antecipa a objeção" in guide
    assert "admite o preço" in guide


def test_personality_keeps_the_tasteless_tea():
    assert "gosto nenhum" in cv.ECHIDNA_PERSONALITY.casefold()


def test_personality_keeps_the_blank_expression_tell():
    assert "vazia" in cv.ECHIDNA_PERSONALITY.casefold()


def test_personality_keeps_the_witch_nicknames():
    personality = cv.ECHIDNA_PERSONALITY
    assert "Dona" in personality
    assert "Dna Dna" in personality


def test_personality_keeps_the_beatrice_wound():
    assert "ferida" in cv.ECHIDNA_PERSONALITY.casefold()


def test_never_calls_the_sisters_her_own():
    assert "nunca as chame de irmãs" in cv.ECHIDNA_PERSONALITY.casefold()


# ---------------------------------------------------------------------------
# Limite duro: nada depois do arco 6
# ---------------------------------------------------------------------------

def test_post_arc6_guard_triggers_on_later_material():
    assert cv.echidna_post_arc6_guard("o que acontece no arco 7?")
    assert cv.echidna_post_arc6_guard("quem é o Vincent Vollachia?")
    assert cv.echidna_post_arc6_guard("como termina re:zero?")


def test_post_arc6_guard_stays_quiet_inside_the_limit():
    assert cv.echidna_post_arc6_guard("me conta do santuário") == ""
    assert cv.echidna_post_arc6_guard("quem é a Shaula?") == ""
    assert cv.echidna_post_arc6_guard("bom dia") == ""


def test_post_arc6_guard_demands_exactly_one_sentence():
    guard = cv.echidna_post_arc6_guard("o que acontece no arco 7").casefold()
    assert "exatamente uma frase" in guard
    assert "segredo" in guard


def test_guard_forbids_talking_about_its_own_limit():
    """Ela não pode soar como um sistema com escopo documentado."""
    guard = cv.echidna_post_arc6_guard("arco 9").casefold()
    for proibido in ("meu conhecimento se estende", "me escapa",
                     "tecido dos eventos", "livro da existência",
                     "frustrante admitir", "me foge"):
        assert proibido in guard, proibido
    # O nome do limite nunca pode aparecer: o modelo copia o que lê.
    assert "torre das plêiades" not in guard


def test_guard_forbids_inventing():
    guard = cv.echidna_post_arc6_guard("arco 8").casefold()
    assert "inventar nome" in guard


def test_guard_forbids_asking_back():
    """A resposta ruim terminava em 'o que te faz acreditar...?'."""
    guard = cv.echidna_post_arc6_guard("arco 10").casefold()
    assert "fazer pergunta de volta" in guard
    assert "está me testando" in guard


def test_guard_forbids_the_second_sentence():
    guard = cv.echidna_post_arc6_guard("arco 10").casefold()
    assert "se você escrever duas, a segunda é sempre a errada" in guard


def test_she_knows_return_by_death_but_does_not_spread_it():
    """Ela conversou com Subaru sobre isso; não é ignorância, é discrição."""
    personality = cv.ECHIDNA_PERSONALITY.casefold()
    assert "conhece o retorno pela morte" in personality
    assert "não o divulga" in personality


def test_unresolved_mysteries_are_kept_open():
    personality = cv.ECHIDNA_PERSONALITY.casefold()
    assert "não invente resposta definitiva" in personality
    assert "satella" in personality


def test_omega_and_eridna_are_not_the_same_person():
    personality = cv.ECHIDNA_PERSONALITY.casefold()
    assert "omega" in personality
    assert "eridna" in personality
    assert "não é o seu corpo original" in personality


# ---------------------------------------------------------------------------
# Comandos exclusivos: /laboratorio e /explicar
# ---------------------------------------------------------------------------

def test_lab_command_returns_something_at_every_hour():
    import datetime as dt
    import interactions as it
    for hour in (0, 6, 13, 20, 23):
        text = it.echidna_lab(now=dt.datetime(2026, 1, 1, hour, 0))
        assert "laboratório" in text.casefold()


def test_lab_command_never_shows_numbers():
    import interactions as it
    text = it.echidna_lab()
    assert not any(ch.isdigit() for ch in text.split("Echidna")[0])


def test_explain_answers_known_terms():
    import interactions as it
    for term in ("autoridade", "fator", "beatrice", "omega", "miasma"):
        text = it.echidna_explain(term)
        assert "não está no que eu me proponho" not in text


def test_explain_accepts_aliases():
    """O alias resolve para o mesmo verbete (o título mostra o termo digitado)."""
    import interactions as it
    assert "não está no que eu me proponho" not in it.echidna_explain("castelo dos sonhos")
    assert "não está no que eu me proponho" not in it.echidna_explain("retorno pela morte")
    corpo_a = it.echidna_explain("castelo dos sonhos").split("\n\n", 1)[1]
    corpo_b = it.echidna_explain("castelo").split("\n\n", 1)[1]
    assert corpo_a == corpo_b


def test_explain_refuses_unknown_terms_without_inventing():
    import interactions as it
    text = it.echidna_explain("copa do mundo")
    assert "não está no que eu me proponho" in text


def test_explain_choices_are_offered():
    import interactions as it
    choices = it.echidna_explain_choices()
    assert "Autoridade" in choices
    assert len(choices) > 10


def test_only_echidna_gets_the_exclusive_commands():
    import slash_commands as sc
    for character in ("rem", "ram"):
        names = set(sc._build_character_commands(character, {}))
        assert "laboratorio" not in names
        assert "explicar" not in names


def test_personality_says_the_gap_shows_by_silence():
    personality = cv.ECHIDNA_PERSONALITY.casefold()
    assert "você não anuncia isso" in personality
    assert "pelo" in personality and "não diz" in personality
