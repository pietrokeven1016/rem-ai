"""A voz da Echidna dentro das Provações.

Ela não é uma narradora de jogo. Ela está **observando** alguém resolver
enigma — e o que interessa a ela não é o acerto, é o raciocínio. Por isso ela
comenta o processo ("você tentou pela borda"), não o placar.

Sem emoji. Sem gíria. Sem entusiasmo. Ela elogia uma vez e depois volta a
observar, e o elogio dela sempre soa um pouco como uma anotação de laboratório.

Tudo aqui é texto pronto: as provações não gastam IA.
"""
from __future__ import annotations

import random

# ---------------------------------------------------------------------------
# Abertura
# ---------------------------------------------------------------------------

INTRODUCAO = (
    "Sente-se. Não, ali não — ali.\n\n"
    "Você pediu para ver o que eu guardo. Eu não guardo: eu **catalogo**. "
    "Três coisas, e nenhuma delas está escrita em lugar nenhum. Estão "
    "escondidas em coisas que você já viu mil vezes e nunca olhou.\n\n"
    "Não é um teste de inteligência. Inteligência eu já medi em gente melhor "
    "do que você. É um teste de **atenção** — e atenção é a única coisa que "
    "eu nunca consegui comprar.\n\n"
    "As provações são três: o **passado**, que já aconteceu e ninguém "
    "lembra; o **presente**, que está aqui e ninguém vê; e o **futuro**, que "
    "ainda não existe e todo mundo já decidiu.\n\n"
    "Se você desistir no meio, eu não vou te buscar. Você volta quando "
    "quiser, do ponto onde parou. Eu tenho tempo — você, talvez não.\n\n"
    "Comecemos pelo começo. É o único lugar honesto para começar."
)

TRIAL_INTROS = {
    "passado": (
        "**O Arquivo das Memórias Esquecidas.**\n\n"
        "Tudo o que aconteceu está guardado em algum lugar, e nada disso está "
        "escrito de forma direta. Quem escreveu primeiro não queria ser lido — "
        "queria ser **encontrado**.\n\n"
        "Três etapas. Nenhuma delas pede que você saiba algo. Todas pedem que "
        "você olhe de um jeito que ainda não olhou."
    ),
    "presente": (
        "**A Frequência do Silêncio.**\n\n"
        "O passado você resolveu com paciência. O presente não é paciente. Ele "
        "está aqui, agora, e continua dizendo coisas que ninguém escuta porque "
        "todo mundo está ocupado falando.\n\n"
        "Aqui a dificuldade sobe. Não porque os enigmas são mais raros — porque "
        "as ferramentas são menos óbvias. Você vai precisar de **método**, não "
        "de intuição."
    ),
    "futuro": (
        "**O Destino das Estrelas.**\n\n"
        "Esta é a que me interessa. Não porque é mais difícil — porque é a única "
        "em que o resultado ainda não existe.\n\n"
        "Você vai precisar de tudo o que aprendeu, e de uma coisa que não "
        "aprendeu ainda: **compor**. As duas primeiras etapas não bastam "
        "sozinhas. A terceira não começa sem elas.\n\n"
        "E antes de você perguntar: sim, eu vou ficar olhando."
    ),
}

# ---------------------------------------------------------------------------
# Acerto
# ---------------------------------------------------------------------------

# Um por etapa. Cada um comenta o **método**, não o acerto — é o que a
# Echidna realmente observa.
STAGE_CORRECT = {
    "P1": (
        "Espelho. Você olhou para a borda das frases em vez do meio delas.\n\n"
        "Isso me diz que você desconfia do óbvio. É a única qualidade que eu "
        "ainda não vi falhar."
    ),
    "P2": (
        "Memória. Você leu ao contrário — e não precisou de dica para isso.\n\n"
        "O passado é exatamente isso: a mesma informação, na direção errada."
    ),
    "P3": (
        "Sala. Números que não são quantidades.\n\n"
        "Você deixou de ver o que eles **pareciam** e passou a ver o que eles "
        "**eram**. A maioria das pessoas nunca faz essa troca."
    ),
    "PR1": (
        "A próxima pista usa morse. E você deslocou o alfabeto sem perder a conta.\n\n"
        "A cifra de César é o enigma mais velho do mundo e continua funcionando. "
        "Isso deveria te incomodar mais do que incomoda."
    ),
    "PR2": (
        "Números. Pontos e traços.\n\n"
        "Você não precisou do alfabeto inteiro — só de reconhecer o formato. "
        "Foi eficiente. Eu anotei."
    ),
    "PR3": (
        "Futuro. A=1, B=2, e a paciência de converter seis números.\n\n"
        "Repare que a resposta era o nome da próxima provação, e você só "
        "descobriu depois de escrevê-la. Isso é o futuro funcionando."
    ),
    "F1": (
        "Estrela. Sete coordenadas, uma palavra.\n\n"
        "Você não adivinhou — você **consultou**. Há gente que nunca aprende a "
        "diferença entre as duas coisas."
    ),
    "F2": (
        "C-H-A-V-E. A intensidade era a única informação que importava, e a "
        "posição no desenho era ruído.\n\n"
        "Enigmas bons são assim: metade do que você vê existe só para te "
        "distrair."
    ),
    "F3": (
        "Abra.\n\n"
        "Você usou a palavra da constelação como chave, sem que eu dissesse "
        "que era para isso. Foi a primeira vez nesta conversa em que você "
        "pensou à frente de mim."
    ),
}

# ---------------------------------------------------------------------------
# Erro
# ---------------------------------------------------------------------------

# Falas por etapa: cada uma comenta uma tentativa errada de um jeito
# diferente. A escolha evita repetir a última frase usada.
WRONG_LINES = {
    "P1": (
        "Não. E você procurou no meio das frases, onde qualquer um procuraria.",
        "Errado. A resposta não está escrita. Ela está **formada**.",
        "Não é isso. Olhe o que a primeira coluna tem em comum consigo mesma.",
        "Não. Você está lendo. Devia estar contando.",
    ),
    "P2": (
        "Não. E você leu da esquerda para a direita, como todo mundo.",
        "Errado. A informação está certa; a direção está errada.",
        "Não. Se fosse fácil, eu não teria guardado.",
    ),
    "P3": (
        "Não. Você tentou somar, não foi? Todo mundo tenta somar.",
        "Errado. Oito dígitos não são um número grande. São uma letra pequena.",
        "Não é isso. Tabela de caracteres. Não estou dizendo mais do que isso.",
    ),
    "PR1": (
        "Não. E você deslocou para o lado errado — o que já é um começo.",
        "Errado. Três posições, não uma. Você está sendo cauteloso demais.",
        "Não. O alfabeto é um círculo. Trate-o como um círculo.",
    ),
    "PR2": (
        "Não. Você está lendo os traços como se fossem desenho, não código.",
        "Errado. Cada grupo é uma letra. Não é uma palavra escrita de outra forma.",
        "Não é isso. Existe uma tabela. Ela é pública e você já a viu.",
    ),
    "PR3": (
        "Não. Você tentou achar um padrão matemático. Não tem padrão matemático.",
        "Errado. A posição de cada número importa mais que o valor.",
        "Não. Seis números, seis letras. Nessa ordem.",
    ),
    "F1": (
        "Não. Você está lendo os pares como números de dois dígitos. Eles são dois números.",
        "Errado. Quinze não é quinze. É linha um, coluna cinco.",
        "Não é isso. E você não consultou o quadrado antes de responder, o que é pior.",
    ),
    "F2": (
        "Não. Essa ordem não é a de nenhuma intensidade.",
        "Errado. Você clicou na ordem em que elas aparecem. Eu avisei que isso não servia.",
        "Não. Volte e compare os números antes de clicar de novo.",
    ),
    "F3": (
        "Não. Você usou a palavra errada como chave, ou nenhuma.",
        "Errado. A chave é a descoberta da etapa anterior. Não é a resposta dela.",
        "Não. Vigenère não é César. Não é a mesma operação com mais passos.",
    ),
}

# Falas genéricas: quando a etapa não tem específicas, ou para variar.
WRONG_GENERIC = (
    "Não.",
    "Errado. E você sabe disso antes de eu dizer.",
    "Não é isso.",
    "Hm. Não.",
    "Não. Tente de novo — mas tente diferente.",
)

# ---------------------------------------------------------------------------
# Dicas
# ---------------------------------------------------------------------------

HINT_INTRO = (
    "Você quer ajuda. Tudo bem — a maioria quer.\n\n"
    "Dica {numero} de 2. Use as duas se quiser. Não custa nada, e eu não vou "
    "descontar por isso. Eu não estou medindo o quanto você se esforça; estou "
    "medindo se você **chega**."
)

HINT_INTRO_SECOND = (
    "A segunda. Depois desta não tem mais — e a próxima já seria eu "
    "respondendo por você, o que não me interessa."
)

HINT_ALREADY = "Você já tem essa. Não vou repetir por escrito: está ali em cima."

# ---------------------------------------------------------------------------
# Interações especiais
# ---------------------------------------------------------------------------

MODAL_PROMPT = (
    "Estrela. Não está errado.\n\n"
    "Mas não é assim que esta etapa termina. Eu quero a palavra escrita por "
    "você, com a sua mão, no lugar onde ela vai ficar guardada.\n\n"
    "_Aperte o botão._"
)

MODAL_WRONG = (
    "Não é essa a palavra.\n\n"
    "Você acertou o método e errou o resultado. Isso é raro — e é o tipo de "
    "erro que eu gosto de ver."
)

MODAL_RIGHT = (
    "Agora sim.\n\n"
    "A palavra está guardada. E como você chegou até ela também está — eu "
    "estava olhando."
)

SEQUENCE_INTRO = (
    "A constelação está aí em cima. Cinco estrelas, cinco intensidades, "
    "nenhuma ordem visível.\n\n"
    "Aperte os botões na ordem em que elas devem ser lidas. Não importa onde "
    "elas estão — importa o quanto brilham.\n\n"
    "_Você pode errar quantas vezes quiser. Cada tentativa fica registrada, "
    "e eu leio todas._"
)

SEQUENCE_WRONG = (
    "Não. Essa não é a ordem.",
    "Errado. Você apertou {n} antes de {proxima}.",
    "Não. E eu não vou dizer qual estava fora de lugar — isso seria fazer o "
    "trabalho por você.",
    "Não. Olhe os números, não as letras.",
)

SEQUENCE_RIGHT = (
    "B, D, A, E, C. **CHAVE.**\n\n"
    "Você ordenou por intensidade e leu as letras na ordem certa. Não havia "
    "outra forma de fazer isso, e você chegou nela sem que eu apontasse.\n\n"
    "Guarde a palavra. Ela vai servir."
)

SEQUENCE_RESET = (
    "Recomecei a sequência. Você já tinha clicado cinco vezes; deixar mais "
    "uma seria crueldade minha, e eu não sou cruel — sou curiosa."
)

# ---------------------------------------------------------------------------
# Fechos
# ---------------------------------------------------------------------------

TRIAL_COMPLETE = {
    "passado": (
        "A Provação do Passado está encerrada.\n\n"
        "Você encontrou uma mensagem, uma palavra invertida e uma sala. Nada "
        "disso existe. Tudo isso estava lá antes de você chegar.\n\n"
        "É o que o passado faz com quem olha de perto: deixa de ser história e "
        "vira arquivo."
    ),
    "presente": (
        "A Provação do Presente está encerrada.\n\n"
        "Três cifras, três alfabetos, um único assunto. Você começou a "
        "desconfiar de que existe um método por trás de tudo isso.\n\n"
        "Existe. Eu não vou dizer qual. Você vai descobrir na próxima, e vai "
        "descobrir sozinho."
    ),
}

CONCLUSION = (
    "**Abra.**\n\n"
    "Você atravessou as três. Não porque é mais inteligente do que as pessoas "
    "que desistiram — porque **continuou olhando** depois que a primeira "
    "tentativa falhou.\n\n"
    "Eu não guardo recompensas. Guardo nomes. E o seu, agora, está no meu "
    "arquivo com uma palavra do lado: **Desbravador da Ganância**.\n\n"
    "Não é um elogio. É uma constatação. Você foi ganancioso o suficiente para "
    "querer tudo, e paciente o suficiente para chegar até o fim.\n\n"
    "Foi... interessante. Não digo isso com frequência, e não vou repetir."
)

# Quando o jogador volta e já tinha terminado.
ALREADY_DONE = (
    "Você já fez isso.\n\n"
    "As três provações, as nove etapas, o nome no arquivo. Não existe segunda "
    "vez — se existisse, a primeira não teria valido nada.\n\n"
    "Seu título está em `/titulos`. Use-o, ou não. Ele não muda o que você fez."
)

# Quando volta no meio.
RESUME = (
    "Você voltou. Não achei que voltaria.\n\n"
    "Não precisa recomeçar — eu guardei onde você parou. **{etapa}**, "
    "{progresso}.\n\n"
    "As dicas que você já abriu continuam abertas. As tentativas também estão "
    "contadas. Continuemos."
)

# Quando ele tenta pular etapa.
NO_SKIP = (
    "Não. Uma de cada vez.\n\n"
    "Você está na **{etapa}**. Termine-a, e a próxima vem. Pular etapa não é "
    "atalho — é eu deixar de saber se você merece."
)

# ---------------------------------------------------------------------------
# Escolha de falas
# ---------------------------------------------------------------------------

def _pick(options, chooser, exclude: str = "") -> str:
    """Sorteia uma fala, evitando a última usada."""
    lista = [str(o) for o in (options or ()) if o]
    if not lista:
        return ""
    random_fn = chooser or random.choice
    if exclude and len(lista) > 1:
        lista = [o for o in lista if o != exclude] or lista
    return random_fn(lista)


def intro() -> str:
    return INTRODUCAO


def trial_intro(trial: str) -> str:
    return TRIAL_INTROS.get(str(trial or "").casefold(), "")


def correct(stage_id: str, chooser=None) -> str:
    """A fala de acerto da etapa. Se não houver, uma neutra e digna."""
    texto = STAGE_CORRECT.get(str(stage_id or "").upper(), "")
    if texto:
        return texto
    return "Correto. Anotado."


def wrong(stage_id: str, chooser=None, exclude: str = "") -> str:
    """A fala de erro. Cada etapa tem as suas; o sorteio evita repetir."""
    chave = str(stage_id or "").upper()
    pool = WRONG_LINES.get(chave) or WRONG_GENERIC
    return _pick(pool, chooser, exclude)


def hint_intro(numero: int) -> str:
    if int(numero or 1) >= 2:
        return HINT_INTRO_SECOND
    return HINT_INTRO.format(numero=int(numero or 1))


def resume(stage_id: str, progresso: str = "") -> str:
    import provas_conteudo as conteudo
    return RESUME.format(
        etapa=conteudo.stage_title(stage_id) or stage_id,
        progresso=progresso or conteudo.progress_label(stage_id),
    )


def no_skip(stage_id: str) -> str:
    import provas_conteudo as conteudo
    return NO_SKIP.format(etapa=conteudo.stage_title(stage_id) or stage_id)


def trial_complete(trial: str) -> str:
    return TRIAL_COMPLETE.get(str(trial or "").casefold(), "")


def sequence_wrong(tentativa: int, chooser=None) -> str:
    """O erro da sequência. Menciona a tentativa: ela está contando."""
    opcoes = [
        texto.format(n=tentativa, proxima="a próxima")
        if "{n}" in texto else texto
        for texto in SEQUENCE_WRONG
    ]
    return _pick(opcoes, chooser)


def sequence_right() -> str:
    return SEQUENCE_RIGHT
