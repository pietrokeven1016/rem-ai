# Proposta de mega atualização — v9

Análise do estado atual do bot, pesquisa do que faria mais diferença e plano
para o **último redeploy do dia** no FadeHost.

---

## 1. Onde o bot está hoje

| Área | Estado |
|---|---|
| Personagens | 2 (Rem e Ram), cada uma com conta Discord própria |
| Memória | 16 tabelas no Supabase; memória emocional, consequências, assuntos em aberto, grupo por canal |
| Voz | guia de voz por personagem, detecção de bordão repetido, temperatura por contexto |
| Contexto | cache de 75 s, teto de 14 mil caracteres, fila por usuário e por canal |
| Proatividade | conversa espontânea, ping entre irmãs, promessas, diário privado, presença/humor por horário |
| Interface | `!painel` (botões + modais), `!verificar_relato`, `!perfil`, slash command |
| Qualidade | 163 testes, `compileall` limpo |
| Tamanho | `main.py` com 2.230 linhas; ~7.000 linhas no total |

O que está **bom** e não deve ser mexido: a arquitetura de memória, o guia de
voz, o sistema de relacionamento, a fila por canal e o painel.

O que **dói** hoje:

1. **Tudo mora no `main.py`.** 2.230 linhas. Cada mudança arrisca o resto.
2. **Uma personagem por arquivo de bot.** `bot_rem.py` e `bot_ram.py` são
   quase idênticos; `memory.py` e `memory_ram.py` também. Isso já custou bugs
   (a Ram ficou sem uma melhoria que a Rem tinha, mais de uma vez).
3. **Canal fixo.** `CHANNEL_NAME` é uma variável de ambiente. Só funciona num
   canal, num servidor. O bot não pode ser convidado para outro servidor sem
   mudar o `.env`.
4. **A IA não enxerga imagem.** Se alguém manda uma foto no canal, a Rem
   responde como se não houvesse nada.
5. **Comandos de texto.** `!painel` é mais frágil que slash commands: some com
   a intenção de mensagem, colide com prefixos de outros bots.
6. **Sem página pública.** Não há como mostrar o que as duas já viveram sem
   abrir o Discord.

---

## 2. A pesquisa: o que bots desse tipo fazem em 2026

Levantei as práticas que aparecem repetidas nas fontes consultadas e que
fazem diferença de verdade — descartando o que é moda:

- **Memória seletiva vale mais que memória grande.** Vários relatos de quem
  construiu bots de memória longa batem na mesma tecla: o problema não é
  guardar, é **filtrar na entrada**. Guardar tudo degrada a resposta e vira
  vazamento. Fonte: *dev.to — "Giving a Discord bot long-term memory, and the
  two ways it went wrong"*.
- **Busca por palavra-chave perde paráfrase.** Quem pede "aquela vez que eu
  estava triste" não usa as mesmas palavras do dia. A solução documentada é
  guardar um vetor ao lado do fato e ranquear por similaridade.
  Fonte: *tech-insider.org — "AI Character Chat With Memory in 12 Steps"*.
- **Consentimento é requisito, não cortesia.** Quem não quer ser lembrado
  precisa poder sair, e a memória para essa pessoa precisa parar de fato.
  Fonte: *dev.to — "Teaching a Discord Bot to Remember People (Without Being
  Creepy)"*.
- **Contexto longo sem sumarização degrada.** Personagens mantêm folha de
  personagem, pontos de trama e dinâmica de relacionamento separados do
  histórico bruto. Fonte: *blushly.chat — "Best AI Apps With Long-Context
  Memory for 2026"*.
- **Interface do Discord:** botões, modais e menus de contexto exigem IDs
  rastreáveis e únicos; slash commands com autocomplete são o padrão de
  entrada hoje. Fonte: *discords.ai — "Advanced Bot Integration & Slash
  Commands (2026)"*.

### Limites dos planos gratuitos (conferidos agora)

| Serviço | Limite gratuito |
|---|---|
| Gemini API | Gemini 3.8 Flash ≈ **20 requisições/dia**; Flash-Lite ≈ **500/dia** (o bot já usa `gemini-3.1-flash-lite`) |
| Supabase | **500 MB** de banco, 1 GB de arquivos, 5 GB de saída/mês, pausa após 1 semana parado |
| FadeHost | plano de 256 MB, 3 redeploys/dia |

**Consequência prática:** o bot já usa o modelo de 500 req/dia, o que é o
certo. Mas qualquer coisa que multiplique chamadas de IA (ver imagem em toda
mensagem, por exemplo) precisa de freio, senão queima a cota do dia em uma
tarde de conversa.

---

## 3. Beatrice: a terceira personagem

Pesquisei a ficha dela na Re:Zero Wiki. Resumo do que a define:

- **Fala de si na terceira pessoa: "Betty".** Nunca "eu", quase nunca.
- **Termina frases com "I suppose" / "in fact".** Em português, o equivalente
  natural é "eu suponho" e "de fato" — com moderação, senão vira muleta.
- **Extremamente arrogante por fora, mole por dentro.** Chama os outros de
  incômodos, reclama de ser perturbada, e cuida mesmo assim.
- **Orgulho enorme da magia de trevas** e de ser filha da Echidna.
- **400+ anos, corpo de 11–12.** Fala como adulta antiga em corpo de criança.
- **Trancada na Biblioteca Proibida por séculos** esperando "Aquela Pessoa".
  Solidão é o núcleo dela, não um detalhe.
- **Contrato com o Subaru** depois do Arco 4. É o que a tira da biblioteca.

**Por que ela funciona bem como terceira personagem:** o contraste é o
produto. Rem é gentil e disponível; Ram é seca e leal; Beatrice é arrogante e
carente ao mesmo tempo. Três eixos diferentes, e a Beatrice ainda tem uma
relação pronta com as outras duas (a Ram a chama de criança, a Rem a trata com
respeito).

**O que isso custa:** uma terceira conta Discord com token próprio. Não é
opcional — cada personagem responde por uma conta diferente, senão as
respostas se atropelam.

---

## 4. O plano — 12 itens

Organizado por **impacto ÷ risco**. Tudo abaixo cabe em um redeploy, mas os
itens da coluna "risco" precisam ser feitos com cuidado.

### Grupo A — Fundação (fazer primeiro, o resto depende)

| # | Item | O que muda | Risco |
|---|---|---|---|
| 1 | **`main.py` quebrado em módulos** | `contexto.py`, `personagens.py`, `handlers.py`. `main.py` fica só como ponto de entrada (~200 linhas). | Médio — mexe em imports |
| 2 | **Personagens em dados, não em `if`** | Uma ficha por personagem (nome, personalidade, voz, ambiente, tabelas). `if key == "rem"` some. Adicionar personagem passa a ser um arquivo. | Médio |
| 3 | **Registro de bots** | Um laço só para as 3 contas, em vez de 3 blocos copiados. | Baixo |

### Grupo B — A Beatrice

| # | Item | O que muda | Risco |
|---|---|---|---|
| 4 | **Ficha completa da Beatrice** | Personalidade, voz ("Betty", "eu suponho", "de fato"), ambiente por horário, relação com Rem e Ram, gatilhos de solidão/orgulho. | Baixo |
| 5 | **Bot próprio** | `bot_beatrice.py` a partir do registro do item 3. Precisa de `BEATRICE_DISCORD_TOKEN`. | Baixo |
| 6 | **Memória compartilhada das três** | Hoje existe `sisters_shared_memory` (Rem↔Ram). Vira um grupo de três: a Beatrice sabe o que aconteceu com as duas e vice-versa. | Médio |

### Grupo C — Percepção

| # | Item | O que muda | Risco |
|---|---|---|---|
| 7 | **Ler imagens** | Quando alguém manda foto/print, a personagem comenta o que vê (Gemini já faz isso; é só passar o anexo). **Com freio:** no máximo 1 imagem por pessoa a cada 10 min, e só quando a mensagem acompanha a imagem ou a menciona. | Médio — consome cota |
| 8 | **Slash commands de verdade** | `/painel`, `/perfil`, `/verificar_relato`, `/memoria` com autocomplete de membro. Os comandos de texto continuam funcionando como atalho. | Baixo |

### Grupo D — Alcance

| # | Item | O que muda | Risco |
|---|---|---|---|
| 9 | **Multi-servidor** | `CHANNEL_NAME` deixa de ser a única porta. Cada servidor registra em qual canal ela fala (`/canal` para configurar). Sem isso, o bot é de um servidor só. | **Alto** — mexe no roteamento inteiro |
| 10 | **Consentimento de memória** | `/esquecer` — a pessoa pede para não ser lembrada; a memória dela para. Exigido pelas práticas de 2026. | Baixo |
| 11 | **Página pública de memórias** | Um `index.html` com a linha do tempo das três, gerado a partir do banco. Serve de vitrine. | Baixo |

### Grupo E — Polimento

| # | Item | O que muda | Risco |
|---|---|---|---|
| 12 | **Busca semântica de memória** | Hoje a recuperação de trechos antigos é por palavra-chave. Com embeddings (Gemini tem de graça), "aquela vez que eu estava triste" acha o que palavra-chave não acha. | Médio |

---

## 5. Minha recomendação

**Fazer os grupos A, B, C e o item 10 — deixar o 9 e o 12 para depois.**

Motivo: o item 9 (multi-servidor) é o único que pode derrubar tudo. Ele muda
o roteamento de mensagem, que é o coração do bot. Se der errado, as três
personagens param de responder — e você tem **um** redeploy. O item 12
(embeddings) é ótimo, mas a busca por palavra-chave já funciona e o ganho é
incremental.

O que eu faria neste redeploy:

- `main.py` decomposto (1)
- personagens como dados (2) — é o que permite a Beatrice existir sem copiar
  código
- Beatrice completa: ficha, bot e memória compartilhada (4, 5, 6)
- leitura de imagem com freio (7)
- slash commands (8)
- `/esquecer` (10)

Isso é uma atualização grande de verdade, e o bot sai com **três personagens**
em vez de duas.

---

## 6. O que preciso de você

| Item | O que preciso |
|---|---|
| Beatrice | **Token do bot** (criar em discord.com/developers, como fez com a Rem e a Ram). Sem ele, faço tudo menos a conta. |
| Beatrice | Confirmar se ela fala **português** como as irmãs, ou se mantém o "I suppose" em inglês |
| Imagem (7) | Confirmar se pode gastar cota do Gemini à toa — o freio existe, mas não é de graça |
| Multi-servidor (9) | Se quiser no futuro: quantos servidores, e se cada um pode ter canal próprio |

Se aprovar, eu faço os grupos A, B, C e o item 10, entrego **um único SQL**
(não deve precisar de nenhum, mas confiro) e você faz **um redeploy**.
