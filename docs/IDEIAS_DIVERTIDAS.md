# Ideias divertidas para os bots — Rem & Ram

Depois de 19 comandos de consulta, o que falta não é mais "ver dados": é dar
**motivo para voltar**. As ideias abaixo estão ordenadas por diversão por
esforço. Cada uma diz o que gasta (IA ou não), porque isso decide o freio.

---

## Grupo 1 — O que dá vontade de voltar todo dia

### 1. Presente que ela realmente usa ⭐ (sem IA)

Hoje o `/presente` grava o item numa tabela e devolve uma frase fixa. Ninguém
nunca mais menciona o presente. A ideia: o presente **aparece depois**.

- `gift_reaction` já existe; falta o item voltar na conversa.
- Ao montar o contexto, buscar os 3 últimos presentes e injetar:
  "Pietro te deu um lenço bordado há 4 dias."
- A personagem pode citar sozinha: *"Ainda estou com o lenço que você me deu."*
- Aniversário dela (2/2 para Ram, 4/4 para Rem no cânone) → ela **espera** um
  presente naquele dia e comenta se não veio.

**Esforço:** baixo (2 métodos + 1 linha no contexto). **Diversão:** alta, porque
cria a sensação de que o presente importou.

### 2. Pergunta do dia (1 IA/dia, para o servidor todo)

Uma pergunta por dia, no canal, que a personagem faz a todos:
*"O que vocês comeram hoje que valeu a pena?"*

- Respostas viram memória social das duas.
- Ela comenta as respostas ao longo do dia.
- Custa **1 chamada de IA por dia**, não por pessoa.

**Esforço:** baixo-médio. **Diversão:** alta — dá assunto no canal vazio.

### 3. "Ela lembrou de você" (sem IA)

Se alguém some por 7+ dias, na volta a personagem demonstra que **notou**:
*"Faz uma semana que você não aparecia. Achei que tinha cansado de mim."*

Já existe `build_return_context`; falta o tom de **cobrança carinhosa** (Rem) e
**sarcasmo** (Ram). E o inverso: se alguém está todo dia, ela comenta.

**Esforço:** baixo. **Diversão:** alta — é o que mais surpreende.

---

## Grupo 2 — Jogos (o que realmente diverte)

### 4. Quiz de Re:Zero (sem IA)

A personagem pergunta algo do cânone e espera a resposta no chat.

- `/quiz` → ela manda uma pergunta, quem acertar primeiro ganha ponto.
- Banco de ~60 perguntas em arquivo, sem custo de IA.
- Placar persistente, `/quiz_placar`.
- Nível difícil: perguntas sobre **a própria relação** com a pessoa
  ("quantas vezes você me deu presente?").

**Esforço:** médio. **Diversão:** altíssima — é o que faz o pessoal voltar.

### 5. Vinte perguntas com a personagem (sem IA na lógica)

Você faz perguntas de sim/não e tenta adivinhar o que ela escolheu.

- Ela sorteia um item de uma lista temática (comida, lugar, memória).
- Você pergunta, ela responde "sim/não/talvez" com a personalidade dela.
- O pulo do gato: ela **mente às vezes** (Ram mais que Rem) e o jogador
  precisa perceber pelo tom.

**Esforço:** médio. **Diversão:** alta, e roda sem gastar nada.

### 6. Aposta de verdade com pontos (1 IA por rodada)

`/aposta` hoje é só opinião. Transformar em jogo:

- Alguém propõe uma aposta, ela diz "aceito" ou "nem pensar".
- Resultado é resolvido por quem propôs.
- Placar de quem ganhou mais apostas dela.

**Esforço:** médio. **Diversão:** alta. Cuidado: precisa de freio, senão vira
fonte de briga.

---

## Grupo 3 — O que faz ela parecer viva

### 7. Reação a apelido (sem IA)

O membro muda o apelido no servidor → a personagem comenta na próxima mensagem:
*"Alexandre? Achei que você era o Pietro."*

**Esforço:** baixo. **Diversão:** média-alta. Barato e surpreendente.

### 8. Memória de foto de perfil (sem IA)

Troca de avatar → *"Você mudou a foto. Gostei mais da anterior."*
(Ram: *"Finalmente algo melhor."*)

**Esforço:** baixo. **Diversão:** média.

### 9. O que ela acha de cada membro, em uma linha (sem IA)

`/fofoca` → a personagem comenta **outro membro** do servidor, na frente de
todos, usando o que ela sabe (faixa de relação, marcas, assuntos).

*"Alexandre? Fala demais sobre trabalho, mas apareceu quando precisei."*

**Esforço:** baixo (dados já existem). **Diversão:** altíssima — é fofoca, e
fofoca é o que faz servidor ficar vivo.

⚠️ **Cuidado real:** isso pode magoar. Precisa de regra fixa: só elogio ou
provocação leve, nunca expor consequência ruim ou irritação alta.

### 10. "Hoje ela não está a fim de conversar" (sem IA)

Se a irritação estiver alta, ela **recusa** conversa de forma explícita:
*"Não estou com paciência agora. Volta depois."* E o `/humor` avisa.

**Esforço:** baixo. **Diversão:** média. Já existe `irritation_score` e
`relationship_band` — só falta usar.

---

## Grupo 4 — Entre as duas

### 11. Elas discutem sobre um membro (1 IA)

Alguém conversa com a Rem. Depois a Ram comenta com a Rem o que achou
*daquela pessoa*, e as duas discordam. Já existe `maybe_sister_interjection`;
falta a versão "opinião sobre o membro".

**Esforço:** médio. **Diversão:** alta — é o que mais parece personagem viva.

### 12. Elas competem por atenção (sem IA na decisão)

Se você fala com as duas no mesmo dia, uma comenta:
*"Você falou com a Nee-sama antes de mim."*

**Esforço:** baixo. **Diversão:** alta.

---

## Minha recomendação

Se for fazer **só três**, nesta ordem:

1. **Presente que ela usa** (#1) — barato, e conserta um comando que hoje é decorativo.
2. **Quiz de Re:Zero** (#4) — o que mais gera gente voltando ao servidor.
3. **Fofoca** (#9) — barato, e dá assunto entre os membros.

O quiz é o único com esforço médio de verdade. Os outros dois saem em uma
tarde e mudam bastante a sensação de "bot de consulta" para "personagem".

---

## O que evitar

- **Economia de moedas / pontos de loja.** Vira grind e ninguém cuida.
- **Ranking competitivo agressivo.** Já existe `/ranking`; transformar em
  competição séria gera briga em servidor pequeno.
- **Qualquer coisa que exponha números de relação publicamente.** Foi decisão
  anterior manter isso no admin, e continua certa.
- **Mais comandos de "ver meus dados".** Já são 19. O gargalo não é consulta,
  é motivo para conversar.
