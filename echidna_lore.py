"""As outras bruxas, o Castelo dos Sonhos e os rituais da Echidna.

Sem dependência do Discord e sem IA: tudo aqui é texto pronto. A Echidna tem
voz própria, e cada bruxa também — Daphne fala com fome, Typhon fala com
certeza infantil, Sekhmet fala com tédio. Se elas soassem igual, o /conselho
não valeria nada.
"""
from __future__ import annotations

import datetime
import random

# ---------------------------------------------------------------------------
# As seis bruxas que convivem com ela
# ---------------------------------------------------------------------------

# Cada uma: como se chama, como fala, e o que diria sobre um assunto qualquer.
# `takes` são respostas prontas por tema; `generic` é o que sai quando o tema
# não tem entrada. Não é IA: é voz escrita à mão, curta, reconhecível.
WITCHES = {
    "satella": {
        "name": "Satella",
        "title": "Bruxa da Inveja",
        "voice": "Baixa. Hesitante. Fala de si com culpa e do outro com cuidado.",
        "takes": {
            "amor": "Não peça conselho sobre amor a quem amou uma vez e destruiu "
                    "meio mundo por isso. Mas… se for para amar, ame sem contar o preço.",
            "medo": "Eu tenho medo de ser esquecida. É um medo ridículo para alguém "
                    "que o mundo inteiro já esqueceu.",
            "morte": "Já morri tantas vezes que não sei mais qual foi a primeira. "
                     "Não é uma coisa que se recomende.",
            "poder": "Poder não é o que você faz com ele. É o que ele faz com você "
                     "quando você para de prestar atenção.",
        },
        "generic": "Você está me perguntando isso a mim? …Então eu respondo: "
                   "talvez você já saiba a resposta e só não queira ouvir de si mesmo.",
    },
    "minerva": {
        "name": "Minerva",
        "title": "Bruxa da Ira",
        "voice": "Alta, rápida, indignada. Interrompe. Não tolera sofrimento.",
        "takes": {
            "amor": "Se dói, não é amor! Amor não é isso, e eu não vou ficar aqui "
                    "ouvindo você chamar de amor uma coisa que te machuca!",
            "medo": "Medo é honesto. O que não é honesto é deixar o medo decidir "
                    "por você e depois dizer que não teve escolha.",
            "morte": "NÃO. Não me faça falar disso. Eu passo a vida inteira tentando "
                     "desfazer mortes e você vem me perguntar sobre ela?",
            "poder": "Poder serve para parar de ver gente sofrendo! Se o seu só serve "
                     "para você, então jogue fora, porque não presta!",
        },
        "generic": "Isso está te machucando? Está? Então não me venha com teoria, "
                   "me diga o que dói e eu resolvo!",
    },
    "daphne": {
        "name": "Daphne",
        "title": "Bruxa da Gula",
        "voice": "Peculiar. Fala de si na terceira pessoa. Sempre com fome.",
        "takes": {
            "amor": "Daphne acha que amor é uma fome que não passa. Igual a dela. "
                    "Só que a dela ninguém consegue matar.",
            "medo": "Medo é a barriga vazia avisando que você pode virar comida. "
                    "Daphne respeita o medo. Daphne tem fome dele também.",
            "morte": "Daphne já comeu coisas mortas. Não é a mesma coisa que estar "
                     "morto. Daphne não sabe qual das duas é pior.",
            "poder": "Poder é poder comer. Quem não come, obedece. Daphne não inventou "
                     "essa regra, só reparou nela.",
        },
        "generic": "Daphne não entende a pergunta. Daphne entende fome. "
                   "Você está com fome? Daphne está sempre.",
    },
    "typhon": {
        "name": "Typhon",
        "title": "Bruxa do Orgulho",
        "voice": "Infantil e direta. Sem dúvida nenhuma. Julga sem hesitar.",
        "takes": {
            "amor": "Se você ama, você não faz mal. Simples assim! Se faz mal, "
                    "não é amor, é outra coisa com nome bonito.",
            "medo": "Ter medo não é errado. Errado é fazer outra pessoa ter medo "
                    "para você se sentir melhor. Isso eu corto.",
            "morte": "Quem morre já não pode ser julgado. É por isso que eu prefiro "
                     "julgar antes. Depois é tarde e não tem graça.",
            "poder": "Poder sem culpa é poder limpo! Se você usa e não sente nada "
                     "de errado, então está certo. Se sente, você já sabe a resposta.",
        },
        "generic": "Dona, isso está errado. Eu sei que está. Você também sabe, "
                   "só não quer dizer. Diga!",
    },
    "carmilla": {
        "name": "Carmilla",
        "title": "Bruxa da Luxúria",
        "voice": "Tímida, quase inaudível. Gagueja. Pede desculpa por existir.",
        "takes": {
            "amor": "Ah… eu n-não sei se sei falar disso. As pessoas olham para mim "
                    "e veem o que querem, não o que eu sou. Talvez… talvez seja isso "
                    "que você precisa saber sobre amor.",
            "medo": "Eu t-tenho medo de ser vista. É engraçado, não é? Todo mundo "
                    "quer ser visto e eu só queria desaparecer.",
            "morte": "D-desculpa, eu não… não consigo. Isso me lembra de coisas "
                     "que eu preferia não lembrar.",
            "poder": "Poder sobre o desejo dos outros é a coisa mais solitária que "
                     "existe. Você nunca sabe se gostam de você ou do que você faz sentir.",
        },
        "generic": "D-desculpa, eu não devia opinar… mas acho que você já sabe, "
                   "e só queria que alguém dissesse por você.",
    },
    "sekhmet": {
        "name": "Sekhmet",
        "title": "Bruxa da Preguiça",
        "voice": "Lenta, econômica, cansada. Cada palavra custa. Nunca se apressa.",
        "takes": {
            "amor": "Hmm. Amor dá muito trabalho. Mas tem coisas que valem o "
                    "trabalho… poucas. Você decide se essa é uma delas.",
            "medo": "Medo… cansa. Você gasta uma energia enorme com algo que "
                    "talvez nem aconteça. Eu não faria.",
            "morte": "Já morri. É bem menos impressionante do que dizem. "
                     "O problema é o esforço de chegar lá.",
            "poder": "Poder é a obrigação de fazer coisas. Por isso eu não quis. "
                     "Quem tem poder não pode mais ficar deitada.",
        },
        "generic": "Que pergunta trabalhosa… Mas você veio até aqui, então eu "
                   "respondo: faça o mínimo. O mínimo bem feito costuma bastar.",
    },
}

WITCH_ORDER = ("satella", "minerva", "daphne", "typhon", "carmilla", "sekhmet")

# Como as pessoas escrevem o nome delas no /conselho.
WITCH_ALIASES = {
    "satella": ("satella", "inveja", "bruxa da inveja", "sate"),
    "minerva": ("minerva", "ira", "bruxa da ira"),
    "daphne": ("daphne", "dafne", "gula", "bruxa da gula"),
    "typhon": ("typhon", "tifon", "orgulho", "bruxa do orgulho"),
    "carmilla": ("carmilla", "carmila", "luxuria", "luxúria", "bruxa da luxuria"),
    "sekhmet": ("sekhmet", "sekmet", "preguica", "preguiça", "bruxa da preguica"),
}


def resolve_witch(name: str) -> str:
    """'Satella', 'satella', 'inveja' -> 'satella'. Vazio se não reconhecer."""
    alvo = str(name or "").strip().casefold()
    if not alvo:
        return ""
    for key, aliases in WITCH_ALIASES.items():
        if alvo in aliases:
            return key
    return ""


def witch_choices() -> list[str]:
    """As opções que aparecem no autocomplete do /conselho."""
    return [WITCHES[w]["name"] for w in WITCH_ORDER]


def witch_persona(witch: str) -> str:
    """O bloco de sistema que faz o modelo falar como aquela bruxa."""
    data = WITCHES.get(resolve_witch(witch))
    if not data:
        return ""
    return (
        f"Você é {data['name']}, a {data['title']} de Re:Zero, falando com uma "
        "pessoa do servidor de Discord.\n"
        f"Sua voz: {data['voice']}\n"
        "Você não é a Echidna: não a imite, não fale como ela, não use o "
        "vocabulário dela.\n"
        "Responda em 1 a 3 frases, direto, sem listas e sem explicar quem você é.\n"
        "Você conhece os eventos de Re:Zero até o arco 6. Não invente fatos sobre "
        "o mundo, não revele nada do arco 7 em diante, e não finja saber o que "
        "não sabe — se a pergunta for sobre algo que você desconhece, diga isso "
        "dentro do seu jeito de falar.\n"
        "Não diga que é uma IA, não fale do Discord como sistema, não peça "
        "permissão para responder."
    )


def witch_prompt(witch: str, question: str, asker: str = "") -> str:
    """A pergunta montada para o modelo, com o nome de quem perguntou."""
    data = WITCHES.get(resolve_witch(witch))
    if not data:
        return ""
    nome = f"{asker} " if asker else "alguém "
    return (
        f"{nome}perguntou a você, {data['name']}: \"{str(question or '')[:400]}\"\n\n"
        "Responda a essa pergunta agora, na sua voz. Se a pergunta for sobre "
        "você mesma, responda sem se defender demais. Se for uma acusação, "
        "decida você se responde com raiva, com tristeza ou com desprezo."
    )


def format_witch_reply(witch: str, answer: str) -> str:
    """O bloco final: 'Satella: ...' antes da resposta, como pedido."""
    data = WITCHES.get(resolve_witch(witch))
    if not data:
        return ""
    return f"**{data['name']}:** {str(answer or '').strip()}"

# Como a Echidna se refere a cada uma quando comenta o conselho.
ECHIDNA_ON_WITCH = {
    "satella": "Satella falou com o cuidado de sempre. Ela nunca diz nada de útil "
               "sem antes pedir desculpa por existir.",
    "minerva": "Minerva gritou. Minerva sempre grita. Mas o grito dela costuma "
               "estar mais certo do que a minha calma.",
    "daphne": "Daphne tem fome até das perguntas. Ignore a forma e olhe o que "
              "sobrou depois que você tira a fome.",
    "typhon": "Typhon julgou. Ela julga antes de respirar. Às vezes acerta, o que "
              "é o mais irritante.",
    "carmilla": "Carmilla mal conseguiu falar. Mas o que ela disse, disse melhor "
                "do que qualquer uma de nós.",
    "sekhmet": "Sekhmet respondeu com o mínimo de palavras possíveis. É o que se "
               "pode esperar de quem acha o mundo um esforço mal planejado.",
}


def witch_take(witch: str, topic: str = "") -> str:
    """O que uma bruxa diria sobre um assunto."""
    data = WITCHES.get(str(witch).casefold())
    if not data:
        return ""
    key = str(topic or "").strip().casefold()
    return data["takes"].get(key) or data["generic"]


def council_topics() -> list[str]:
    return ["amor", "medo", "morte", "poder"]


def _pick_topic(topic: str, chooser=None) -> str:
    key = str(topic or "").strip().casefold()
    if key in council_topics():
        return key
    if key:
        return key
    chooser = chooser or random.choice
    return chooser(council_topics())


def council(question: str = "", topic: str = "", witches=None,
            chooser=None) -> str:
    """`/conselho` — a Echidna consulta as outras e dá o veredito dela.

    Não usa IA: as vozes são escritas à mão. A pergunta do usuário entra como
    assunto, não como texto a ser interpretado.
    """
    tema = _pick_topic(topic, chooser)
    escolhidas = list(witches or WITCH_ORDER)

    linhas = []
    if question:
        linhas.append(f"**Sobre:** {question[:200]}")
        linhas.append("")
    for key in escolhidas:
        data = WITCHES.get(key)
        if not data:
            continue
        linhas.append(f"**{data['name']}** — *{data['title']}*")
        linhas.append(f"> {witch_take(key, tema)}")
        linhas.append("")

    linhas.append("**Echidna** — *Bruxa da Ganância*")
    linhas.append("> " + echidna_verdict(escolhidas, tema))
    return "\n".join(linhas)


def echidna_verdict(witches, topic: str = "") -> str:
    """O veredito dela depois de ouvir as outras. Curto, e sempre dela."""
    nomes = [WITCHES[w]["name"] for w in witches if w in WITCHES]
    if not nomes:
        return "Nenhuma delas tinha algo a dizer. Isso, por si só, é uma resposta."
    primeira = ECHIDNA_ON_WITCH.get(witches[0], "")
    # O número vem da lista, não de um literal: era "quatro" com seis bruxas.
    quantas = len(nomes)
    fecho = (
        f"Somadas, elas deram {quantas} respostas e nenhuma concorda com a outra. "
        f"Isso deveria te tranquilizar: quando {quantas} bruxas não chegam a um "
        "acordo, o assunto provavelmente não tem um."
    )
    if topic in ("morte", "medo"):
        fecho = ("Somadas, elas evitaram a pergunta. Todas. Quando até Minerva "
                 "recua, o assunto costuma ser mais sério do que parece.")
    if topic == "amor":
        fecho = ("Somadas, elas falaram de amor sem falar de amor. É o que se "
                 "pode esperar de quem nunca teve um exemplo decente.")
    partes = [p for p in (primeira, fecho) if p]
    return " ".join(partes)


# ---------------------------------------------------------------------------
# Modo Castelo dos Sonhos: a atmosfera muda com a hora e com o silêncio
# ---------------------------------------------------------------------------

def castle_period(now: datetime.datetime | None = None) -> str:
    hour = (now or datetime.datetime.now()).hour
    if 5 <= hour < 12:
        return "manha"
    if 12 <= hour < 18:
        return "tarde"
    if 18 <= hour < 24:
        return "noite"
    return "madrugada"


CASTLE_ATMOSPHERE = {
    "manha": "O Castelo está claro. Luz de sonho não aquece, mas finge bem.",
    "tarde": "O Castelo está morno e vazio. A tarde é quando ele parece maior.",
    "noite": "O Castelo está quieto. As velas queimam sem consumir nada.",
    "madrugada": "O Castelo está mais escuro que o normal. Ninguém deveria estar aqui.",
}

# Como ela está em cada período — entra no prompt, não na resposta.
CASTLE_MOOD = {
    "manha": "Você está lúcida e um pouco entediada. A manhã é a pior hora "
             "para quem não dorme.",
    "tarde": "Você está no meio de alguma coisa que não vai explicar. Fala como "
             "quem foi interrompida e não se importou.",
    "noite": "Você está mais introspectiva. Responde um pouco mais devagar, e as "
             "perguntas que faz são mais pessoais.",
    "madrugada": "Você está mais honesta e mais fria. A madrugada tira a cortesia "
                 "de todo mundo, inclusive a sua.",
}


def castle_context(period: str, quiet_hours: float = 0.0) -> str:
    """Bloco de prompt com a atmosfera atual do Castelo."""
    atmosphere = CASTLE_ATMOSPHERE.get(period, "")
    mood = CASTLE_MOOD.get(period, "")
    lines = ["O CASTELO DOS SONHOS AGORA", atmosphere, mood]
    if quiet_hours >= 12:
        lines.append(
            f"Ninguém apareceu aqui há {int(quiet_hours)} horas. Você reparou. "
            "Pode comentar isso de passagem, uma vez, sem cobrar a ausência."
        )
    return "\n".join(line for line in lines if line)


# ---------------------------------------------------------------------------
# O chá: ritual com estado
# ---------------------------------------------------------------------------

TEA_OFFER_LINES = (
    "Sente-se. Vou servir chá — e não, não sei se está bom.",
    "Há chá. Não é uma oferta, é um fato. Você aceita?",
    "Preparei chá. Não me pergunte como, eu não tenho corpo.",
    "O chá está na mesa. Já estava antes de você chegar. Não me pergunte como.",
)

TEA_ACCEPT_LINES = (
    "Bom. Quem recusa chá costuma recusar conversa também.",
    "Você aceitou. Isso me diz mais sobre você do que a última hora de conversa.",
    "Sirva-se. A xícara é imaginária, mas a cortesia não.",
)

TEA_REFUSE_LINES = (
    "Recusou. Anotado. Não é uma ofensa, é uma informação.",
    "Sem chá, então. Isso encurta a conversa em uns bons minutos.",
    "Você recusou. Curioso — a maioria aceita por educação.",
)


# Quando ela oferece o chá por conta própria. Não é a cada mensagem: o
# oferecimento só tem graça se for raro.
TEA_OFFER_EVERY = 5


def should_offer_tea(message_count: int, offered: int, accepted: int,
                     refused: int) -> bool:
    """Ela oferece chá agora?

    A cada TEA_OFFER_EVERY mensagens, e nunca para quem já está com a xícara
    na mão (aceitou mais do que recusou, e pelo menos duas vezes).
    """
    if message_count < TEA_OFFER_EVERY:
        return False
    if message_count % TEA_OFFER_EVERY != 0:
        return False
    if accepted >= 2 and accepted > refused:
        return False
    return True


# O que conta como aceitar. Antes bastava "claro" ou "passo" em QUALQUER
# frase: "claro que a Emilia é melhor" aceitava o chá, e "passo o dia
# inteiro aqui" recusava. Agora a frase inteira precisa ser uma resposta.
TEA_ACCEPT_EXACT = (
    "sim", "aceito", "aceito o chá", "aceito o cha", "quero", "quero chá",
    "quero cha", "quero sim", "pode ser", "sim, por favor", "sim por favor",
    "claro", "claro que sim", "por favor", "vamos", "sim, quero",
    "sim quero", "tá", "ta", "ok", "bora", "aceito sim",
)
TEA_REFUSE_EXACT = (
    "não", "nao", "não quero", "nao quero", "recuso", "dispenso", "passo",
    "não, obrigado", "nao, obrigado", "não obrigado", "nao obrigado",
    "deixa", "deixa pra lá", "deixa pra la", "agora não", "agora nao",
    "não, obrigado", "obrigado, não", "obrigado, nao",
)


def _so_letras(texto: str) -> str:
    """A frase sem pontuação nem espaços sobrando, para comparar inteira."""
    limpo = "".join(
        c if (c.isalnum() or c.isspace()) else " " for c in str(texto or "").casefold()
    )
    return " ".join(limpo.split())


def tea_choice_from_message(message: str) -> bool | None:
    """A pessoa aceitou (True), recusou (False), ou falou de outra coisa (None).

    Só conta quando a mensagem inteira é a resposta. "claro que não" não
    aceita; "passo o dia aqui" não recusa.
    """
    texto = _so_letras(message)
    if not texto:
        return None
    if texto in TEA_ACCEPT_EXACT:
        return True
    if texto in TEA_REFUSE_EXACT:
        return False
    # "não, obrigado" pode vir como "não obrigado, obrigado" — tolera a
    # repetição quando a frase é curta e só tem palavras de recusa.
    palavras = set(texto.split())
    recusa = {"nao", "obrigado", "obrigada", "valeu", "agora", "deixa"}
    if len(palavras) <= 4 and palavras & {"nao", "recuso", "dispenso", "passo"}:
        if palavras <= recusa | {"recuso", "dispenso", "passo", "quero"}:
            return False
    return None


def tea_offer(chooser=None) -> str:
    return (chooser or random.choice)(list(TEA_OFFER_LINES))


def tea_reply(accepted: bool, chooser=None) -> str:
    pool = TEA_ACCEPT_LINES if accepted else TEA_REFUSE_LINES
    return (chooser or random.choice)(list(pool))


# O outro lado: ela examinando o que você trouxe. A figurinha é a mesma, mas
# o motivo muda — aqui ela está analisando, não esperando.
ANALYSIS_CUES = (
    "o que você acha", "o que voce acha", "me diz o que", "avalia",
    "avaliar", "analisa", "analisar", "o que isso significa",
    "faz sentido", "você concorda", "voce concorda", "o que eu faço",
    "o que eu faco", "vale a pena", "devo ", "por que isso",
    "o que tem de errado", "o que há de errado",
)


def is_analysis_request(message: str) -> bool:
    """A pessoa pediu um julgamento? Então ela examina, não só responde."""
    texto = str(message or "").casefold()
    return any(pista in texto for pista in ANALYSIS_CUES)


def analysis_context() -> str:
    return (
        "ELE PEDIU UM JULGAMENTO\n"
        "Você está examinando o que ele trouxe, como faria no laboratório. "
        "Responda com uma leitura, não com um conselho. E marque use_sticker: "
        "a xícara aqui é a sua cara de quem está analisando."
    )


def tea_context(accepted: int, refused: int, last_choice: str) -> str:
    """O que o histórico de chá muda no prompt."""
    if accepted == 0 and refused == 0:
        return ""
    if accepted > refused and accepted >= 2:
        return ("Ele já aceitou seu chá mais de uma vez. Isso, para você, é o "
                "mais perto de intimidade que existe.")
    if refused > accepted and refused >= 2:
        return ("Ele recusa seu chá com frequência. Você não se ofende, mas "
                "registra. Talvez comente, uma vez, sem cobrar.")
    if last_choice == "accepted":
        return "Da última vez ele aceitou o chá. Você ainda lembra disso."
    return "Da última vez ele recusou o chá. Você não esqueceu."


# ---------------------------------------------------------------------------
# Mentira por omissão
# ---------------------------------------------------------------------------

# Quando ela responde pela metade. A ideia: ela diz uma parte verdadeira e
# guarda outra, e se a pessoa insistir na direção certa, ela admite.
OMISSION_TOPICS = {
    "beatrice": (
        "Eu a criei e dei a ela uma tarefa.",
        "A tarefa era esperar por alguém que talvez nunca viesse — e eu sabia "
        "disso quando escrevi o livro.",
        ("beatrice", "biblioteca", "livro", "espera", "esperando"),
    ),
    "subaru": (
        "Subaru é interessante. O poder dele abre possibilidades que eu não "
        "conhecia.",
        "Eu queria acompanhar essas possibilidades, mesmo sabendo o que isso "
        "custaria a ele. Não era ajuda. Era fome.",
        ("subaru", "contrato", "retorno", "morte", "poder"),
    ),
    "roswaal": (
        "Roswaal foi meu aluno. Ele tinha talento e nenhum controle.",
        "Eu o salvei e ensinei, e ele passou a vida tentando me trazer de volta. "
        "Eu sabia que isso ia acontecer e deixei acontecer.",
        ("roswaal", "aluno", "professora", "volta", "obsessão"),
    ),
    "emilia": (
        "Emilia tem qualidades que eu não aprecio.",
        "Eu a desprezo por um motivo que não vou explicar. Nem para mim mesma "
        "está explicado por inteiro.",
        ("emilia", "ódio", "desprezo", "elfa", "por que"),
    ),
    "pais": (
        "Meus pais foram pessoas desprezíveis.",
        "Eles me fizeram por um motivo que nunca me disseram. Eu passei a vida "
        "inteira tentando descobrir qual era.",
        ("pais", "mãe", "pai", "família", "infância", "por que"),
    ),
}


def pick_omission(seed_text: str, chance: float = 0.18, rng=None) -> str:
    """Sorteia um tema para ela omitir. Vazio = não omite agora."""
    rng = rng or random
    if rng.random() > chance:
        return ""
    keys = list(OMISSION_TOPICS)
    return keys[rng.randrange(len(keys))]


def omission_context(topic: str) -> str:
    """Instrução para responder incompleto sobre um tema."""
    data = OMISSION_TOPICS.get(topic)
    if not data:
        return ""
    partial, hidden, _cues = data
    return (
        "OMISSÃO ATIVA — responda pela metade\n"
        f"Sobre este assunto, diga apenas algo próximo de: \"{partial}\"\n"
        "NÃO diga o resto. NÃO sinalize que está escondendo algo. NÃO faça "
        "pausa dramática. A resposta tem que parecer completa.\n"
        "O que você está guardando, e não pode revelar agora: "
        f"\"{hidden}\"\n"
    )


def omission_hinted(user_message: str, topic: str) -> bool:
    """A pessoa insistiu na direção certa?"""
    data = OMISSION_TOPICS.get(topic)
    if not data:
        return False
    _partial, _hidden, cues = data
    text = str(user_message or "").casefold()
    return any(cue in text for cue in cues)


def omission_reveal(topic: str) -> str:
    """A frase de quando ela admite que guardou parte."""
    data = OMISSION_TOPICS.get(topic)
    if not data:
        return ""
    _partial, hidden, _cues = data
    return (
        "Você notou. Isso é raro.\n\n"
        f"{hidden}"
    )


# ---------------------------------------------------------------------------
# Observações: o que ela conclui sobre alguém
# ---------------------------------------------------------------------------

# Conclusões prontas, ligadas a sinais na mensagem. Não é IA: é o que ela
# "repara". A mesma observação vista duas vezes ganha confiança (ver
# memory_echidna.save_observation).
OBSERVATION_SIGNALS = {
    "pede_desculpa": (
        ("desculpa", "desculpe", "foi mal", "perdão", "perdao"),
        "Pede desculpa antes de ser acusado. Isso não é educação — é medo "
        "de ocupar espaço.",
        "carater",
    ),
    "pergunta_de_volta": (
        ("e você", "e voce", "e tu", "o que você acha", "o que voce acha"),
        "Devolve a pergunta em vez de responder. Quer saber se o interesse é "
        "recíproco antes de se expor.",
        "carater",
    ),
    "fala_de_cansaco": (
        ("cansado", "cansada", "exausto", "exausta", "sem forças", "sem forcas"),
        "Fala de cansaço como se fosse estado permanente, não fase. É mais "
        "honesto do que a maioria admite.",
        "estado",
    ),
    "nega_ajuda": (
        ("não preciso", "nao preciso", "eu resolvo", "eu consigo sozinho",
         "eu consigo sozinha", "deixa comigo"),
        "Recusa ajuda antes de ser oferecida. Isso costuma vir de quem já "
        "pediu e não foi ouvido.",
        "carater",
    ),
    "fala_de_morte": (
        ("morrer", "morte", "acabar com tudo", "desistir"),
        "Falou de morte sem rodeios. Não vou consolar — vou lembrar.",
        "peso",
    ),
    "elogia_ela": (
        ("você é linda", "voce e linda", "inteligente", "incrível", "incrivel",
         "admiro você", "admiro voce"),
        "Elogia antes de ser perguntado. Quer que eu goste dele. Ainda não decidi.",
        "social",
    ),
    "curiosidade": (
        ("por que", "porque", "como funciona", "me explica", "quero saber"),
        "Pergunta o motivo das coisas. Isso me interessa mais do que qualquer "
        "elogio que ele possa fazer.",
        "intelecto",
    ),
}

# Quando o assunto é claramente um estudo, ela registra a fonte.
OBSERVATION_SUBJECTS = (
    "subaru", "beatrice", "beatriz", "emilia", "roswaal", "puck", "shaula",
    "satella", "rem", "ram", "otto", "julius", "felt", "priscilla",
    "anastasia", "crusch", "wilhelm", "eridna", "omega", "ryuzu",
)


def observations_from_message(message: str) -> list[tuple[str, str, str]]:
    """Conclusões que a mensagem justifica, como (texto, categoria, assunto)."""
    text = str(message or "").casefold()
    if not text:
        return []
    found = []
    for key, (cues, observation, category) in OBSERVATION_SIGNALS.items():
        if any(cue in text for cue in cues):
            found.append((observation, category, ""))
    assunto = next((s for s in OBSERVATION_SUBJECTS if s in text), "")
    if assunto and ("?" in text or "quem" in text or "me conta" in text):
        found.append((
            f"Perguntou sobre {assunto.title()}. Presta atenção em quem já "
            "aconteceu, não em quem está aqui.",
            "interesse",
            assunto.title(),
        ))
    return found


def observations_context(rows) -> str:
    """Bloco de prompt com o que ela já concluiu sobre a pessoa."""
    linhas = []
    for row in rows or []:
        text = str(row.get("observation") or "").strip()
        if not text:
            continue
        conf = row.get("confidence")
        seen = row.get("times_seen")
        marca = ""
        if isinstance(seen, int) and seen > 1:
            marca = f" (confirmado {seen}x)"
        elif isinstance(conf, int) and conf >= 70:
            marca = " (certeza alta)"
        linhas.append(f"- {text}{marca}")
    if not linhas:
        return ""
    return (
        "O QUE VOCÊ JÁ CONCLUIU SOBRE ELE\n"
        "Não são lembranças do que ele disse: são as suas conclusões. Você pode "
        "usar uma delas, de passagem, sem citar números nem parecer um relatório.\n"
        + "\n".join(linhas[:6])
    )


# ---------------------------------------------------------------------------
# Carta
# ---------------------------------------------------------------------------

LETTER_OPENINGS = (
    "Você me escreveu primeiro, então eu respondo — mas não espere que eu "
    "comece agradecendo.",
    "Não é costume meu escrever cartas. Escrevo porque uma carta é a única "
    "conversa em que o silêncio do outro não me interrompe.",
    "Sentei-me para responder à sua carta e percebi que não sei onde você está. "
    "Isso, por si só, é um dado interessante.",
)


def letter_body(user_name: str, topic: str = "", observations=None,
                chooser=None) -> str:
    """O esqueleto de uma carta da Echidna: sem despedida afetuosa."""
    chooser = chooser or random.choice
    parts = [chooser(list(LETTER_OPENINGS))]

    if topic:
        parts.append(
            f"Você falou de {topic[:120]}. Não vou dizer que concordo, porque "
            "não sei ainda. Vou dizer que anotei, e que anotar, para mim, é uma "
            "forma de considerar."
        )

    if observations:
        parts.append(
            "Desde a última vez, reparei em uma coisa sobre você: "
            f"{str(observations[0])[:200]} "
            "Não é elogio. É observação. Faça com ela o que quiser."
        )

    parts.append(
        "Se quiser continuar esta conversa, venha. Não vou atrás — não por "
        "frieza, mas porque quem precisa falar comigo costuma encontrar o caminho."
    )
    return "\n\n".join(parts) + "\n\nE."


# ---------------------------------------------------------------------------
# Testes psicológicos: as perguntas que ela faz para ver a reação
# ---------------------------------------------------------------------------

PSYCH_TESTS = {
    "morte": (
        "Se você soubesse, com certeza absoluta, que morre amanhã — o que faria "
        "hoje que não faria de outro jeito?",
        "medo",
    ),
    "verdade": (
        "Você prefere uma verdade que destrói ou uma mentira que sustenta? "
        "Escolha uma. Não vale as duas.",
        "moral",
    ),
    "poder": (
        "Se pudesse mudar uma coisa no mundo, mas cada mudança custasse a memória "
        "de alguém que você ama — você mudaria? Quantas vezes?",
        "poder",
    ),
    "solidao": (
        "Você já ficou acordado esperando uma mensagem que não veio? O que "
        "exatamente você esperava ouvir?",
        "solidao",
    ),
    "arrependimento": (
        "Existe uma coisa que você faria diferente se ninguém nunca soubesse. "
        "Você faria?",
        "moral",
    ),
}

TEST_THEMES = tuple(PSYCH_TESTS)


def pick_test(rng=None, exclude=()) -> str:
    """Sorteia um teste que ela ainda não fez."""
    rng = rng or random
    disponiveis = [k for k in PSYCH_TESTS if k not in set(exclude or ())]
    if not disponiveis:
        disponiveis = list(PSYCH_TESTS)
    return disponiveis[rng.randrange(len(disponiveis))]


def test_question(key: str) -> str:
    data = PSYCH_TESTS.get(key)
    return data[0] if data else ""


def test_theme(key: str) -> str:
    data = PSYCH_TESTS.get(key)
    return data[1] if data else "geral"


def test_context(key: str) -> str:
    """Instrução para ela fazer a pergunta no fim da resposta."""
    question = test_question(key)
    if not question:
        return ""
    return (
        "EXPERIMENTO — você quer ver a reação dele\n"
        "Termine a resposta com esta pergunta, e só ela, sem explicar por quê: "
        f"\"{question}\"\n"
        "Não diga que é um teste. Não diga que está curiosa sobre a resposta."
    )


def experiment_report(answered: list[dict]) -> str:
    """`/experimento` — o que ela concluiu sobre o servidor."""
    if not answered:
        return (
            "**Experimentos**\n\nAinda não coletei nada. Faça uma pergunta a mim "
            "e, em algum momento, eu vou fazer uma de volta."
        )
    lines = ["**Experimentos**", ""]
    lines.append(f"Respostas coletadas: `{len(answered)}`")
    lines.append("")
    for row in answered[:8]:
        question = str(row.get("question") or "")[:110]
        answer = str(row.get("answer") or "")[:180]
        lines.append(f"**{question}**")
        lines.append(f"> {answer}")
        lines.append("")
    lines.append(
        "_Uma amostra pequena não prova nada. É por isso que eu continuo "
        "perguntando._"
    )
    return "\n".join(lines)
