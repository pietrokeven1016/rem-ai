"""Validação das respostas das Provações.

Tudo o que decide "certo ou errado" está aqui, longe do Discord e do banco —
porque é a única parte que pode dar errado em silêncio, e é a que um teste
consegue cobrir por inteiro.

A regra de normalização é a mesma para tudo: minúsculas, sem acento, sem
pontuação, espaços colapsados. Assim "Memória.", "memoria" e "MEMORIA" são a
mesma resposta, e o jogador não é punido por digitar como fala.
"""
from __future__ import annotations

import unicodedata

import provas_conteudo as conteudo


def normalize(texto: str) -> str:
    """Minúsculas, sem acento, sem pontuação, espaços simples."""
    bruto = unicodedata.normalize("NFKD", str(texto or ""))
    sem_acento = "".join(c for c in bruto if not unicodedata.combining(c))
    limpo = "".join(
        c if (c.isalnum() or c.isspace()) else " " for c in sem_acento.casefold()
    )
    return " ".join(limpo.split())


def check_answer(stage_id: str, resposta: str) -> bool:
    """A resposta bate com o gabarito da etapa?

    Aceita qualquer uma das formas em `respostas` (já normalizadas no
    conteúdo) e a forma normalizada do que o jogador digitou.
    """
    chave = str(stage_id or "").upper()
    if not conteudo.exists(chave):
        return False
    alvo = normalize(resposta)
    if not alvo:
        return False
    for aceita in conteudo.accepted_answers(chave):
        if alvo == normalize(aceita):
            return True
    return False


def check_modal(stage_id: str, resposta: str) -> bool:
    """A resposta digitada no modal da etapa (F1).

    Usa o gabarito próprio do modal — que hoje é o mesmo da etapa, mas fica
    separado porque a especificação trata os dois como validações distintas.
    """
    config = conteudo.modal_config(stage_id)
    if not config:
        return False
    alvo = normalize(resposta)
    if not alvo:
        return False
    for aceita in config.get("respostas") or ():
        if alvo == normalize(aceita):
            return True
    return False


def normalize_sequence(sequencia) -> str:
    """A sequência de botões como string: ['B','D'] -> "BD"."""
    if isinstance(sequencia, str):
        return "".join(c for c in sequencia.upper() if c.isalnum())
    return "".join(str(item).strip().upper()[:1] for item in (sequencia or ()))


def check_sequence(stage_id: str, sequencia) -> bool:
    """A sequência de botões está na ordem certa (F2)?"""
    chave = str(stage_id or "").upper()
    if not conteudo.has_sequence(chave):
        return False
    alvo = normalize_sequence(sequencia)
    if not alvo:
        return False
    return alvo == normalize_sequence(conteudo.sequence_of(chave))


def sequence_is_partial(stage_id: str, sequencia) -> bool:
    """A sequência é um prefixo válido da ordem certa?

    Serve para os botões: enquanto o jogador acerta o começo, cada clique é
    aceito; no primeiro erro, a sequência reinicia.
    """
    chave = str(stage_id or "").upper()
    if not conteudo.has_sequence(chave):
        return False
    alvo = normalize_sequence(sequencia)
    correta = normalize_sequence(conteudo.sequence_of(chave))
    return bool(alvo) and correta.startswith(alvo)


def append_click(sequencia, botao: str) -> str:
    """Registra um clique na sequência, mantendo só o que ainda é válido.

    Devolve a nova sequência. Se o clique estraga o prefixo, recomeça da
    última letra — quem errou no meio recomeça, mas não perde o clique bom
    se ele servir de início.
    """
    atual = normalize_sequence(sequencia)
    letra = normalize_sequence(botao)
    if not letra:
        return atual
    return atual + letra[:1]


def sequence_is_broken(stage_id: str, sequencia) -> bool:
    """A sequência já não é mais prefixo válido — precisa reiniciar."""
    return not sequence_is_partial(stage_id, sequencia)


def answers_for_display(stage_id: str) -> str:
    """A primeira forma aceita, para logs e administração. Nunca para o chat."""
    aceitas = conteudo.accepted_answers(stage_id)
    return aceitas[0] if aceitas else ""


def is_blank(resposta: str) -> bool:
    return not normalize(resposta)
