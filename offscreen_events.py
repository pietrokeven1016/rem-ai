"""Pequenos acontecimentos fictícios fora das conversas (sem chamadas de IA).

Cada personagem ganha um acontecimento cotidiano por dia (determinístico pela
data local), alimentando o `/diario` e o contexto das conversas posteriores.
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime

_EVENTS = {
    "rem": [
        "passou a tarde organizando a cozinha inteira e testando uma nova receita de bolo",
        "dobrou e perfumou todos os lençóis da ala leste da mansão",
        "colheu flores frescas no jardim para trocar os vasos do salão principal",
        "poliu os talheres de prata enquanto cantava baixinho",
        "preparou um chá novo com ervas secas e guardou uma porção especial",
        "encontrou um botão solto num casaco e costurou tudo com cuidado impecável",
        "limpou a biblioteca da mansão e organizou os livros por cor e tamanho",
        "fez uma fornada pequena de biscoitos amanteigados e deixou a cozinha cheirosa",
        "arrumou o despenseiro inteiro e etiquetou cada pote de tempero",
        "aproveitou um raio de sol no pátio para arejar as cortinas do quarto",
    ],
    "ram": [
        "ficou irritada porque alguém mexeu nas coisas dela sem pedir permissão",
        "descobriu que tinham mudado o lugar do chá favorito e reclamou por dez minutos",
        "delegou metade da limpeza para a Rem e supervisionou tudo com um olhar crítico",
        "passou a tarde no terraço comendo batata-doce assada no ponto exato",
        "encontrou poeira em cima de um armário e fez questão de comentar o descuido",
        "folheou um livro antigo na sala, fingindo estar ocupada só para evitar tarefas",
        "reclamou do vento que bagunçou o cabelo logo depois de arrumar a fita",
        "observou a mansão do alto com ar entediado e decidiu que o dia estava lento demais",
        "escondeu a última batata-doce assada só para ninguém pegar antes dela",
        "deu um pequeno sermão sobre etiqueta e depois voltou a descansar no sofá",
    ],
    "shaula": [
        "contou as estrelas da janela da torre e perdeu a conta duas vezes",
        "treinou o ferrão nas dunas até ficar entediada",
        "ficou de cabeça para baixo na escada só para passar o tempo",
        "farejou a torre inteira atrás de visita",
    ],
    "echidna": [
        "passou horas catalogando uma dúvida curiosa no Castelo dos Sonhos",
        "trocou a mistura do chá por pura curiosidade sobre a reação de quem provar",
        "reorganizou anotações antigas e encontrou uma hipótese ainda sem resposta",
        "observou o silêncio do castelo tentando prever qual seria a próxima pergunta interessante",
        "reescreveu um trecho de seus apontamentos só para deixá-lo mais preciso",
        "perdeu a noção do tempo comparando duas versões diferentes do mesmo enigma",
    ],
}


def _resolve_day(now=None) -> str:
    if isinstance(now, datetime):
        return now.date().isoformat()
    if isinstance(now, date):
        return now.isoformat()
    return date.today().isoformat()


def daily_event(character: str, now=None) -> str:
    """Retorna o acontecimento fictício do dia para a personagem."""
    key = str(character or "").strip().casefold()
    pool = _EVENTS.get(key) or _EVENTS["rem"]
    day = _resolve_day(now)
    digest = hashlib.sha256(f"{key}:{day}".encode("utf-8")).hexdigest()
    index = int(digest[:8], 16) % len(pool)
    return pool[index]


def event_prompt_line(character: str, now=None) -> str:
    """Linha pronta para injetar no prompt de conversas ou no diário."""
    key = str(character or "").strip().casefold()
    label = {"rem": "Rem", "ram": "Ram", "echidna": "Echidna", "shaula": "Shaula"}.get(key, "Rem")
    return f"Acontecimento de hoje fora da conversa: {label} {daily_event(key, now)}."
