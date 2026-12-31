"""Testes do polimento de conversas (conversation_polish.py)."""
import asyncio

import ai_router
import conversation_polish as cp


def test_clean_assistant_tics_and_envelope_leaks():
    assert cp.clean_assistant_tics('Entendi! Vamos começar agora.') == "Vamos começar agora."
    assert cp.clean_assistant_tics('Que legal! Fico feliz por você.') == "Fico feliz por você."
    assert cp.clean_assistant_tics('message: "Olá!" use_sticker: false') == "Olá!"
    assert cp.clean_assistant_tics('"Tudo certo."') == "Tudo certo."


def test_no_question_streak_and_anti_repetition():
    cp.reset_state()
    cp.record_reply("echidna", "u1", "Roswaal foi meu aluno há muito tempo. Você sabia disso?")
    assert cp.last_reply_ended_with_question("echidna", "u1") is True

    # Repetição detectada
    assert cp.is_repetitive_reply(
        "Roswaal foi meu aluno há muito tempo mesmo.",
        cp.recent_replies("echidna", "u1"),
    ) is True

    # Remove pergunta final quando já houve pergunta na fala anterior
    trimmed = cp.strip_question_if_streak("O chá está pronto. Quer provar?", forbidden=True)
    assert trimmed == "O chá está pronto."


def test_length_laughter_topic_shift_and_ambas_reaction():
    cp.reset_state()
    assert "1 frase curta" in cp.length_guidance("oi")
    assert "risada" in cp.length_guidance("kkkkkkk").lower()
    assert "MUDANÇA DE ASSUNTO" in cp.topic_shift_guidance(
        "adorei o bolo de chocolate ontem", "você viu o filme novo hoje?"
    )

    # /ambas: Rem -> Ram
    cp.record_sister_channel_reply("42", "rem", "Rem preparou chá quente para todos.")
    block = cp.build_turn_polish_block(
        "ram", "u1", "oi", channel_id="42", active_mode="ambas"
    )
    assert "SUA IRMÃ REM ACABOU DE DIZER" in block
    assert "chá quente" in block
    assert "EXEMPLOS CURTOS DE VOZ" in block


def test_burst_buffer_coalesces_quick_messages():
    async def run():
        buf = cp.BurstBuffer(delay_seconds=0.05)
        t1 = asyncio.create_task(buf.coalesce("rem", "1", "2", "ei"))
        await asyncio.sleep(0.01)
        t2 = asyncio.create_task(buf.coalesce("rem", "1", "2", "rem"))
        await asyncio.sleep(0.01)
        t3 = asyncio.create_task(buf.coalesce("rem", "1", "2", "posso perguntar?"))
        res = await asyncio.gather(t1, t2, t3)
        assert res[0] is None and res[1] is None
        assert res[2] == "ei rem posso perguntar?"

    asyncio.run(run())


def test_ai_router_treats_laughter_as_simple():
    assert ai_router.classify_task_difficulty("", "kkkkkk") == "simple"
    assert ai_router.classify_task_difficulty("", "hahaha") == "simple"
    assert ai_router.classify_task_difficulty("", "rsrsrs") == "simple"
