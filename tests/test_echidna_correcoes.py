"""As correções pedidas: conselho, carta, teto, chá, experimento,
diário, aniversário e freio das bruxas."""
import re
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def _fonte(nome):
    return (RAIZ / nome).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. O "quatro respostas" do conselho
# ---------------------------------------------------------------------------

def test_verdict_counts_the_witches_actually_present():
    import echidna_lore
    texto = echidna_lore.echidna_verdict(list(echidna_lore.WITCH_ORDER), "poder")
    assert "6 respostas" in texto
    assert "quatro" not in texto


def test_verdict_with_fewer_witches():
    import echidna_lore
    texto = echidna_lore.echidna_verdict(["satella", "minerva"], "poder")
    assert "2 respostas" in texto


def test_council_todas_exists_and_costs_no_ai():
    import inspect
    import slash_commands as sc
    callbacks = sc._build_character_commands("echidna", {})
    assert "conselho_todas" in callbacks
    fonte = inspect.getsource(sc._build_character_commands)
    inicio = fonte.index("async def conselho_todas")
    fim = fonte.index("async def conselho(", inicio)
    bloco = fonte[inicio:fim]
    assert "call_ai" not in bloco, "o conselho inteiro não gasta IA"
    assert "echidna_lore.council(" in bloco


def test_council_todas_only_for_echidna():
    import slash_commands as sc
    assert "conselho_todas" not in sc._build_character_commands("rem", {})
    assert "conselho_todas" not in sc._build_character_commands("ram", {})


# ---------------------------------------------------------------------------
# 2. /reler_carta
# ---------------------------------------------------------------------------

def test_reler_carta_exists_and_reads_the_saved_letter():
    import inspect
    import slash_commands as sc
    callbacks = sc._build_character_commands("echidna", {})
    assert "reler_carta" in callbacks
    fonte = inspect.getsource(sc._build_character_commands)
    inicio = fonte.index("async def reler_carta")
    fim = fonte.index("async def conselho_todas", inicio)
    bloco = fonte[inicio:fim]
    assert "get_last_letter" in bloco
    assert "call_ai" not in bloco


# ---------------------------------------------------------------------------
# 3. O teto de 14 mil
# ---------------------------------------------------------------------------

def test_trim_keeps_the_tail_and_the_answer_format():
    """O corte antigo levava embora memória, observações e o formato JSON."""
    fonte = _fonte("main.py")
    inicio = fonte.index("def trim_system_prompt")
    fim = fonte.index("\ndef _keywords", inicio)
    bloco = fonte[inicio:fim]
    # Não pode mais cortar o fim do texto.
    assert "text = text[:MAX_SYSTEM_PROMPT_CHARS]" not in bloco
    assert "text[excedente:]" in bloco


def test_echidna_protects_the_blocks_that_matter():
    fonte = _fonte("main.py")
    # A chamada real, não a assinatura da função (que também tem o nome).
    inicio = fonte.index("protected_markers=(\n        \"FORMATO TÉCNICO\"")
    bloco = fonte[inicio:inicio + 600]
    for marcador in ("FORMATO TÉCNICO", "MEMÓRIA PESSOAL SOBRE ESTE MEMBRO",
                     "PROMESSAS", "OFEREÇA O CHÁ NESTA RESPOSTA",
                     "EXPERIMENTO"):
        assert marcador in bloco, marcador


# ---------------------------------------------------------------------------
# 4. O chá
# ---------------------------------------------------------------------------

def test_tea_offer_does_not_use_ctx():
    """`generate_echidna_response` não tem acesso ao ctx do main: com
    ctx[...] o NameError caía no except e o chá NUNCA era oferecido."""
    fonte = _fonte("main.py")
    inicio = fonte.index("def generate_echidna_response")
    fim = fonte.index("def generate_ram_response", inicio)
    bloco = fonte[inicio:fim]
    assert "ctx[" not in bloco, "generate_echidna_response não recebe ctx"


def test_tea_choice_needs_the_whole_message():
    import echidna_lore as L
    assert L.tea_choice_from_message("claro") is True
    assert L.tea_choice_from_message("aceito") is True
    assert L.tea_choice_from_message("passo") is False
    # O bug: "claro" ou "passo" em qualquer frase contavam.
    assert L.tea_choice_from_message("claro que a Emilia é melhor") is None
    assert L.tea_choice_from_message("passo o dia inteiro aqui") is None
    assert L.tea_choice_from_message("oi, tudo bem?") is None


def test_tea_choice_reads_the_registered_flag():
    fonte = _fonte("bot_echidna.py")
    assert "tea_choice_from_message" in fonte


# ---------------------------------------------------------------------------
# 5. O experimento
# ---------------------------------------------------------------------------

def test_experiment_question_is_actually_injected():
    """`test_context` existia e não era chamado em lugar nenhum."""
    fonte = _fonte("main.py")
    assert "echidna_lore.test_context(" in fonte


def test_experiment_does_not_use_the_zeroed_counter():
    fonte = _fonte("bot_echidna.py")
    assert "% 7 == 6" not in fonte
    assert "echidna_message_counts" not in fonte[fonte.index("def _after_reply"):
                                                  fonte.index("def _describe_image")]


def test_experiment_is_created_once_a_day():
    fonte = _fonte("main.py")
    assert "experiment_created_today" in fonte


# ---------------------------------------------------------------------------
# 6. /diario da Echidna
# ---------------------------------------------------------------------------

def test_diary_knows_echidna():
    import diary
    assert diary._TABLES["echidna"] == "echidna_private_diary"


def test_diary_prompt_for_echidna_is_not_rem():
    import diary
    sistema, _ = diary.build_diary_prompt("echidna", {}, [])
    assert "Echidna" in sistema
    assert "Rem" not in sistema
    assert "Bruxa da Ganância" in sistema


# ---------------------------------------------------------------------------
# 7. O aviso de aniversário
# ---------------------------------------------------------------------------

def test_birthday_loop_runs_for_echidna():
    fonte = _fonte("main.py")
    assert 'birthday_loop("echidna"' in fonte
    assert 'daily_diary_loop("echidna"' in fonte


def test_birthday_uses_the_echidna_store_and_channel():
    fonte = _fonte("main.py")
    inicio = fonte.index("async def birthday_loop")
    bloco = fonte[inicio:fonte.index("def _background_task_finished", inicio)]
    assert "memory_echidna" in bloco
    assert "ECHIDNA_CHANNEL_NAME" in bloco


def test_birthday_channel_lookup_exists():
    """`_find_character_channel` nunca existiu em main.py: NameError."""
    fonte = _fonte("main.py")
    assert "spontaneous_service._find_character_channel" in fonte


# ---------------------------------------------------------------------------
# 8. O freio das bruxas
# ---------------------------------------------------------------------------

def test_every_witch_has_a_cooldown():
    import echidna_lore
    import interactions
    for bruxa in echidna_lore.WITCH_ORDER:
        assert interactions.COOLDOWN_SECONDS.get(f"conselho_{bruxa}"), bruxa


def test_the_council_itself_has_a_cooldown():
    import interactions
    assert interactions.COOLDOWN_SECONDS.get("conselho")


def test_witch_consult_marks_both_cooldowns():
    fonte = _fonte("slash_commands.py")
    inicio = fonte.index("async def _consultar_bruxa")
    bloco = fonte[inicio:fonte.index("async def reler_carta", inicio)]
    assert 'mark_command_used, user_id, comando, character' in bloco
    assert 'mark_command_used, user_id, "conselho", character' in bloco
