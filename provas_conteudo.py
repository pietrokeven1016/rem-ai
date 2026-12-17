"""O conteúdo das nove etapas das Provações da Echidna.

Aqui só mora o **texto**: o enunciado, as respostas aceitas, as dicas e as
falas. Nenhuma lógica de banco, nenhum Discord. Assim dá para testar o
conteúdo sozinho — e conferir que a resposta certa é aceita e que o gabarito
bate com o método de resolução descrito.

As três provações seguem a especificação:

    Passado  (P1, P2, P3)   acróstico, palavra invertida, binário → ASCII
    Presente (PR1, PR2, PR3) César, Morse, A1Z26
    Futuro   (F1, F2, F3)    Políbio, constelação, Vigenère
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Identificadores
# ---------------------------------------------------------------------------

TRIAL_PASSADO = "passado"
TRIAL_PRESENTE = "presente"
TRIAL_FUTURO = "futuro"

# A ordem obrigatória. Ninguém pula etapa: a próxima é sempre a seguinte
# nesta lista.
STAGE_ORDER = ("P1", "P2", "P3", "PR1", "PR2", "PR3", "F1", "F2", "F3")

TRIAL_STAGES = {
    TRIAL_PASSADO: ("P1", "P2", "P3"),
    TRIAL_PRESENTE: ("PR1", "PR2", "PR3"),
    TRIAL_FUTURO: ("F1", "F2", "F3"),
}

TRIAL_TITLES = {
    TRIAL_PASSADO: "Provação I — O Arquivo das Memórias Esquecidas",
    TRIAL_PRESENTE: "Provação II — A Frequência do Silêncio",
    TRIAL_FUTURO: "Provação III — O Destino das Estrelas",
}

TRIAL_THEMES = {
    TRIAL_PASSADO: "Passado",
    TRIAL_PRESENTE: "Presente",
    TRIAL_FUTURO: "Futuro",
}

# Como a etapa é resolvida, em uma linha. Serve de legenda no embed e de
# documentação viva: o teste confere que o gabarito bate com isto.
STAGE_METHODS = {
    "P1": "Primeira letra de cada linha",
    "P2": "Leitura de trás para frente",
    "P3": "Cada grupo de 8 bits em ASCII",
    "PR1": "Cifra de César, 3 posições para trás",
    "PR2": "Código Morse internacional",
    "PR3": "A1Z26: A=1, B=2, C=3…",
    "F1": "Quadrado de Políbio: linha, depois coluna",
    "F2": "Intensidade decrescente das estrelas",
    "F3": "Cifra de Vigenère com a chave CHAV",
}

# ---------------------------------------------------------------------------
# As etapas
# ---------------------------------------------------------------------------
#
# `respostas` guarda todas as formas aceitas: a canônica e variações sem
# acento. O jogador não é punido por digitar "memória" em vez de "MEMORIA".

STAGES = {
    # -----------------------------------------------------------------
    # PROVAÇÃO I — O ARQUIVO DAS MEMÓRIAS ESQUECIDAS
    # -----------------------------------------------------------------
    "P1": {
        "trial": TRIAL_PASSADO,
        "ordinal": 1,
        "title": "O Acróstico",
        "puzzle": (
            "**E**ntre milhares de livros, alguns escondem segredos.\n"
            "**S**omente aqueles que observam encontram respostas.\n"
            "**P**áginas antigas guardam histórias esquecidas.\n"
            "**E**m cada registro existe uma pequena verdade.\n"
            "**L**embre-se de que nem tudo está escrito diretamente.\n"
            "**H**á mensagens que precisam ser descobertas.\n"
            "**O**lhe atentamente para aquilo que inicia cada linha."
        ),
        "respostas": ("espelho",),
        "hints": (
            "A mensagem não está escondida no meio das frases.",
            "Observe como cada linha começa.",
        ),
    },
    "P2": {
        "trial": TRIAL_PASSADO,
        "ordinal": 2,
        "title": "A Palavra Invertida",
        "puzzle": "```\nAIROMEM\n```",
        "respostas": ("memoria",),
        "hints": (
            "Será que a mensagem está sendo apresentada da maneira convencional?",
            "Experimente começar a leitura pela extremidade oposta.",
        ),
    },
    "P3": {
        "trial": TRIAL_PASSADO,
        "ordinal": 3,
        "title": "O Código Binário",
        "puzzle": "```text\n01010011\n01000001\n01001100\n01000001\n```",
        "respostas": ("sala",),
        "hints": (
            "Esses números representam letras, não quantidades.",
            "Cada grupo possui oito dígitos e pode ser convertido utilizando "
            "uma tabela de caracteres.",
        ),
    },

    # -----------------------------------------------------------------
    # PROVAÇÃO II — A FREQUÊNCIA DO SILÊNCIO
    # -----------------------------------------------------------------
    "PR1": {
        "trial": TRIAL_PRESENTE,
        "ordinal": 1,
        "title": "A Cifra de César",
        "puzzle": "```\nD SURALPD SLVWD XVD PRUVH\n```",
        "respostas": ("a proxima pista usa morse",),
        "hints": (
            "O alfabeto pode ser tratado como um círculo.",
            "Desloque cada letra três posições para trás.",
        ),
    },
    "PR2": {
        "trial": TRIAL_PRESENTE,
        "ordinal": 2,
        "title": "O Código Morse",
        "puzzle": "```\n-. ..- -- . .-. --- ...\n```",
        "respostas": ("numeros",),
        "hints": (
            "Nem toda comunicação precisa utilizar um alfabeto convencional.",
            "Os pontos e traços representam letras. Procure o alfabeto "
            "internacional de Morse.",
        ),
    },
    "PR3": {
        "trial": TRIAL_PRESENTE,
        "ordinal": 3,
        "title": "A Sequência Numérica",
        "puzzle": "```\n6 - 21 - 20 - 21 - 18 - 15\n```",
        "respostas": ("futuro",),
        "hints": (
            "Você já descobriu qual tipo de informação precisa utilizar. "
            "Agora falta encontrar a correspondência.",
            "A=1, B=2, C=3... Converta cada número em sua respectiva letra.",
        ),
    },

    # -----------------------------------------------------------------
    # PROVAÇÃO III — O DESTINO DAS ESTRELAS
    # -----------------------------------------------------------------
    "F1": {
        "trial": TRIAL_FUTURO,
        "ordinal": 1,
        "title": "O Quadrado de Políbio",
        "puzzle": (
            "```\n15 - 43 - 44 - 42 - 15 - 31 - 11\n```\n\n"
            "```\n"
            "    1   2   3   4   5\n"
            "1   A   B   C   D   E\n"
            "2   F   G   H  I/J  K\n"
            "3   L   M   N   O   P\n"
            "4   Q   R   S   T   U\n"
            "5   V   W   X   Y   Z\n"
            "```\n"
            "_Cada par representa primeiro a linha e depois a coluna._"
        ),
        "respostas": ("estrela",),
        "hints": (
            "Não tente interpretar os números individualmente. Eles possuem "
            "uma relação entre si.",
            "Cada par representa uma coordenada: primeiro a linha, depois a coluna.",
        ),
        # F1 tem a interação especial: a resposta certa NÃO avança direto.
        # Ela libera o botão "Inserir resposta", que abre o modal.
        "modal": {
            "button": "Inserir resposta",
            "title": "A primeira previsão",
            "description": "Qual palavra está escondida nas coordenadas?",
            "field": "Sua resposta",
            "respostas": ("estrela",),
        },
    },
    "F2": {
        "trial": TRIAL_FUTURO,
        "ordinal": 2,
        "title": "A Constelação",
        "puzzle": (
            "Cinco estrelas. Cinco intensidades. Nenhuma ordem visível.\n\n"
            "```\n"
            "Estrela   Intensidade   Letra\n"
            "   A           3           A\n"
            "   B           5           C\n"
            "   C           1           E\n"
            "   D           4           H\n"
            "   E           2           V\n"
            "```\n"
            "_A posição no desenho não diz nada. A intensidade diz tudo._"
        ),
        # A resposta é a sequência de botões, não um texto. As letras
        # formadas (C H A V E) são a descoberta da etapa.
        "respostas": ("bdcea",),
        "sequence": ("B", "D", "A", "E", "C"),
        "sequence_word": "CHAVE",
        "hints": (
            "A posição das estrelas no desenho não determina a ordem em que "
            "devem ser lidas.",
            "Organize os cinco níveis de intensidade em ordem decrescente e "
            "leia as letras correspondentes.",
        ),
    },
    "F3": {
        "trial": TRIAL_FUTURO,
        "ordinal": 3,
        "title": "A Cifra de Vigenère",
        "puzzle": (
            "```\nCIRV\n```\n\n"
            "Chave: `CHAV`\n\n"
            "_A=0 até Z=25. A palavra da constelação tem mais serventia do que "
            "apenas nomear o que você viu._"
        ),
        "respostas": ("abra",),
        "hints": (
            "A palavra descoberta na constelação possui uma utilidade além de "
            "simplesmente identificar o objeto.",
            "Procure uma cifra que utiliza uma palavra como chave. Utilize a "
            "chave CHAV para decifrar CIRV.",
        ),
    },
}

# A tabela da constelação, separada para o teste conferir a ordem.
CONSTELACAO = (
    ("A", 3, "A"),
    ("B", 5, "C"),
    ("C", 1, "E"),
    ("D", 4, "H"),
    ("E", 2, "V"),
)

# O título da recompensa final.
TITULO_FINAL = "Desbravador da Ganância"
TITULO_DESCRICAO = (
    "Aquele que atravessou as memórias do passado, compreendeu os segredos do "
    "presente e desvendou os mistérios do futuro. Sua curiosidade despertou o "
    "interesse da própria Bruxa da Ganância."
)
TITULO_ORIGEM = "Provações da Echidna"


# ---------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------

def stage(stage_id: str) -> dict:
    return STAGES.get(str(stage_id or "").upper(), {})


def exists(stage_id: str) -> bool:
    return str(stage_id or "").upper() in STAGES


def stage_title(stage_id: str) -> str:
    return str(stage(stage_id).get("title") or "")


def trial_of(stage_id: str) -> str:
    return str(stage(stage_id).get("trial") or "")


def ordinal(stage_id: str) -> int:
    return int(stage(stage_id).get("ordinal") or 0)


def next_stage(stage_id: str) -> str:
    """A etapa seguinte na ordem, ou "" se era a última."""
    chave = str(stage_id or "").upper()
    if chave not in STAGE_ORDER:
        return ""
    indice = STAGE_ORDER.index(chave)
    if indice + 1 >= len(STAGE_ORDER):
        return ""
    return STAGE_ORDER[indice + 1]


def first_stage() -> str:
    return STAGE_ORDER[0]


def last_stage() -> str:
    return STAGE_ORDER[-1]


def trial_stages(trial: str) -> tuple[str, ...]:
    return TRIAL_STAGES.get(str(trial or "").casefold(), ())


def hints(stage_id: str) -> tuple[str, str]:
    """As duas dicas da etapa, na ordem."""
    return tuple(stage(stage_id).get("hints") or ("", ""))


def hint(stage_id: str, numero: int) -> str:
    """A dica 1 ou 2 (numero=1 ou 2). Fora do intervalo devolve ""."""
    lista = hints(stage_id)
    try:
        indice = int(numero) - 1
    except (TypeError, ValueError):
        return ""
    if 0 <= indice < len(lista):
        return str(lista[indice])
    return ""


def accepted_answers(stage_id: str) -> tuple[str, ...]:
    return tuple(stage(stage_id).get("respostas") or ())


def has_modal(stage_id: str) -> bool:
    return bool(stage(stage_id).get("modal"))


def modal_config(stage_id: str) -> dict:
    return dict(stage(stage_id).get("modal") or {})


def has_sequence(stage_id: str) -> bool:
    return bool(stage(stage_id).get("sequence"))


def sequence_of(stage_id: str) -> tuple[str, ...]:
    return tuple(stage(stage_id).get("sequence") or ())


def sequence_word(stage_id: str) -> str:
    return str(stage(stage_id).get("sequence_word") or "")


def trial_title(trial: str) -> str:
    return TRIAL_TITLES.get(str(trial or "").casefold(), "")


def trial_theme(trial: str) -> str:
    return TRIAL_THEMES.get(str(trial or "").casefold(), "")


def method(stage_id: str) -> str:
    return STAGE_METHODS.get(str(stage_id or "").upper(), "")


def stages_of_trial(trial: str) -> list[dict]:
    """As etapas de uma provação, em ordem, com o id incluído."""
    resultado = []
    for chave in trial_stages(trial):
        dados = dict(stage(chave))
        dados["id"] = chave
        resultado.append(dados)
    return resultado


def progress_label(stage_id: str) -> str:
    """Ex.: "Provação I — O Arquivo… · etapa 2 de 9"."""
    chave = str(stage_id or "").upper()
    if chave not in STAGE_ORDER:
        return ""
    indice = STAGE_ORDER.index(chave) + 1
    return (
        f"{trial_title(trial_of(chave))} · etapa {indice} de {len(STAGE_ORDER)}"
    )
