"""O /questionar: perguntas de Re:Zero até o arco 6, por dificuldade.

Três níveis, e ela sobe sozinha conforme a pessoa acerta:

    facil    -> 2 acertos seguidos
    media    -> 3 acertos seguidos
    dificil  -> fica (é o topo; acertar lá só aumenta a sequência)

Errar não derruba de nível na hora: tira um acerto da sequência. Derrubar
alguém por um erro faz o quiz parecer punição, e a Echidna não pune — ela mede.

Tudo até o arco 6. Nada de arco 7 em diante, em nenhuma pergunta, nem nas
alternativas erradas.
"""
from __future__ import annotations

import random

DIFFICULTIES = ("facil", "media", "dificil")

DIFFICULTY_LABELS = {
    "facil": "Fácil",
    "media": "Média",
    "dificil": "Difícil",
}

# Quantos acertos seguidos para subir de nível.
PROMOTE_AFTER = {
    "facil": 2,
    "media": 3,
    "dificil": None,  # topo
}

# Cada pergunta: (id, enunciado, [alternativas], índice da correta)
#
# ATENÇÃO: a posição da correta VAREIA de propósito. Quando todas eram índice
# 0, acertar "1" sempre funcionava e o quiz não media nada. O teste
# test_the_right_answer_is_not_always_first tranca isso.
QUESTIONS = {
    "facil": [
        ("f1", "Qual é o nome da irmã gêmea da Rem?", ["Emilia", "Ram", "Beatrice"], 1),
        ("f2", "Quem é a protagonista elfa de cabelo prateado?", ["Felt", "Priscilla", "Emilia"], 2),
        ("f3", "Como Subaru chama a Rem quando quer provocá-la?", ["Rem-rin", "Remmy", "Rerin"], 0),
        ("f4", "Qual é o nome da mansão onde Subaru passa a viver?", ["Mansão Mathers", "Mansão Karsten", "Mansão Roswaal"], 2),
        ("f5", "Quem é o mordomo da mansão Roswaal?", ["Otto", "Wilhelm", "Julius"], 1),
        ("f6", "Qual arma a Rem usa para lutar?", ["Espada longa", "Maça (morningstar)", "Arco"], 1),
        ("f7", "Qual é o nome do espírito que acompanha Emilia?", ["Puck", "Beatrice", "Echidna"], 0),
        ("f8", "Qual candidata real comprou Subaru como servo?", ["Anastasia", "Crusch", "Priscilla"], 2),
        ("f9", "Qual é a cor do cabelo da Ram?", ["Azul", "Rosa", "Preto"], 1),
        ("f10", "Como se chama a biblioteca guardada por Beatrice?", ["Biblioteca do Castelo", "Biblioteca Proibida", "Sala dos Livros"], 1),
        ("f11", "Quem é o dono da mansão onde Subaru vive no começo?", ["Otto Suwen", "Reinhard van Astrea", "Roswaal L. Mathers"], 2),
        ("f12", "Qual é a profissão de Otto?", ["Comerciante", "Cavaleiro", "Mordomo"], 0),
        ("f13", "Qual é a cor do cabelo da Rem?", ["Rosa", "Azul", "Loiro"], 1),
        ("f14", "Quem é a garota que Subaru encontra primeiro na capital?", ["Felt", "Emilia", "Anastasia"], 1),
    ],
    "media": [
        ("m1", "Qual é a Autoridade de Subaru?", ["Autoridade da Ganância", "Retorno pela Morte", "Leitura de Mentes"], 1),
        ("m2", "Quem matou a Rem no primeiro ciclo da mansão?", ["Elsa", "Puck", "Rem mesma, em desespero"], 2),
        ("m3", "Qual é o nome do culto que persegue Emilia?", ["Ordem da Espada", "Culto da Bruxa", "Irmandade de Satella"], 1),
        ("m4", "Quem é o cavaleiro que se torna amigo e rival de Subaru?", ["Julius Juukulius", "Reinhard van Astrea", "Felix"], 0),
        ("m5", "Qual é o apelido carinhoso que Subaru dá a Beatrice?", ["Beako", "Betty", "Bea-tan"], 1),
        ("m6", "Quem é a assassina conhecida como 'Barriga de Lobo'?", ["Meili Portroute", "Shaula", "Elsa Granhiert"], 2),
        ("m7", "Qual bruxa é conhecida como a Bruxa da Ganância?", ["Satella", "Sekhmet", "Echidna"], 2),
        ("m8", "Qual é a maldição que atinge Subaru na floresta com Emilia?", ["Maldição do gelo", "Maldição do cachorro (mabeast)", "Maldição do sono"], 1),
        ("m9", "Quem é o pai adotivo de Felt?", ["Rom", "Wilhelm", "Kadomon"], 0),
        ("m10", "Qual é a relação de Ram com Roswaal?", ["Irmã", "Rival", "Serva devotada e apaixonada"], 2),
        ("m11", "O que acontece com quem Subaru conta sobre o Retorno pela Morte?", ["Sente uma dor que impede de falar", "Esquece na hora", "Morre"], 0),
        ("m12", "Quem é o mestre da mansão que sempre usa maquiagem de palhaço?", ["Puck", "Roswaal", "Otto"], 1),
        ("m13", "Qual é o nome do dragão que Subaru usa para fugir?", ["Ryu", "Patrasche", "Dragon"], 1),
        ("m14", "Qual candidata real tem um exército de mercenários?", ["Crusch", "Felt", "Anastasia"], 2),
        ("m15", "Quem é o cavaleiro conhecido como 'Espadachim Celestial'?", ["Julius", "Reinhard van Astrea", "Wilhelm"], 1),
        ("m16", "O que Subaru faz no primeiro dia na mansão para se aproximar da Rem?", ["Trabalha ao lado dela", "Presenteia com flores", "Pede desculpa"], 0),
    ],
    "dificil": [
        ("d1", "Qual é o nome da bruxa que criou Beatrice?", ["Satella", "Carmilla", "Echidna"], 2),
        ("d2", "Quantas bruxas existem no total, segundo o lore até o arco 6?", ["Seis", "Sete", "Cinco"], 1),
        ("d3", "Qual bruxa é a Bruxa da Preguiça?", ["Daphne", "Sekhmet", "Typhon"], 1),
        ("d4", "Qual é a Autoridade de Roswaal?", ["Autoridade da Ganância", "Nenhuma — ele usa magia, não Autoridade", "Autoridade da Gula"], 1),
        ("d5", "Quem é o responsável pelo ataque de mabeasts na floresta?", ["Elsa", "Otto", "Meili Portroute"], 2),
        ("d6", "O que Beatrice guarda há séculos, esperando alguém?", ["Livro da Sabedoria", "O livro que ela espera", "Grimório de Echidna"], 1),
        ("d7", "O que a Echidna quer de Subaru, segundo o contrato dela?", ["Roubar a Autoridade dele", "Ver o que ele fará com o Retorno pela Morte", "Voltar à vida"], 1),
        ("d8", "Qual bruxa aparece como a 'Bruxa da Inveja'?", ["Echidna", "Minerva", "Satella"], 2),
        ("d9", "Qual é a condição para Subaru entrar no Castelo dos Sonhos?", ["Morrer", "Dormir", "Beber o chá"], 1),
        ("d10", "Quem matou o pai de Emilia?", ["Roswaal", "Pandora, a Bruxa da Vaidade", "Satella"], 1),
        ("d11", "Qual é a relação entre Puck e Emilia?", ["Irmãos", "Rival", "Espírito contratado e protetor"], 2),
        ("d12", "Qual é o nome da vila que Subaru e Emilia visitam no começo?", ["Vila de Irlam", "Vila de Elior", "Vila de Roswaal"], 0),
        ("d13", "Qual bruxa é a Bruxa da Gula?", ["Daphne", "Typhon", "Carmilla"], 0),
        ("d14", "Qual bruxa é a Bruxa da Luxúria?", ["Carmilla", "Minerva", "Satella"], 0),
        ("d15", "O que Subaru descobre sobre o cheiro do qual o culto fala?", ["É o cheiro da bruxa", "É o cheiro do medo", "É o cheiro da magia"], 0),
        ("d16", "Qual é o nome do pai de Emilia, morto antes da história?", ["Nenhum nome é dado até o arco 6", "Roswaal", "Fortna"], 0),
    ],
}


def questions_for(difficulty: str) -> list[tuple]:
    return QUESTIONS.get(str(difficulty or "").casefold(), QUESTIONS["facil"])


def pick_question(difficulty: str, seen=None, rng=None) -> tuple | None:
    """Sorteia uma pergunta ainda não feita. None quando esgotou o nível."""
    vistas = set(seen or ())
    disponiveis = [q for q in questions_for(difficulty) if q[0] not in vistas]
    if not disponiveis:
        return None
    rng = rng or random
    return disponiveis[rng.randrange(len(disponiveis))]


def question_text(question: tuple) -> str:
    return question[1]


def question_options(question: tuple) -> list[str]:
    return list(question[2])


def correct_index(question: tuple) -> int:
    return int(question[3])


def format_question(difficulty: str, question: tuple, number: int = 1) -> str:
    """O enunciado com as alternativas numeradas."""
    rotulo = DIFFICULTY_LABELS.get(difficulty, difficulty)
    linhas = [f"**{rotulo}** — pergunta {number}", "", question_text(question), ""]
    for i, opcao in enumerate(question_options(question), 1):
        linhas.append(f"`{i}` {opcao}")
    return "\n".join(linhas)


def is_stop_word(message: str) -> bool:
    """A pessoa quer parar? Só conta em mensagem curta — senão uma frase
    normal com 'para' dentro encerraria a sessão sem querer."""
    texto = str(message or "").strip().casefold()
    return texto in ("parar", "paro", "pare", "sair", "chega", "desisto", "stop")


def parse_answer(answer: str, question: tuple) -> int | None:
    """Aceita '1', '2', 'a'... e devolve o índice 0-based. None se não deu."""
    texto = str(answer or "").strip().casefold()
    if not texto:
        return None
    opcoes = question_options(question)
    if texto.isdigit():
        numero = int(texto)
        if 1 <= numero <= len(opcoes):
            return numero - 1
        return None
    letras = "abc"
    if texto in letras[:len(opcoes)]:
        return letras.index(texto)
    # Resposta escrita por extenso.
    for i, opcao in enumerate(opcoes):
        if texto == opcao.casefold().strip():
            return i
    return None


def evaluate(question: tuple, answer: str) -> bool:
    escolha = parse_answer(answer, question)
    return escolha is not None and escolha == correct_index(question)


def next_difficulty(difficulty: str, streak: int) -> str:
    """Sobe de nível quando a sequência de acertos chega no limite."""
    atual = str(difficulty or "facil").casefold()
    limite = PROMOTE_AFTER.get(atual)
    if limite is not None and streak >= limite:
        indice = DIFFICULTIES.index(atual)
        return DIFFICULTIES[min(indice + 1, len(DIFFICULTIES) - 1)]
    return atual


def apply_result(difficulty: str, streak: int, best_streak: int,
                 correct: bool) -> dict:
    """Atualiza o estado depois de uma resposta."""
    if correct:
        novo_streak = streak + 1
        nova_dificuldade = next_difficulty(difficulty, novo_streak)
        # Ao subir de nível a sequência zera: a exigência mudou.
        if nova_dificuldade != difficulty:
            novo_streak = 0
        return {
            "difficulty": nova_dificuldade,
            "streak": novo_streak,
            "best_streak": max(best_streak, streak + 1),
            "correct": True,
        }
    return {
        "difficulty": str(difficulty or "facil"),
        "streak": max(0, streak - 1),
        "best_streak": best_streak,
        "correct": False,
    }


REACTIONS_RIGHT = (
    "Certo. Não é difícil quando se prestou atenção.",
    "Correto. Você estava ouvindo — isso já é raro.",
    "Sim. Anotado: você sabe mais do que aparenta.",
)

REACTIONS_WRONG = (
    "Não. A resposta certa é: {correta}.",
    "Errado. Era {correta}. Guarde isso.",
    "Não é isso. {correta}. Foi por pouco, ou foi desatenção?",
)


def reaction(correct: bool, question: tuple, chooser=None) -> str:
    chooser = chooser or random.choice
    if correct:
        return chooser(list(REACTIONS_RIGHT))
    certa = question_options(question)[correct_index(question)]
    return chooser(list(REACTIONS_WRONG)).format(correta=certa)


def score_line(difficulty: str, correct: int, wrong: int, streak: int) -> str:
    rotulo = DIFFICULTY_LABELS.get(difficulty, difficulty)
    total = correct + wrong
    if not total:
        return f"**{rotulo}** · nenhuma pergunta respondida ainda"
    return (
        f"**{rotulo}** · {correct}/{total} acertos · "
        f"sequência atual {streak}"
    )


def is_done(difficulty: str, seen) -> bool:
    """Esgotou as perguntas daquele nível?"""
    return pick_question(difficulty, seen) is None
