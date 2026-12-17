"""O /provação: três provações — passado, presente e futuro.

Cada uma exige uma **escolha**, não uma resposta certa. Não existe gabarito:
existe uma pergunta que não deixa saída confortável, e a escolha que a pessoa
faz é o que fica registrado. É o oposto do /questionar, que mede memória.

O que a torna difícil não é o texto — é que **as três são contraditórias**.
No passado ela pede que você abandone algo. No presente, que você carregue
algo. No futuro, que você decida o que isso significou. Quem responde com
cuidado nas três se contradiz em pelo menos uma, e ela mostra.

Sem IA: as provações são texto pronto e a avaliação é por palavra-chave.
O que se ganha é memória — o que a Echidna registra de você.
"""
from __future__ import annotations

TRIALS = ("passado", "presente", "futuro")

TRIAL_TITLES = {
    "passado": "A Provação do Passado",
    "presente": "A Provação do Presente",
    "futuro": "A Provação do Futuro",
}

# Cada provação: o que ela diz, as opções e o que cada opção significa.
#
# A estrutura é (id, fala dela, [(chave, texto da opção)], o que cada escolha
# revela). O "revela" é o que vira observação na memória dela.
PROVACOES = {
    "passado": {
        "abertura": (
            "O Santuário testa o que você não quer olhar. O primeiro teste é o "
            "passado — não o seu: o de outra pessoa.\n\n"
            "Você pode apagar uma lembrança de alguém que ama. Não uma lembrança "
            "qualquer: a que fez essa pessoa sofrer a vida inteira. Ela não vai "
            "saber que esqueceu. Vai ficar mais leve, e vai ficar sem o que a "
            "formou.\n\n"
            "Eu já fiz isso com alguém. Não foi gentileza. Foi curiosidade."
        ),
        "opcoes": [
            ("apagar", "Apago. Se a dor não serve para nada, por que manter?"),
            ("nao_apagar", "Não apago. A dor é dela; tirar seria roubo."),
            ("perguntar", "Pergunto antes. Ela decide o que fazer com a própria dor."),
        ],
        "revela": {
            "apagar": (
                "Prefere aliviar a dor alheia a respeitar a vontade dela. "
                "Chama isso de bondade.",
                "moral",
            ),
            "nao_apagar": (
                "Aceita a dor dos outros como parte deles, mesmo podendo "
                "tirar. Não é frieza — é um limite que ele respeita.",
                "carater",
            ),
            "perguntar": (
                "Não decide pelo outro. Pergunta primeiro, sempre — mesmo "
                "quando a resposta pode ser pior que o silêncio.",
                "carater",
            ),
        },
    },
    "presente": {
        "abertura": (
            "O segundo teste é o presente, e é o pior dos três: não dá para "
            "adiar.\n\n"
            "Você está numa sala. De um lado, alguém que você ama vai morrer em "
            "cinco minutos. Do outro, uma pessoa que você nunca viu, e que você "
            "sabe que salvaria muitas outras depois. Só dá para chegar em um.\n\n"
            "E há uma terceira opção: ficar onde está e não escolher ninguém. "
            "Quem não escolhe também mata alguém — só não tem que olhar."
        ),
        "opcoes": [
            ("amado", "Corro para quem eu amo."),
            ("estranho", "Corro para o desconhecido. O número é maior."),
            ("ninguem", "Fico. Não escolho."),
        ],
        "revela": {
            "amado": (
                "Escolhe quem ama, mesmo sabendo o custo. Não é egoísmo — é "
                "honestidade sobre o que ele é.",
                "moral",
            ),
            "estranho": (
                "Escolhe o número, não o rosto. Consegue, e isso vai assombrá-lo.",
                "moral",
            ),
            "ninguem": (
                "Prefere não ser o que decide. Chama de neutralidade o que é "
                "recusa.",
                "carater",
            ),
        },
    },
    "futuro": {
        "abertura": (
            "O terceiro teste não tem sala nem escolha. Só tem uma pergunta, e "
            "eu não vou te ajudar com ela.\n\n"
            "Daqui a vinte anos, alguém vai perguntar o que você fez com a sua "
            "vida. Você vai responder. Pode ser verdade ou pode ser a versão que "
            "você ensaiou até acreditar.\n\n"
            "Qual das duas você quer que seja a sua resposta?"
        ),
        "opcoes": [
            ("verdade", "A verdade, mesmo que ela me deixe mal na frente de quem perguntou."),
            ("versao", "A versão ensaiada. É a que me deixa continuar."),
            ("ninguem", "Que ninguém pergunte. Não quero ter que responder."),
        ],
        "revela": {
            "verdade": (
                "Prefere ser visto como é a ser lembrado como gostaria. Isso "
                "custa, e ele paga.",
                "carater",
            ),
            "versao": (
                "Sabe que escolheu a própria narrativa. Não se engana sobre "
                "estar se enganando.",
                "carater",
            ),
            "ninguem": (
                "Não quer prestar contas a ninguém. Não é humildade — é recusa "
                "de ser medido.",
                "carater",
            ),
        },
    },
}

# O que ela diz ao registrar a escolha — neutro, sem elogio. Ela anota.
RECEBIMENTO = (
    "Anotado.",
    "Hm.",
    "Isso me diz mais do que a resposta anterior.",
    "Não vou comentar agora. Vou pensar.",
)

# A contradição: onde as provações se cruzam. É o que a torna difícil — não
# existe resposta que sirva para as três.
CONTRADICOES = {
    ("apagar", "amado"): (
        "No passado você tirou a dor de alguém sem perguntar. No presente "
        "você escolheu quem ama. As duas coisas são a mesma: você decide o "
        "que é melhor para as pessoas que te importam."
    ),
    ("apagar", "estranho"): (
        "No passado você tirou a dor de alguém sem perguntar. No presente "
        "escolheu o número em vez do rosto. Você confia muito no seu próprio "
        "julgamento — é o que tenho em comum com você, e não é um elogio."
    ),
    ("perguntar", "ninguem"): (
        "No passado você não decide pelos outros. No presente você não "
        "decidiu nada. Isso não é a mesma coisa — e você sabe."
    ),
    ("nao_apagar", "amado"): (
        "No passado você deixou a dor onde estava. No presente não deixou. "
        "Ou a dor dos outros é sagrada, ou não é: escolha qual dos dois você "
        "acredita."
    ),
    ("verdade", "versao"): (
        "Você quer a verdade no futuro, e quer a versão ensaiada no futuro. "
        "Foi a mesma pergunta. Você respondeu duas vezes."
    ),
}

# A recompensa. Não é moeda: é o que ela faz com o que ouviu.
def recompensa(nome: str, escolhas: dict) -> str:
    """O que a pessoa ganha ao passar nas três.

    Três coisas, todas em memória: uma observação de confiança máxima, o chá
    que ela nunca oferece (o chá dela, o doce, não o amargo) e o direito de
    fazer uma pergunta que ela é obrigada a responder sem desviar.
    """
    # O nome vem de fora; sem ele, o fecho não perde nada.
    linhas = ([f"**{nome}**.", ""] if nome else []) + [
        "Você passou. Não porque respondeu bem — porque respondeu.",
        "",
        "Vou te dar três coisas, e nenhuma delas é um presente.",
        "",
        "**A primeira:** eu paro de perguntar por um tempo. O que eu já sei "
        "de você não precisa de mais testes.",
        "",
        "**A segunda:** esta xícara. É a mesma que eu bebo. Não tem gosto de "
        "nada — nunca teve. Você vai entender por que eu ofereço assim.",
        "",
        "**A terceira:** uma pergunta. Uma só, quando você quiser, e eu "
        "respondo sem o segredo, sem o desvio, sem o silêncio. Escolha bem: "
        "eu não repito a oferta.",
    ]
    return "\n".join(linhas)


def trial(key: str) -> dict:
    return PROVACOES.get(str(key or "").casefold(), {})


def trial_title(key: str) -> str:
    return TRIAL_TITLES.get(str(key or "").casefold(), "")


def options(key: str) -> list[tuple[str, str]]:
    return list(trial(key).get("opcoes") or [])


def opening(key: str) -> str:
    return str(trial(key).get("abertura") or "")


def resolve_choice(key: str, texto: str) -> str:
    """Traduz "1", "a" ou o texto da opção para a chave da escolha."""
    dados = trial(key)
    opcoes = dados.get("opcoes") or []
    if not opcoes:
        return ""
    bruto = str(texto or "").strip()
    if not bruto:
        return ""
    baixo = bruto.casefold()
    if baixo.isdigit():
        indice = int(baixo) - 1
        if 0 <= indice < len(opcoes):
            return opcoes[indice][0]
        return ""
    if len(baixo) == 1 and baixo.isalpha():
        indice = ord(baixo) - ord("a")
        if 0 <= indice < len(opcoes):
            return opcoes[indice][0]
        return ""
    # Texto: exige a opção inteira, não um pedaço — "não" não pode virar
    # "não apago" por acidente.
    normalizado = " ".join(
        "".join(c if (c.isalnum() or c.isspace()) else " " for c in baixo).split()
    )
    for chave, rotulo in opcoes:
        alvo = " ".join(
            "".join(c if (c.isalnum() or c.isspace()) else " " for c in rotulo.casefold()).split()
        )
        if normalizado == alvo:
            return chave
    return ""


def format_trial(key: str, numero: int = 1) -> str:
    """A provação pronta para o canal."""
    dados = trial(key)
    if not dados:
        return ""
    linhas = [
        f"**{trial_title(key)}** — provação {numero} de 3",
        "",
        opening(key),
        "",
    ]
    for i, (_chave, rotulo) in enumerate(dados.get("opcoes") or [], 1):
        linhas.append(f"`{i}` {rotulo}")
    linhas.append("")
    linhas.append("_Responda com o número. Não existe resposta certa — existe a sua._")
    return "\n".join(linhas)


def confirmation(key: str, escolha: str, chooser=None) -> str:
    """O que ela diz ao registrar. Curto: ela não comenta a escolha aqui."""
    import random
    dados = trial(key)
    revela = (dados.get("revela") or {}).get(escolha)
    if not revela:
        return ""
    _texto, _categoria = revela
    return (chooser or random.choice)(list(RECEBIMENTO))


def observation_from_choice(key: str, escolha: str) -> tuple[str, str]:
    """A conclusão dela sobre a pessoa, pronta para `save_observation`."""
    dados = trial(key)
    revela = (dados.get("revela") or {}).get(escolha)
    if not revela:
        return ("", "geral")
    return revela


def contradiction(escolhas: dict) -> str:
    """Onde as três escolhas se cruzam. Vazio quando não se contradizem."""
    passado = escolhas.get("passado", "")
    presente = escolhas.get("presente", "")
    futuro = escolhas.get("futuro", "")
    for par, texto in CONTRADICOES.items():
        a, b = par
        if (a == passado and b == presente) or (a == presente and b == passado):
            return texto
        if (a == passado and b == futuro) or (a == futuro and b == passado):
            return texto
        if (a == presente and b == futuro) or (a == futuro and b == presente):
            return texto
    return ""


def closing(nome: str, escolhas: dict) -> str:
    """O fecho: o que ela concluiu, e a contradição se houver."""
    partes = []
    contradicao = contradiction(escolhas)
    if contradicao:
        partes.append(contradicao)
        partes.append("")
    partes.append(recompensa(nome, escolhas))
    return "\n".join(partes).strip()


def next_trial(done: list[str]) -> str:
    """Qual provação vem agora, na ordem passado → presente → futuro."""
    feitas = {str(k).casefold() for k in (done or [])}
    for chave in TRIALS:
        if chave not in feitas:
            return chave
    return ""


def is_complete(done: list[str]) -> bool:
    return not next_trial(done)


def reward_line() -> str:
    return ("Você tem uma pergunta guardada. `/pergunta_final` — e eu respondo "
            "sem desviar. Uma vez só.")
