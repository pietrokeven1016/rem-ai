"""Echidna: bruxas, castelo, chá, omissão, experimento, observações e imagem."""
import datetime

import echidna_lore as el


# ---------------------------------------------------------------------------
# As outras bruxas
# ---------------------------------------------------------------------------

def test_every_witch_has_its_own_voice():
    """Se todas falassem igual, o /conselho não valeria nada."""
    for witch in el.WITCH_ORDER:
        data = el.WITCHES[witch]
        assert data["name"] and data["title"] and data["voice"]
        assert data["takes"], witch
        assert data["generic"], witch


def test_the_six_witches_are_all_there():
    assert set(el.WITCH_ORDER) == {
        "satella", "minerva", "daphne", "typhon", "carmilla", "sekhmet"
    }


def test_witch_answers_by_topic():
    for witch in el.WITCH_ORDER:
        for topic in ("amor", "medo", "morte", "poder"):
            assert el.witch_take(witch, topic), (witch, topic)


def test_daphne_speaks_in_the_third_person():
    """Marca registrada da personagem — se ela falar 'eu', não é Daphne."""
    texto = el.witch_take("daphne", "amor")
    assert "Daphne" in texto
    assert " eu " not in texto.casefold()


def test_typhon_calls_echidna_dona():
    assert "Dona" in el.witch_take("typhon", "geral")


def test_minerva_is_loud():
    """Ela grita em pelo menos uma resposta — é o tempero da personagem."""
    textos = [el.witch_take("minerva", t) for t in ("amor", "medo", "morte", "poder")]
    assert any("!" in t for t in textos)


def test_council_has_all_witches_and_her_verdict():
    texto = el.council("Devo contar?", topic="amor")
    for witch in el.WITCH_ORDER:
        assert el.WITCHES[witch]["name"] in texto
    assert "Echidna" in texto
    assert "Sobre:" in texto


def test_council_picks_a_topic_when_none_is_given():
    texto = el.council("qualquer coisa")
    assert texto
    assert "Echidna" in texto


def test_council_works_without_a_question():
    texto = el.council("", topic="poder")
    assert "Sobre:" not in texto
    assert "Echidna" in texto


def test_unknown_witch_returns_nothing():
    assert el.witch_take("nao_existe", "amor") == ""


# ---------------------------------------------------------------------------
# Castelo dos Sonhos
# ---------------------------------------------------------------------------

def test_castle_period_by_the_clock():
    assert el.castle_period(datetime.datetime(2026, 1, 1, 9)) == "manha"
    assert el.castle_period(datetime.datetime(2026, 1, 1, 15)) == "tarde"
    assert el.castle_period(datetime.datetime(2026, 1, 1, 21)) == "noite"
    assert el.castle_period(datetime.datetime(2026, 1, 1, 3)) == "madrugada"


def test_castle_context_changes_with_the_period():
    manha = el.castle_context("manha")
    noite = el.castle_context("noite")
    assert manha != noite
    assert "Castelo" in manha


def test_castle_comments_after_a_long_silence():
    texto = el.castle_context("noite", quiet_hours=30)
    assert "30 horas" in texto
    assert el.castle_context("noite", quiet_hours=1) != texto


# ---------------------------------------------------------------------------
# O chá
# ---------------------------------------------------------------------------

def test_tea_offer_and_reply():
    assert el.tea_offer(chooser=lambda x: x[0]) in el.TEA_OFFER_LINES
    assert el.tea_reply(True, chooser=lambda x: x[0]) in el.TEA_ACCEPT_LINES
    assert el.tea_reply(False, chooser=lambda x: x[0]) in el.TEA_REFUSE_LINES


def test_tea_state_changes_the_prompt():
    assert el.tea_context(0, 0, "") == ""
    assert "aceitou" in el.tea_context(3, 0, "accepted").casefold()
    assert "recusa" in el.tea_context(0, 3, "refused").casefold()


# ---------------------------------------------------------------------------
# Mentira por omissão
# ---------------------------------------------------------------------------

def test_omission_hides_the_second_half():
    bloco = el.omission_context("beatrice").casefold()
    assert "responda pela metade" in bloco
    assert "não diga o resto" in bloco


def test_omission_is_hinted_by_the_right_words():
    assert el.omission_hinted("então você deixou a beatrice esperando", "beatrice")
    assert not el.omission_hinted("bom dia, tudo bem", "beatrice")


def test_omission_reveal_admits_the_gap():
    texto = el.omission_reveal("beatrice")
    assert "Você notou" in texto
    assert "esperar" in texto.casefold()


def test_unknown_omission_topic_is_safe():
    assert el.omission_context("nao_existe") == ""
    assert el.omission_reveal("nao_existe") == ""


def test_pick_omission_respects_the_chance():
    assert el.pick_omission("x", chance=0.0) == ""
    assert el.pick_omission("x", chance=1.0) in el.OMISSION_TOPICS


# ---------------------------------------------------------------------------
# Observações: conclusões, não memórias
# ---------------------------------------------------------------------------

def test_signal_generates_an_observation():
    achados = el.observations_from_message("desculpa incomodar")
    assert achados
    assert "desculpa" in achados[0][0].casefold()


def test_lore_question_generates_an_interest_observation():
    achados = el.observations_from_message("quem é a beatrice?")
    categorias = [c for _t, c, _s in achados]
    assert "interesse" in categorias


def test_neutral_message_generates_nothing():
    assert el.observations_from_message("oi tudo bem") == []


def test_observations_context_is_about_conclusions():
    bloco = el.observations_context([
        {"observation": "Pede desculpa antes de ser acusado.",
         "confidence": 70, "times_seen": 1},
        {"observation": "Não gosta de chá.", "confidence": 55, "times_seen": 3},
    ])
    assert "concluiu" in bloco.casefold()
    assert "confirmado 3x" in bloco
    assert "certeza alta" in bloco


def test_no_observations_means_no_block():
    assert el.observations_context([]) == ""


# ---------------------------------------------------------------------------
# Experimentos
# ---------------------------------------------------------------------------

def test_every_test_has_question_and_theme():
    for key in el.TEST_THEMES:
        assert el.test_question(key)
        assert el.test_theme(key)


def test_test_context_asks_without_saying_it_is_a_test():
    bloco = el.test_context("morte").casefold()
    assert "não diga que é um teste" in bloco
    assert "morre amanhã" in bloco


def test_pick_test_avoids_repeats():
    assert el.pick_test(exclude=tuple(el.TEST_THEMES) ) in el.TEST_THEMES


def test_experiment_report_lists_answers():
    texto = el.experiment_report([
        {"question": "O que faria hoje?", "answer": "Nada diferente."},
    ])
    assert "Respostas coletadas" in texto
    assert "Nada diferente" in texto


def test_experiment_report_is_honest_when_empty():
    assert "Ainda não coletei nada" in el.experiment_report([])


# ---------------------------------------------------------------------------
# Carta
# ---------------------------------------------------------------------------

def test_letter_ends_with_just_an_initial():
    texto = el.letter_body("Pietro", "a saudade")
    assert texto.rstrip().endswith("E.")
    assert "Pietro" not in texto


def test_letter_uses_an_observation_when_there_is_one():
    texto = el.letter_body("Pietro", "", ["ele fala de si na terceira pessoa."])
    assert "reparei em uma coisa sobre você" in texto


def test_letter_without_topic_still_works():
    assert el.letter_body("Pietro") .rstrip().endswith("E.")


# ---------------------------------------------------------------------------
# Imagem
# ---------------------------------------------------------------------------

def test_image_attachment_is_described():
    import bot_echidna as be

    class Anexo:
        filename = "fanart.png"
        content_type = "image/png"
        size = 204_800
        description = "um desenho dela com chá"

    class Msg:
        attachments = [Anexo()]

    nota = be._describe_image(Msg())
    assert "fanart.png" in nota
    assert "200 KB" in nota
    assert "um desenho dela com chá" in nota


def test_non_image_attachment_is_noted_as_file():
    import bot_echidna as be

    class Anexo:
        filename = "doc.pdf"
        content_type = "application/pdf"
        size = 1024
        description = ""

    class Msg:
        attachments = [Anexo()]

    nota = be._describe_image(Msg())
    assert "arquivo enviado" in nota
    assert "imagem" not in nota


def test_no_attachment_means_no_note():
    import bot_echidna as be

    class Msg:
        attachments = []

    assert be._describe_image(Msg()) == ""


# ---------------------------------------------------------------------------
# Falar SOBRE alguém
# ---------------------------------------------------------------------------

def test_talking_about_someone_is_not_talking_with_them():
    """'o João disse que você é assustadora' é conversa com ela."""
    import bot_echidna as be

    class Msg:
        content = "o João disse que você é assustadora"

    assert be._is_talking_about_someone(Msg(), {}) is True


def test_plain_greeting_to_another_person_is_not():
    import bot_echidna as be

    class Msg:
        content = "e aí Joao, tudo certo"

    assert be._is_talking_about_someone(Msg(), {}) is False


# ---------------------------------------------------------------------------
# /conselho: consultar uma bruxa pelo nome, com resposta de IA
# ---------------------------------------------------------------------------

def test_every_witch_can_be_resolved_by_name():
    for witch in el.WITCH_ORDER:
        assert el.resolve_witch(el.WITCHES[witch]["name"]) == witch


def test_witch_aliases_work():
    assert el.resolve_witch("inveja") == "satella"
    assert el.resolve_witch("Satella") == "satella"
    assert el.resolve_witch("dafne") == "daphne"
    assert el.resolve_witch("preguiça") == "sekhmet"
    assert el.resolve_witch("luxuria") == "carmilla"


def test_unknown_witch_resolves_to_nothing():
    assert el.resolve_witch("zeus") == ""
    assert el.resolve_witch("") == ""


def test_reply_is_prefixed_with_her_name():
    """Formato pedido: 'Satella: ...' antes da resposta."""
    texto = el.format_witch_reply("satella", "Eu não sou malvada.")
    assert texto.startswith("**Satella:**")
    assert "Eu não sou malvada." in texto


def test_reply_prefix_uses_the_display_name_not_the_key():
    texto = el.format_witch_reply("sekhmet", "Tanto faz.")
    assert "**Sekhmet:**" in texto
    assert "**sekhmet:**" not in texto


def test_witch_persona_forbids_imitating_echidna():
    """Se ela soasse como a Echidna, consultar seis bruxas seria a mesma coisa."""
    persona = el.witch_persona("minerva").casefold()
    assert "você não é a echidna" in persona
    assert "arco 6" in persona


def test_witch_persona_carries_her_own_voice():
    assert "grita" in el.witch_persona("minerva").casefold() or \
           "indignada" in el.witch_persona("minerva").casefold()
    assert "terceira pessoa" in el.witch_persona("daphne").casefold()


def test_witch_prompt_includes_the_question_and_the_asker():
    texto = el.witch_prompt("satella", "você é uma bruxa malvada?", "Pietro")
    assert "Pietro perguntou" in texto
    assert "você é uma bruxa malvada?" in texto
    assert "Satella" in texto


def test_witch_prompt_without_asker():
    texto = el.witch_prompt("daphne", "o que é fome?")
    assert "alguém perguntou" in texto


def test_witch_persona_of_unknown_witch_is_empty():
    assert el.witch_persona("zeus") == ""
    assert el.witch_prompt("zeus", "oi") == ""
    assert el.format_witch_reply("zeus", "oi") == ""


def test_witch_choices_lists_all_six():
    assert len(el.witch_choices()) == 6
    assert "Satella" in el.witch_choices()


# ---------------------------------------------------------------------------
# /conselho: escolher no menu, não digitar
# ---------------------------------------------------------------------------

def test_each_witch_has_its_own_command():
    """/satella, /minerva... — o Discord não deixa escolher em menu antes de
    digitar a pergunta, então cada bruxa ganha um comando."""
    import slash_commands as sc
    callbacks = sc._build_character_commands("echidna", {})
    for witch in el.WITCH_ORDER:
        assert witch in callbacks, witch
        assert witch in sc.DESCRIPTIONS, witch


def test_only_echidna_has_the_witch_commands():
    import slash_commands as sc
    for character in ("rem", "ram"):
        callbacks = sc._build_character_commands(character, {})
        for witch in el.WITCH_ORDER:
            assert witch not in callbacks


def test_council_offers_a_menu_of_the_six():
    """O /conselho sem bruxa abre um seletor com as seis."""
    import inspect
    import slash_commands as sc
    fonte = inspect.getsource(sc._build_character_commands)
    assert "discord.ui.Select" in fonte
    assert "Qual bruxa você quer consultar?" in fonte


def test_council_has_no_free_text_witch_parameter():
    """Não dá mais para digitar o nome errado: o parâmetro saiu."""
    import inspect
    import slash_commands as sc
    fonte = inspect.getsource(sc._build_character_commands)
    trecho = fonte[fonte.index("async def conselho("):]
    assinatura = trecho[:trecho.index(")")]
    assert "bruxa" not in assinatura
    assert "pergunta" in assinatura


# ---------------------------------------------------------------------------
# O clique no menu tem que responder de verdade
# ---------------------------------------------------------------------------

def _menu_harness(monkeypatch, resposta_ia):
    """Monta o /conselho e devolve (view, classe de Interaction falsa)."""
    import asyncio
    import sys
    import types

    falso = types.ModuleType("providers")
    falso.call_ai = resposta_ia
    monkeypatch.setitem(sys.modules, "providers", falso)

    import slash_commands as sc

    class Resp:
        def __init__(self, log): self.log = log
        async def defer(self, ephemeral=False): self.log.append(("defer", ephemeral))
        def is_done(self): return True

    class Follow:
        def __init__(self, log): self.log = log
        async def send(self, content=None, view=None, **k):
            self.log.append(("send", str(content), k.get("ephemeral")))

    class User:
        id = 928304614594449459
        display_name = "Pietro"
        name = "pietro"

    class Inter:
        def __init__(self):
            self.log = []
            self.response = Resp(self.log)
            self.followup = Follow(self.log)
            self.user = User()
            self.data = {"values": ["satella"]}

    callbacks = sc._build_character_commands("echidna", {"echidna_message_counts": {}})
    capturado = {}
    abertura = Inter()

    async def send(content=None, view=None, **k):
        capturado["view"] = view
        capturado["texto"] = str(content)

    abertura.followup.send = send

    async def _abrir():
        await callbacks["conselho"](abertura, "vc é malvada?")

    asyncio.new_event_loop().run_until_complete(_abrir())
    return capturado["view"], Inter


def test_clicking_the_menu_answers(monkeypatch):
    """O clique tem que produzir uma mensagem — antes ele dava defer duas
    vezes, InteractionResponded era engolido pelo on_error e nada aparecia."""
    import asyncio
    view, Inter = _menu_harness(monkeypatch, lambda *a, **k: "Eu não sou malvada.")
    item = view.children[0]
    clique = Inter()
    clique.data = {"values": ["satella"], "custom_id": item.custom_id,
                   "component_type": 3}
    asyncio.new_event_loop().run_until_complete(view._scheduled_task(item, clique))
    textos = [e[1] for e in clique.log if e[0] == "send"]
    assert textos, "o clique não respondeu nada"
    assert "**Satella:**" in textos[0]


def test_the_click_defers_only_once(monkeypatch):
    """Dois defer = InteractionResponded = clique mudo."""
    import asyncio
    view, Inter = _menu_harness(monkeypatch, lambda *a, **k: "Tanto faz.")
    item = view.children[0]
    clique = Inter()
    clique.data = {"values": ["sekhmet"], "custom_id": item.custom_id,
                   "component_type": 3}
    asyncio.new_event_loop().run_until_complete(view._scheduled_task(item, clique))
    defers = [e for e in clique.log if e[0] == "defer"]
    assert len(defers) == 1, f"defer dado {len(defers)} vezes"


def test_menu_errors_are_logged(monkeypatch, capsys):
    """Um erro no clique não pode sumir: o on_error padrão não imprime nada."""
    import asyncio

    def explode(*a, **k):
        raise RuntimeError("provedor fora do ar")
    def explode(*a, **k):
        raise RuntimeError("provedor fora do ar")

    view, Inter = _menu_harness(monkeypatch, explode)
    item = view.children[0]
    clique = Inter()
    clique.data = {"values": ["satella"], "custom_id": item.custom_id,
                   "component_type": 3}
    asyncio.new_event_loop().run_until_complete(view._scheduled_task(item, clique))
    # O corpo do comando já trata a falha de IA e responde "nenhuma delas
    # respondeu"; o log tem que dizer o motivo, não só o tipo do erro.
    saida = capsys.readouterr().out
    assert "[CONSELHO]" in saida
    assert "provedor fora do ar" in saida
    textos = [e[1] for e in clique.log if e[0] == "send"]
    assert textos and "Castelo está longe" in textos[0]


# ---------------------------------------------------------------------------
# A figurinha dela tomando chá
# ---------------------------------------------------------------------------

def test_echidna_has_her_own_sticker():
    import stickers
    assert stickers.ECHIDNA_STICKER_ID == 1582885159105994903


def test_each_character_sends_its_own_sticker():
    """Um dicionário errado aqui manda a figurinha da Rem no canal da Echidna."""
    import inspect
    import stickers
    fonte = inspect.getsource(stickers.StickerManager.send)
    for key in ("rem", "ram", "echidna"):
        assert f'"{key}"' in fonte


def test_sticker_ids_are_distinct():
    import stickers
    ids = {
        stickers.REM_STICKER_ID,
        stickers.RAM_STICKER_ID,
        stickers.ECHIDNA_STICKER_ID,
    }
    assert len(ids) == 3


def test_prompt_tells_her_when_to_use_the_sticker():
    """Sem regra, o modelo marca use_sticker em tudo ou em nada."""
    import inspect
    import main
    fonte = inspect.getsource(main.generate_echidna_response)
    assert "QUANDO USAR A FIGURINHA" in fonte
    assert "Na dúvida, false" in fonte


# ---------------------------------------------------------------------------
# O chá: ela oferece por conta própria
# ---------------------------------------------------------------------------

def test_tea_offer_every_five_messages():
    ofertas = [n for n in range(1, 21) if el.should_offer_tea(n, 0, 0, 0)]
    assert ofertas == [5, 10, 15, 20]


def test_no_offer_before_the_fifth_message():
    assert not el.should_offer_tea(4, 0, 0, 0)


def test_no_offer_for_someone_who_always_accepts():
    """Quem já está com a xícara na mão não precisa ser convidado de novo."""
    assert not el.should_offer_tea(10, 4, 3, 0)


def test_offer_returns_for_someone_who_refused():
    assert el.should_offer_tea(10, 3, 0, 3)


def test_offer_text_is_fixed_and_short():
    """O oferecimento vem do código: sai igual sempre e o registro sabe que houve."""
    texto = el.tea_offer(chooser=lambda x: x[0])
    assert texto in el.TEA_OFFER_LINES
    assert len(texto) < 120


# ---------------------------------------------------------------------------
# Ela analisando: a mesma figurinha, outro motivo
# ---------------------------------------------------------------------------

def test_analysis_request_is_detected():
    for frase in ("o que você acha dela?", "isso faz sentido?",
                  "devo contar?", "me diz o que fazer"):
        assert el.is_analysis_request(frase), frase


def test_casual_message_is_not_analysis():
    for frase in ("oi", "bom dia", "kkkk", "quem é a shaula?"):
        assert not el.is_analysis_request(frase), frase


def test_analysis_context_asks_for_the_sticker():
    bloco = el.analysis_context()
    assert "use_sticker" in bloco
    assert "analisando" in bloco.casefold()


def test_prompt_allows_the_sticker_when_analysing():
    """A figurinha tem dois motivos: esperar e analisar."""
    import inspect
    import main
    fonte = inspect.getsource(main.generate_echidna_response)
    assert "pediu um julgamento" in fonte.casefold()
    assert "OFEREÇA O CHÁ NESTA RESPOSTA" in fonte
