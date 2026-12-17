"""O /questionar: perguntas de Re:Zero até o arco 6, por dificuldade."""
import echidna_quiz as qz


def test_three_difficulties():
    assert qz.DIFFICULTIES == ("facil", "media", "dificil")


def test_every_difficulty_has_questions():
    for dificuldade in qz.DIFFICULTIES:
        assert len(qz.questions_for(dificuldade)) >= 10, dificuldade


def test_every_question_has_a_valid_correct_answer():
    for dificuldade in qz.DIFFICULTIES:
        for pergunta in qz.questions_for(dificuldade):
            identificador, enunciado, opcoes, correta = pergunta
            assert identificador
            assert enunciado.endswith("?") or enunciado.endswith(".")
            assert len(opcoes) >= 3, identificador
            assert 0 <= correta < len(opcoes), identificador
            assert len(set(opcoes)) == len(opcoes), identificador


def test_question_ids_are_unique_across_levels():
    ids = [q[0] for d in qz.DIFFICULTIES for q in qz.questions_for(d)]
    assert len(ids) == len(set(ids))


def test_nothing_after_arc_6():
    """Uma pergunta do arco 7 estragaria tudo — e o quiz é o pior lugar."""
    proibidos = (
        "vollachia", "lupugana", "chaosflame", "garkla", "vincent abellux",
        "abel lux", "prisbella", "sphinx", "plêiades", "pleiades",
        "torre das plêiades", "great calamity", "no stella no life",
    )
    for dificuldade in qz.DIFFICULTIES:
        for _i, enunciado, opcoes, _c in qz.questions_for(dificuldade):
            texto = (enunciado + " " + " ".join(opcoes)).casefold()
            for termo in proibidos:
                assert termo not in texto, f"{termo!r} em {enunciado!r}"


def test_pick_question_skips_seen_ones():
    vistas = [q[0] for q in qz.questions_for("facil")[:-1]]
    pergunta = qz.pick_question("facil", vistas)
    assert pergunta is not None
    assert pergunta[0] not in vistas


def test_pick_question_returns_none_when_exhausted():
    vistas = [q[0] for q in qz.questions_for("facil")]
    assert qz.pick_question("facil", vistas) is None


def test_parse_answer_accepts_number_letter_and_text():
    pergunta = qz.questions_for("facil")[0]
    assert qz.parse_answer("1", pergunta) == 0
    assert qz.parse_answer("a", pergunta) == 0
    assert qz.parse_answer(pergunta[2][0], pergunta) == 0


def test_parse_answer_rejects_nonsense():
    pergunta = qz.questions_for("facil")[0]
    for texto in ("", "oi", "9", "z", "não sei"):
        assert qz.parse_answer(texto, pergunta) is None, texto


def test_evaluate_marks_the_right_one():
    pergunta = qz.questions_for("facil")[0]
    assert qz.evaluate(pergunta, "1") is True
    assert qz.evaluate(pergunta, "2") is False


def test_promotion_needs_a_streak():
    """Dois acertos seguidos no fácil; três no médio."""
    assert qz.next_difficulty("facil", 1) == "facil"
    assert qz.next_difficulty("facil", 2) == "media"
    assert qz.next_difficulty("media", 2) == "media"
    assert qz.next_difficulty("media", 3) == "dificil"
    assert qz.next_difficulty("dificil", 99) == "dificil"


def test_correct_answer_builds_the_streak():
    resultado = qz.apply_result("facil", 0, 0, True)
    assert resultado["streak"] == 1
    assert resultado["difficulty"] == "facil"
    assert resultado["correct"] is True


def test_promotion_resets_the_streak():
    """Ao subir, a exigência muda: a sequência recomeça."""
    resultado = qz.apply_result("facil", 1, 1, True)
    assert resultado["difficulty"] == "media"
    assert resultado["streak"] == 0


def test_wrong_answer_takes_one_from_the_streak():
    resultado = qz.apply_result("media", 2, 2, False)
    assert resultado["streak"] == 1
    assert resultado["difficulty"] == "media"
    assert resultado["correct"] is False


def test_wrong_answer_never_goes_below_zero():
    assert qz.apply_result("facil", 0, 0, False)["streak"] == 0


def test_best_streak_is_remembered():
    resultado = qz.apply_result("facil", 1, 4, True)
    assert resultado["best_streak"] == 4


def test_reaction_on_right_does_not_reveal_the_answer():
    pergunta = qz.questions_for("facil")[0]
    texto = qz.reaction(True, pergunta, chooser=lambda x: x[0])
    assert pergunta[2][qz.correct_index(pergunta)] not in texto


def test_reaction_on_wrong_gives_the_right_answer():
    pergunta = qz.questions_for("facil")[0]
    certa = pergunta[2][qz.correct_index(pergunta)]
    texto = qz.reaction(False, pergunta, chooser=lambda x: x[0])
    assert certa in texto


def test_formatted_question_shows_numbered_options():
    pergunta = qz.questions_for("facil")[0]
    texto = qz.format_question("facil", pergunta)
    assert "Fácil" in texto
    assert "`1`" in texto
    assert pergunta[1] in texto


def test_score_line_shows_progress():
    texto = qz.score_line("media", 3, 1, 2)
    assert "3/4" in texto
    assert "Média" in texto


def test_score_line_handles_no_answers():
    assert "nenhuma pergunta" in qz.score_line("facil", 0, 0, 0)


def test_done_detects_an_exhausted_level():
    vistas = [q[0] for q in qz.questions_for("facil")]
    assert qz.is_done("facil", vistas) is True
    assert qz.is_done("facil", []) is False


# ---------------------------------------------------------------------------
# O comando e a correção
# ---------------------------------------------------------------------------

def test_questionar_is_echidna_only():
    import slash_commands as sc
    assert "questionar" in sc._build_character_commands("echidna", {})
    assert "questionar" in sc.DESCRIPTIONS
    for character in ("rem", "ram"):
        assert "questionar" not in sc._build_character_commands(character, {})


def test_aposta_and_explicar_were_removed():
    import slash_commands as sc
    for character in ("rem", "ram", "echidna"):
        callbacks = sc._build_character_commands(character, {})
        assert "aposta" not in callbacks
        assert "explicar" not in callbacks
        assert "aposta" not in sc.DESCRIPTIONS
        assert "explicar" not in sc.DESCRIPTIONS


def test_quiz_answer_is_checked_before_the_ai():
    """Se a pergunta está aberta, a mensagem é a resposta — não conversa."""
    import inspect
    import bot_echidna
    fonte = inspect.getsource(bot_echidna.handle_echidna_message)
    assert fonte.index("_check_quiz_answer") < fonte.index("generate_echidna_response")


def test_quiz_correction_does_not_call_the_ai():
    import inspect
    import bot_echidna
    fonte = inspect.getsource(bot_echidna.handle_echidna_message)
    # O bloco vai do "if quiz_feedback:" até o "return" que o encerra.
    inicio = fonte.index("if quiz_feedback:")
    fim = fonte.index("return", inicio)
    trecho = fonte[inicio:fim]
    assert "generate_echidna_response" not in trecho
    assert "_send_character_reply" in trecho
