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
    """A resposta certa depende da pergunta — não é sempre a primeira."""
    pergunta = qz.questions_for("facil")[0]
    certa = qz.correct_index(pergunta) + 1
    errada = 2 if certa == 1 else 1
    assert qz.evaluate(pergunta, str(certa)) is True
    assert qz.evaluate(pergunta, str(errada)) is False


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


def test_the_right_answer_is_not_always_first():
    """O bug que o usuário achou: com tudo em índice 0, responder "1" sempre
    acertava e o quiz não media nada."""
    for dificuldade in qz.DIFFICULTIES:
        indices = [qz.correct_index(q) for q in qz.questions_for(dificuldade)]
        assert len(set(indices)) >= 3, f"{dificuldade} concentra a correta"
        assert indices.count(0) < len(indices) * 0.5, dificuldade


def test_answering_one_does_not_always_win():
    """Acertar sempre '1' tem que dar errado em pelo menos metade das perguntas."""
    for dificuldade in qz.DIFFICULTIES:
        perguntas = qz.questions_for(dificuldade)
        acertos = sum(1 for q in perguntas if qz.evaluate(q, "1"))
        assert acertos <= len(perguntas) * 0.5, dificuldade


def test_stop_words_are_short_only():
    for palavra in ("parar", "PARAR", "chega", "sair", "desisto"):
        assert qz.is_stop_word(palavra), palavra
    for frase in ("vou parar de jogar depois", "oi", "1", "quero continuar"):
        assert not qz.is_stop_word(frase), frase


# ---------------------------------------------------------------------------
# A sessão continua sozinha
# ---------------------------------------------------------------------------

class _Mem:
    """Memória falsa: guarda o estado do quiz em memória."""
    def __init__(self):
        self.estado = {
            "difficulty": "facil", "correct": 0, "wrong": 0, "streak": 0,
            "best_streak": 0, "seen": [], "asked_question": None,
        }

    def get_quiz(self, uid):
        return dict(self.estado)

    def save_quiz(self, uid, **campos):
        for chave, valor in campos.items():
            if valor is not None:
                self.estado[chave] = valor
        return self.estado


def _sessao():
    import bot_echidna
    mem = _Mem()
    ctx = {"memory_echidna": mem, "echidna_message_counts": {}}
    pergunta = qz.pick_question("facil", [])
    mem.estado["asked_question"] = pergunta[0]
    return bot_echidna, ctx, mem, pergunta


def test_a_right_answer_brings_the_next_question():
    """O ponto do pedido: não precisa digitar /questionar de novo."""
    bot, ctx, mem, pergunta = _sessao()
    certa = str(qz.correct_index(pergunta) + 1)
    saida = bot._check_quiz_answer(ctx, "1", certa)
    assert saida
    assert "`1`" in saida, "a próxima pergunta não veio"
    assert mem.estado["asked_question"] not in (None, "")


def test_a_wrong_answer_also_brings_the_next_question():
    bot, ctx, mem, pergunta = _sessao()
    errada = "2" if qz.correct_index(pergunta) == 0 else "1"
    saida = bot._check_quiz_answer(ctx, "1", errada)
    assert "A resposta certa" in saida or "Errado" in saida or "Não é isso" in saida
    assert mem.estado["asked_question"] not in (None, "")


def test_stop_word_ends_the_session():
    bot, ctx, mem, _pergunta = _sessao()
    saida = bot._check_quiz_answer(ctx, "1", "parar")
    assert "Encerramos" in saida
    assert mem.estado["asked_question"] == ""


def test_session_ends_with_an_empty_string_not_none():
    """None é descartado no upsert e a sessão nunca terminaria."""
    bot, ctx, mem, _pergunta = _sessao()
    bot._check_quiz_answer(ctx, "1", "parar")
    assert mem.estado["asked_question"] == ""


def test_casual_message_does_not_end_the_session():
    """Falar outra coisa não é desistir: ela lembra que a pergunta continua."""
    bot, ctx, mem, pergunta = _sessao()
    saida = bot._check_quiz_answer(ctx, "1", "oi, tudo bem?")
    assert "continua de pé" in saida
    assert mem.estado["asked_question"] == pergunta[0]


def test_no_open_question_means_nothing_happens():
    bot, ctx, mem, _pergunta = _sessao()
    mem.estado["asked_question"] = ""
    assert bot._check_quiz_answer(ctx, "1", "1") is None


def test_promotion_shows_up_in_the_same_reply():
    bot, ctx, mem, pergunta = _sessao()
    certa = str(qz.correct_index(pergunta) + 1)
    bot._check_quiz_answer(ctx, "1", certa)
    proxima = next(q for q in qz.questions_for("facil")
                   if q[0] == mem.estado["asked_question"])
    saida = bot._check_quiz_answer(
        ctx, "1", str(qz.correct_index(proxima) + 1)
    )
    assert mem.estado["difficulty"] == "media"
    assert "Subi o nível" in saida


def test_quiz_has_a_stop_button():
    import inspect
    import slash_commands as sc
    fonte = inspect.getsource(sc._build_character_commands)
    assert "Parar" in fonte
    assert 'asked_question=""' in fonte
