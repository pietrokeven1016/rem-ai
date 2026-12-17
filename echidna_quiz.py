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
QUESTIONS = {
    "facil": [
        ("f1", "Qual é o nome da irmã gêmea da Rem?", ["Ram", "Emilia", "Beatrice"], 0),
        ("f2", "Quem é a protagonista elfa de cabelo prateado?", ["Emilia", "Felt", "Priscilla"], 0),
        ("f3", "Como Subaru chama a Rem quando quer provocá-la?", ["Rem-rin", "Remmy", "Rerin"], 0),
        ("f4", "Qual é o nome da mansão onde Subaru passa a viver?", ["Mansão Roswaal", "Mansão Mathers", "Mansão Karsten"], 0),
        ("f5", "Quem é o mordomo da mansão Roswaal?", ["Wilhelm", "Otto", "Julius"], 0),
        ("f6", "Qual arma a Rem usa para lutar?", ["Maça (morningstar)", "Espada longa", "Arco"], 0),
        ("f7", "Qual é o nome do espírito que acompanha Emilia?", ["Puck", "Beatrice", "Echidna"], 0),
        ("f8", "Quem é a candidata real que comprou Subaru como servo?", ["Priscilla", "Anastasia", "Crusch"], 0),
        ("f9", "Qual é a cor do cabelo da Ram?", ["Rosa", "Azul", "Preto"], 0),
        ("f10", "Como se chama a biblioteca guardada por Beatrice?", ["Biblioteca Proibida", "Biblioteca do Castelo", "Sala dos Livros"], 0),
        ("f11", "Quem é o dono da mansão onde Subaru vive no começo?", ["Roswaal L. Mathers", "Otto Suwen", "Reinhard"], 0),
        ("f12", "Qual é a profissão de Otto?", ["Comerciante", "Cavaleiro", "Mordomo"], 0),
    ],
    "media": [
        ("m1", "Qual é a Autoridade de Subaru?", ["Retorno pela Morte", "Autoridade da Ganância", "Leitura de Mentes"], 0),
        ("m2", "Quem matou a Rem no primeiro ciclo da mansão?", ["Rem mesma, em desespero", "Elsa", "Puck"], 0),
        ("m3", "Qual é o nome do culto que persegue Emilia?", ["Culto da Bruxa", "Ordem da Espada", "Irmandade de Satella"], 0),
        ("m4", "Quem é o cavaleiro que se torna amigo e rival de Subaru?", ["Julius Juukulius", "Reinhard van Astrea", "Felix"], 0),
        ("m5", "Qual é o nome verdadeiro de Beatrice, segundo o contrato?", ["Beatrice", "Beako", "Betty"], 0),
        ("m6", "Quem é a assassina conhecida como 'Barriga de Lobo'?", ["Elsa Granhiert", "Meili Portroute", "Shaula"], 0),
        ("m7", "Qual bruxa é conhecida como a Bruxa da Ganância?", ["Echidna", "Satella", "Sekhmet"], 0),
        ("m8", "Qual é a maldição que atinge Subaru na floresta com Emilia?", ["Maldição do cachorro (mabeast)", "Maldição do gelo", "Maldição do sono"], 0),
        ("m9", "Quem é o pai adotivo de Felt?", ["Rom", "Wilhelm", "Kadomon"], 0),
        ("m10", "Qual é a relação de Ram com Roswaal?", ["Serva devotada e apaixonada", "Irmã", "Rival"], 0),
        ("m11", "O que acontece com quem Subaru conta sobre o Retorno pela Morte?", ["Sente uma dor que impede de falar", "Esquece na hora", "Morre"], 0),
        ("m12", "Quem é o mestre da mansão que sempre usa maquiagem de palhaço?", ["Roswaal", "Puck", "Otto"], 0),
        ("m13", "Qual é o nome do dragão que Subaru usa para fugir?", ["Patrasche", "Ryu", "Dragon"], 0),
        ("m14", "Quem é a candidata real que tem um exército de mercenários?", ["Anastasia", "Crusch", "Felt"], 0),
    ],
    "dificil": [
        ("d1", "Qual é o nome completo da bruxa que criou Beatrice?", ["Echidna", "Satella", "Carmilla"], 0),
        ("d2", "Quantas bruxas existem no total, segundo o lore até o arco 6?", ["Sete", "Seis", "Cinco"], 0),
        ("d3", "Qual bruxa é a Bruxa da Preguiça?", ["Sekhmet", "Daphne", "Typhon"], 0),
        ("d4", "Qual é a Autoridade de Roswaal?", ["Nenhuma — ele usa magia, não Autoridade", "Autoridade da Ganância", "Autoridade da Gula"], 0),
        ("d5", "Quem é o responsável pelo ataque de mabeasts na floresta?", ["Meili Portroute", "Elsa", "Otto"], 0),
        ("d6", "Qual é o nome do livro que Beatrice guarda há séculos?", ["O livro que ela espera", "Livro da Sabedoria", "Grimório de Echidna"], 0),
        ("d7", "O que a Echidna quer de Subaru, segundo o próprio contrato dela?", ["Ver o que ele fará com o Retorno pela Morte", "Roubar a Autoridade dele", "Voltar à vida"], 0),
        ("d8", "Quem é a bruxa que aparece como a 'Bruxa da Inveja'?", ["Satella", "Echidna", "Minerva"], 0),
        ("d9", "Qual é a condição para Subaru entrar no Castelo dos Sonhos?", ["Dormir", "Morrer", "Beber o chá"], 0),
        ("d10", "Quem matou o pai de Emilia?", ["Pandora, a Bruxa da Vaidade", "Roswaal", "Satella"], 0),
        ("d11", "Qual é a relação entre Puck e Emilia?", ["Espírito contratado e protetor", "Irmãos", "Rival"], 0),
        ("d12", "Qual é o nome da vila que Subaru e Emilia visitam no começo?", ["Vila de Irlam", "Vila de Elior", "Vila de Roswaal"], 0),
        ("d13", "Quem é o portador da Autoridade da Ganância depois da Echidna?", ["Subaru, por contrato", "Roswaal", "Otto"], 0),
        ("d14", "Qual é o nome do tribunal que julga Emilia no começo?", ["Conselho dos Sábios", "Tribunal Real", "Corte de Lugunica"], 0),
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
