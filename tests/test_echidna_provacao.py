"""A Provação: três escolhas contraditórias e uma recompensa que é memória."""
import echidna_provacao as pv


# ---------------------------------------------------------------------------
# As três
# ---------------------------------------------------------------------------

def test_three_trials_in_order():
    assert pv.TRIALS == ("passado", "presente", "futuro")
    assert pv.next_trial([]) == "passado"
    assert pv.next_trial(["passado"]) == "presente"
    assert pv.next_trial(["passado", "presente"]) == "futuro"
    assert pv.next_trial(["passado", "presente", "futuro"]) == ""
    assert pv.is_complete(["passado", "presente", "futuro"])


def test_every_trial_has_three_options():
    for chave in pv.TRIALS:
        opcoes = pv.options(chave)
        assert len(opcoes) == 3, chave
        for identificador, rotulo in opcoes:
            assert identificador and rotulo, chave


def test_every_option_reveals_something():
    """Cada escolha vira uma observação dela. Nenhuma pode ficar vazia."""
    for chave in pv.TRIALS:
        for identificador, _rotulo in pv.options(chave):
            texto, categoria = pv.observation_from_choice(chave, identificador)
            assert texto, f"{chave}/{identificador}"
            assert categoria, f"{chave}/{identificador}"


def test_every_trial_has_an_opening():
    for chave in pv.TRIALS:
        assert len(pv.opening(chave)) > 100, chave
        assert pv.trial_title(chave), chave


def test_trials_are_difficult_not_trivia():
    """Nenhuma pergunta de lore: são escolhas morais, sem resposta certa."""
    for chave in pv.TRIALS:
        texto = pv.opening(chave).casefold()
        for palavra in ("arc", "capítulo", "episódio", "quem é", "qual o nome"):
            assert palavra not in texto, chave


# ---------------------------------------------------------------------------
# A resposta
# ---------------------------------------------------------------------------

def test_resolve_by_number_letter_and_text():
    assert pv.resolve_choice("passado", "1") == "apagar"
    assert pv.resolve_choice("passado", "2") == "nao_apagar"
    assert pv.resolve_choice("passado", "a") == "apagar"
    assert pv.resolve_choice("passado", "b") == "nao_apagar"
    rotulo = pv.options("passado")[2][1]
    assert pv.resolve_choice("passado", rotulo) == "perguntar"


def test_resolve_rejects_nonsense():
    for texto in ("", "oi", "9", "z", "não sei", "acho que sim"):
        assert pv.resolve_choice("passado", texto) == "", texto


def test_resolve_does_not_accept_a_fragment():
    """\"não\" não pode virar \"não apago\" por acidente."""
    assert pv.resolve_choice("passado", "não") == ""


def test_formatting_lists_the_options():
    texto = pv.format_trial("presente", 2)
    assert "presente" in texto.casefold()
    assert "2 de 3" in texto
    assert "`1`" in texto and "`3`" in texto
    assert "não existe resposta certa" in texto.casefold()


# ---------------------------------------------------------------------------
# A contradição
# ---------------------------------------------------------------------------

def test_contradiction_is_found_across_trials():
    texto = pv.contradiction({"passado": "apagar", "presente": "amado"})
    assert "sem perguntar" in texto


def test_contradiction_is_symmetric():
    a = pv.contradiction({"passado": "apagar", "presente": "amado"})
    b = pv.contradiction({"presente": "apagar", "passado": "amado"})
    assert a == b


def test_no_contradiction_is_possible():
    """Escolhas coerentes não geram contradição — e tudo bem."""
    texto = pv.contradiction(
        {"passado": "perguntar", "presente": "amado", "futuro": "verdade"}
    )
    assert texto == ""


def test_the_contradiction_appears_in_the_closing():
    texto = pv.closing("", {"passado": "apagar", "presente": "amado",
                            "futuro": "verdade"})
    assert "sem perguntar" in texto
    assert "Você passou" in texto


# ---------------------------------------------------------------------------
# A recompensa
# ---------------------------------------------------------------------------

def test_reward_is_memory_not_money():
    texto = pv.recompensa("Ana", {})
    assert "Ana" in texto
    assert "xícara" in texto
    assert "pergunta" in texto.casefold()
    for proibido in ("moeda", "ponto", "xp", "nível"):
        assert proibido not in texto.casefold()


def test_reward_mentions_the_single_question():
    assert "uma pergunta" in pv.reward_line().casefold()
    assert "uma vez" in pv.reward_line().casefold()


def test_closing_works_without_a_name():
    texto = pv.closing("", {"passado": "apagar", "presente": "amado",
                            "futuro": "verdade"})
    assert texto.startswith("No passado")
    assert "\n\n\n" not in texto


# ---------------------------------------------------------------------------
# O comando e o fluxo
# ---------------------------------------------------------------------------

def test_provacao_is_echidna_only():
    import slash_commands as sc
    callbacks = sc._build_character_commands("echidna", {})
    assert "provacao" in callbacks
    assert "pergunta_final" in callbacks
    for personagem in ("rem", "ram"):
        outro = sc._build_character_commands(personagem, {})
        assert "provacao" not in outro
        assert "pergunta_final" not in outro


def test_provacao_costs_no_ai():
    """As três provações são texto pronto: só a recompensa usa IA."""
    import inspect
    import slash_commands as sc
    fonte = inspect.getsource(sc._build_character_commands)
    inicio = fonte.index("async def provacao")
    fim = fonte.index("async def pergunta_final", inicio)
    assert "call_ai" not in fonte[inicio:fim]


def test_the_reward_question_uses_ai_once():
    import inspect
    import slash_commands as sc
    fonte = inspect.getsource(sc._build_character_commands)
    inicio = fonte.index("async def pergunta_final")
    fim = fonte.index("async def conselho_todas", inicio)
    bloco = fonte[inicio:fim]
    assert "call_ai" in bloco
    assert "mark_final_question_used" in bloco
    assert "final_question_used" in bloco


class _Mem:
    def __init__(self):
        self.estado = {"current_trial": "passado", "choices": {},
                       "completed_at": None, "final_question_used": False}
        self.observacoes = []

    def get_provacao(self, uid):
        return dict(self.estado)

    def save_provacao(self, uid, **campos):
        for chave, valor in campos.items():
            if valor is not None:
                self.estado[chave] = valor

    def save_observation(self, uid, texto, subject="", category="geral"):
        self.observacoes.append((texto, category))


def _ctx():
    mem = _Mem()
    return {"memory_echidna": mem, "echidna_message_counts": {}}, mem


def test_answering_moves_to_the_next_trial():
    import bot_echidna
    ctx, mem = _ctx()
    saida = bot_echidna._check_provacao(ctx, "1", "1")
    assert mem.estado["choices"]["passado"] == "apagar"
    assert mem.estado["current_trial"] == "presente"
    assert "presente" in saida.casefold()


def test_each_choice_becomes_an_observation():
    import bot_echidna
    ctx, mem = _ctx()
    bot_echidna._check_provacao(ctx, "1", "1")
    assert mem.observacoes
    assert mem.observacoes[0][0]


def test_the_third_choice_completes_and_rewards():
    import bot_echidna
    ctx, mem = _ctx()
    mem.estado["current_trial"] = "futuro"
    mem.estado["choices"] = {"passado": "apagar", "presente": "amado"}
    saida = bot_echidna._check_provacao(ctx, "1", "1")
    assert mem.estado["completed_at"]
    assert mem.estado["current_trial"] == ""
    assert "Você passou" in saida
    assert "sem perguntar" in saida, "a contradição deve aparecer no fecho"


def test_no_open_trial_does_nothing():
    import bot_echidna
    ctx, mem = _ctx()
    mem.estado["current_trial"] = ""
    assert bot_echidna._check_provacao(ctx, "1", "1") is None


def test_invalid_answer_asks_again_without_punishing():
    import bot_echidna
    ctx, mem = _ctx()
    saida = bot_echidna._check_provacao(ctx, "1", "sei lá")
    assert mem.estado["current_trial"] == "passado"
    assert mem.estado["choices"] == {}
    assert "número" in saida


def test_provacao_is_checked_before_the_ai():
    import inspect
    import bot_echidna
    fonte = inspect.getsource(bot_echidna.handle_echidna_message)
    assert fonte.index("_check_provacao") < fonte.index("generate_echidna_response")


def test_a_completed_provacao_cannot_be_repeated():
    """Passar duas vezes seria ganhar a recompensa duas vezes."""
    import inspect
    import slash_commands as sc
    fonte = inspect.getsource(sc._build_character_commands)
    inicio = fonte.index("async def provacao")
    bloco = fonte[inicio:fonte.index("async def pergunta_final", inicio)]
    assert "completed_at" in bloco
    assert "Não se repete" in bloco or "não se repete" in bloco
