import asyncio

import ui


def test_cortar_nao_quebra_palavra():
    saida = ui.cortar("consegui ver através do espelho de água", 35)
    assert saida.endswith("…") and "espelho d…" not in saida


def test_fechar_frase():
    assert ui.fechar_frase("Olá, tudo bem? Hoje eu") == "Olá, tudo bem?"
    assert ui.fechar_frase("Tudo certo.") == "Tudo certo."


def test_texto_longo_vira_paginas_sem_perder_nada():
    texto = "palavra " * 1500
    assert " ".join(ui.paginas(texto)).split() == texto.split()


def test_enviar_usa_tema_da_personagem():
    enviados = []

    async def send(**kwargs):
        enviados.append(kwargs)

    asyncio.run(ui.enviar(send, "ram", "fofoca", "Oi.", ephemeral=True))
    embed = enviados[0]["embed"]
    assert embed.color.value == ui.TEMAS["ram"]["cor"]
    assert embed.title == ui.TITULOS["fofoca"] and enviados[0]["ephemeral"] is True
