"""Busca de lore de Re:Zero na wiki, limitada ao arco 6.

Por que existe: o prompt da Echidna é escrito à mão, e perguntas de detalhe
(nomes, lugares, datas, relações) ficavam por conta da memória do modelo — que
pode misturar arcos ou inventar. Esta busca traz o texto real da wiki.

O problema que ela resolve: a wiki da Fandom NÃO é segura. O artigo da Echidna
começa revelando que ela é filha de Hector (Bruxo da Melancolia) e Pandora
(Bruxa da Vaidade) — informação do arco 10. Puxar o texto bruto estraga o
limite. Por isso tudo aqui é filtrado por arco antes de chegar ao prompt.

Estratégia de filtro (defesa em profundidade):
1. Só entram seções de retrato: Appearance, Personality, Abilities, Trivia.
   A seção History é a mais perigosa e fica de fora por padrão.
2. Cada frase carrega a marca do arco de onde veio (a wiki põe [[Arc N]] nas
   referências). Frase sem marca é aceita; frase marcada acima do 6 é cortada.
3. Uma denylist de termos que só existem depois do arco 6 corta a frase inteira.
4. O texto final é curto (alguns parágrafos), para não virar resumo de wiki.
"""
from __future__ import annotations

import html
import json
import re
import threading
import time
import urllib.parse
import urllib.request

WIKI_API = "https://rezero.fandom.com/api.php"
MAX_ARC = 6
USER_AGENT = "rem-ai-bot/1.0 (Discord bot; contato pelo servidor)"
REQUEST_TIMEOUT = 8

# Seções que podem ser usadas. History fica de fora: é onde a wiki conta tudo,
# inclusive o que acontece depois do arco 6, sem separar direito.
# Appearance entra por ultimo e com pouco espaco: descrever cabelo nao ajuda
# a Echidna a conversar. Personality e Abilities valem mais.
SAFE_SECTIONS = ("personality", "abilities", "appearance", "trivia")
SECTION_BUDGET = {"personality": 300, "abilities": 240, "appearance": 120, "trivia": 100}

# Termos que, se aparecerem na frase, derrubam a frase inteira. Só entram aqui
# coisas que NÃO existem antes do fim do arco 6.
POST_ARC6_TERMS = (
    "arc 7", "arc 8", "arc 9", "arc 10", "arc 11", "arc 12",
    "vollachia", "volachia", "lupugana", "chaosflame", "garkla",
    "plêiades", "pleiades", "torre das plêiades", "pleiades watchtower",
    "vincent abellux", "vincent vollachia", "abel lux", "prisbella",
    "sphinx", "warlock of melancholy", "bruxo da melancolia",
    "witch of vainglory", "bruxa da vaidade",
    "great calamity", "grande calamidade",
    "no stella no life",
    # Pais: revelação do arco 10, o exemplo mais claro do perigo.
    "daughter of the warlock", "filha do bruxo",
    "pandora", "hector",
)

# Cache em memória: pergunta repetida não consulta a wiki de novo.
_cache: dict[str, tuple[float, str]] = {}
_cache_lock = threading.Lock()
CACHE_TTL_SECONDS = 6 * 60 * 60


def _get(params: dict) -> dict:
    query = urllib.parse.urlencode({**params, "format": "json"})
    request = urllib.request.Request(
        f"{WIKI_API}?{query}", headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def _strip_wiki(text: str) -> str:
    """Tira marcação de wiki e HTML, deixando texto legível."""
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    text = re.sub(r"<ref[^>]*/>", "", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[https?://[^\]]*\]", "", text)
    text = re.sub(r"'''?", "", text)
    text = re.sub(r"\{\{[^}]*\}\}", "", text)
    text = re.sub(r"=+\s*[^=]+?\s*=+", " ", text)      # ==Título==
    text = re.sub(r"[\u3040-\u30ff\u4e00-\u9fff]+", "", text)  # japonês
    text = re.sub(r"\s+", " ", text)
    return html.unescape(text).strip()


def _arc_of(sentence: str) -> int | None:
    """Maior número de arco citado na frase (None se não cita nenhum)."""
    arcs = [int(n) for n in re.findall(r"\[\[\s*Arc\s+(\d+)", sentence)]
    return max(arcs) if arcs else None


def sentence_is_safe(sentence: str) -> bool:
    """Frase pode ir para o prompt?"""
    low = sentence.casefold()
    if any(term in low for term in POST_ARC6_TERMS):
        return False
    arc = _arc_of(sentence)
    if arc is not None and arc > MAX_ARC:
        return False
    return True


def filter_text(raw: str, max_chars: int = 900) -> str:
    """Corta o texto por frase, respeitando o limite do arco 6."""
    text = _strip_wiki(raw)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""
    # Divide em frases mantendo o ponto final.
    parts = re.split(r"(?<=[.!?])\s+", text)
    kept = [p for p in parts if p and sentence_is_safe(p)]
    out = " ".join(kept).strip()
    if len(out) > max_chars:
        out = out[:max_chars].rsplit(" ", 1)[0] + "…"
    return out


def search_pages(query: str, limit: int = 3) -> list[str]:
    """Títulos de artigos que combinam com a pergunta."""
    try:
        data = _get({
            "action": "query", "list": "search",
            "srsearch": query, "srlimit": limit,
        })
    except Exception as error:
        print(f"[BUSCA] falha ao procurar {query!r}: {type(error).__name__}")
        return []
    return [r["title"] for r in data.get("query", {}).get("search", [])]


def page_sections(title: str) -> list[dict]:
    """Índice de seções do artigo."""
    try:
        data = _get({"action": "parse", "page": title, "prop": "sections"})
    except Exception as error:
        print(f"[BUSCA] falha ao ler seções de {title!r}: {type(error).__name__}")
        return []
    return data.get("parse", {}).get("sections", []) or []


def section_text(title: str, index: str) -> str:
    """Texto bruto de uma seção do artigo."""
    try:
        data = _get({
            "action": "parse", "page": title,
            "prop": "wikitext", "section": index,
        })
    except Exception as error:
        print(f"[BUSCA] falha ao ler seção {index} de {title!r}: {type(error).__name__}")
        return ""
    return data.get("parse", {}).get("wikitext", {}).get("*", "") or ""


def intro_text(title: str) -> str:
    """Primeiro parágrafo do artigo (seção 0), já sem marcação."""
    raw = section_text(title, "0")
    if not raw:
        return ""
    # A seção 0 começa com a infocaixa: corta do fim dela até o parágrafo.
    # O fim da infocaixa é "}}" e o parágrafo real vem depois.
    fim_caixa = raw.rfind("}}")
    if fim_caixa > 0:
        raw = raw[fim_caixa + 2:]
    text = _strip_wiki(raw)
    text = re.sub(r"\s+", " ", text)
    # Descarta o começo da infocaixa (kanji, romaji, aliases...).
    for marker in (" is ", " was ", " are "):
        pos = text.find(marker)
        if pos > 60:
            start = text.rfind(". ", 0, pos)
            if start > 0:
                text = text[start + 2:]
            break
    # Um começo com parêntese solto significa que cortamos no meio de um.
    if text.startswith(")") or text.count("(", 0, 60) > text.count(")", 0, 60):
        close = text.find(")")
        if 0 < close < 120:
            text = text[close + 1:].lstrip(" ,;")
    return text.strip()


def collect(title: str, max_chars: int = 900) -> str:
    """Junta o que é seguro sobre um artigo, já filtrado pelo arco 6."""
    pieces: list[str] = []

    intro = filter_text(intro_text(title), max_chars=260)
    if intro:
        pieces.append(intro)

    for section in page_sections(title):
        name = str(section.get("line") or "").strip().casefold()
        if name not in SAFE_SECTIONS:
            continue
        budget = SECTION_BUDGET.get(name, 200)
        text = filter_text(section_text(title, section.get("index")), max_chars=budget)
        if text:
            pieces.append(f"[{section.get('line')}] {text}")
        if sum(len(p) for p in pieces) >= max_chars:
            break

    joined = "\n".join(pieces).strip()
    if len(joined) > max_chars:
        joined = joined[:max_chars].rsplit(" ", 1)[0] + "…"
    return joined


def lore_search(query: str, max_chars: int = 900) -> str:
    """Busca principal. Devolve texto seguro ou string vazia."""
    query = str(query or "").strip()
    if not query:
        return ""

    key = query.casefold()
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(key)
        if cached and now - cached[0] < CACHE_TTL_SECONDS:
            print(f"[BUSCA] cache: {query!r}")
            return cached[1]

    try:
        titles = search_pages(query)
    except Exception as error:
        print(f"[BUSCA] falha na procura de {query!r}: {type(error).__name__}")
        titles = []
    result = ""
    for title in titles:
        result = collect(title, max_chars=max_chars)
        if result:
            print(f"[BUSCA] {query!r} -> artigo {title!r} ({len(result)} chars).")
            break

    if not result:
        print(f"[BUSCA] nada seguro encontrado para {query!r}.")

    with _cache_lock:
        _cache[key] = (now, result)
    return result


# ---------------------------------------------------------------------------
# Quando vale a pena procurar
# ---------------------------------------------------------------------------

# Aberturas que fazem de uma mensagem uma pergunta, mesmo sem "?".
QUESTION_STARTERS = (
    "quem", "que", "o que", "qual", "quais", "quando", "onde", "como",
    "por que", "porque", "porquê", "quanto", "quantos", "quantas",
    "me conta", "me fala", "me explica", "me diz", "fala sobre",
    "fala da", "fala do", "conta sobre", "conta da", "conta do",
    "explica", "explicar", "descreve", "descreva",
    "voce sabe", "você sabe", "tu sabe", "sabe se", "sabe quem",
    "tem como", "da para", "dá para", "sera que", "será que",
    "alguem sabe", "alguém sabe",
)

# Termos de Re:Zero que pedem busca mesmo quando a frase não é pergunta.
# Só entram nomes e conceitos do mundo dela.
LORE_TERMS = (
    "echidna", "satella", "emilia", "subaru", "beatrice", "beatriz",
    "roswaal", "puck", "shaula", "ryuzu", "eridna", "omega",
    "rem", "ram", "otto", "julius", "felt", "priscilla", "anastasia",
    "crusch", "wilhelm", "regulus", "sirius", "capella", "ley",
    "gluttony", "gula", "greed", "ganancia", "ganância", "inveja",
    "ira", "luxuria", "luxúria", "preguica", "preguiça", "orgulho",
    "melancolia", "vaidade",
    "bruxa", "bruxas", "bruxo", "fator de bruxa", "autoridade",
    "santuario", "santuário", "castelo dos sonhos", "tumulo", "túmulo",
    "livro da sabedoria", "biblioteca proibida", "miasma",
    "retorno pela morte", "priestella", "pleiades", "plêiades",
    "lugunica", "lugnica", "kararagi", "gusteko", "volakia",
    "re:zero", "rezero", "arco",
)


def is_question(message: str) -> bool:
    """A mensagem pede uma informação?

    A busca custa rede e tempo, e um texto de wiki fora de hora contamina a
    resposta: ela pode falar de um personagem que ninguém citou. Então só
    procuramos quando a mensagem é claramente uma pergunta.
    """
    text = str(message or "").strip()
    if not text:
        return False
    low = text.casefold()

    # Interrogação é o sinal mais forte, em qualquer posição.
    if "?" in low or "¿" in low:
        return True

    # Abertura interrogativa ("quem é...", "me conta do...", "será que...").
    limpo = re.sub(r"^[^\wÀ-ÿ]+", "", low)
    if any(limpo.startswith(inicio) for inicio in QUESTION_STARTERS):
        return True

    # Termo do mundo dela junto com um verbo de pedido de informação.
    tem_lore = any(term in low for term in LORE_TERMS)
    pede_info = any(
        verbo in low for verbo in (
            "quem", "o que", "qual", "como", "onde", "quando",
            "me conta", "me fala", "me explica", "sabe", "existe",
            "historia", "história", "passado", "poder", "poderes",
        )
    )
    return tem_lore and pede_info


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()
