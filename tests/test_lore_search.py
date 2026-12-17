"""A busca de lore só pode entregar material até o arco 6.

O risco real está documentado no próprio módulo: o artigo da Echidna na Fandom
começa revelando que ela é filha de Hector e Pandora, informação do arco 10.
Estes testes travam esse comportamento.
"""
import lore_search as ls


# ---------------------------------------------------------------------------
# Filtro por frase
# ---------------------------------------------------------------------------

def test_sentence_with_later_arc_is_dropped():
    assert not ls.sentence_is_safe("Later, in [[Arc 7]], she did something.")
    assert not ls.sentence_is_safe("In [[Arc 10]], Chapter 31, this is revealed.")


def test_sentence_from_arcs_inside_the_limit_is_kept():
    assert ls.sentence_is_safe("She debuted in [[Arc 4]] as a supporting character.")
    assert ls.sentence_is_safe("During [[Arc 6]] she met him again.")


def test_sentence_without_arc_marker_is_kept():
    assert ls.sentence_is_safe("Echidna was the Witch of Greed.")


def test_denylist_terms_kill_the_sentence():
    for term in ("Pandora", "Hector", "Vollachia", "Sphinx", "Vincent Abellux"):
        assert not ls.sentence_is_safe(f"She spoke with {term} about it."), term


def test_the_echidna_parents_reveal_is_blocked():
    """O caso concreto que motivou o módulo: revelação do arco 10."""
    raw = ("Echidna is the daughter of the Warlock of Melancholy, [[Hector]], "
           "and the Witch of Vainglory, [[Pandora]]. Unlike any other Witches, "
           "she was the only person who was born as a Witch.")
    out = ls.filter_text(raw)
    assert "Hector" not in out
    assert "Pandora" not in out
    assert "born as a Witch" in out


def test_filter_text_cuts_at_the_character_limit():
    raw = "Frase segura. " * 200
    out = ls.filter_text(raw, max_chars=120)
    assert len(out) <= 130


def test_filter_text_removes_wiki_markup():
    raw = "'''Echidna''' was the [[Witch of Greed|Bruxa da Ganância]].<ref>Arc 4</ref>"
    out = ls.filter_text(raw)
    assert "'''" not in out
    assert "[[" not in out
    assert "<ref>" not in out
    assert "Echidna" in out


def test_filter_text_drops_japanese():
    out = ls.filter_text("Echidna (エキドナ) was the Witch of Greed.")
    assert "エキドナ" not in out
    assert "Witch of Greed" in out


def test_filter_text_drops_section_headers_leftover():
    out = ls.filter_text("==Appearance== Echidna had white hair.")
    assert "==" not in out
    assert "white hair" in out


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------

def test_cache_avoids_a_second_request(monkeypatch):
    calls = []

    def fake_search_pages(query, limit=3):
        calls.append(query)
        return ["Echidna"]

    def fake_collect(title, max_chars=900):
        return "Echidna was the Witch of Greed."

    monkeypatch.setattr(ls, "search_pages", fake_search_pages)
    monkeypatch.setattr(ls, "collect", fake_collect)
    ls.clear_cache()

    first = ls.lore_search("quem é a echidna")
    second = ls.lore_search("quem é a echidna")
    assert first == second
    assert len(calls) == 1, "a segunda consulta deve vir do cache"


def test_empty_query_returns_nothing(monkeypatch):
    monkeypatch.setattr(ls, "search_pages", lambda *a, **k: ["X"])
    assert ls.lore_search("   ") == ""


def test_search_failure_returns_empty(monkeypatch):
    def boom(*args, **kwargs):
        raise OSError("sem internet")

    monkeypatch.setattr(ls, "search_pages", boom)
    ls.clear_cache()
    assert ls.lore_search("qualquer coisa") == ""


# ---------------------------------------------------------------------------
# Prompt de busca
# ---------------------------------------------------------------------------

def test_search_prompt_tells_her_it_is_not_her_speech():
    import character_voice as cv
    prompt = cv.echidna_search_prompt("Echidna was the Witch of Greed.").casefold()
    assert "não é sua fala" in prompt
    assert "material" in prompt


def test_search_prompt_is_empty_without_material():
    import character_voice as cv
    assert cv.echidna_search_prompt("") == ""
    assert cv.echidna_search_prompt("   ") == ""


# ---------------------------------------------------------------------------
# Só pergunta dispara busca
# ---------------------------------------------------------------------------

def test_real_questions_trigger_a_search():
    for msg in (
        "quem é a Shaula?",
        "me conta do Santuário",
        "o que é a Autoridade",
        "Beatriz existe?",
        "fala sobre a Echidna",
        "será que a Rem gosta dele",
        "explica o Livro da Sabedoria",
    ):
        assert ls.is_question(msg), msg


def test_small_talk_does_not_trigger_a_search():
    for msg in (
        "oi", "kkkk", "bom dia Echidna", "tudo certo por aí",
        "a Shaula é legal", "eu gosto de chá", "", "   ",
    ):
        assert not ls.is_question(msg), msg


def test_question_mark_alone_is_enough():
    assert ls.is_question("e aí?")


def test_lore_term_plus_request_counts_as_question():
    assert ls.is_question("me fala da beatrice")
    assert ls.is_question("sabe quem é o puck")


def test_lore_term_alone_is_not_a_question():
    """Falar de um personagem não é pedir informação sobre ele."""
    assert not ls.is_question("a beatrice é chata")
