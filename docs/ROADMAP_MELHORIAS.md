# Roadmap de melhorias — Rem & Ram AI

Lista de melhorias por prioridade, com o que já existe e o que falta.
Base: estado do repositório após a v8 (commit `8062457`).

Cada item tem: **problema**, **o que fazer**, **onde** e **esforço** (P/M/G).

---

## Prioridade 1 — Fechar o que ficou pela metade na v8

### 1.1 Consequências duradouras automáticas — P

**Problema.** `lasting_consequences` é lida e entra no prompt, mas nada escreve nela. Só inserindo à mão no Supabase. A frase permanente ("parou de usar apelido com ele") nunca nasce sozinha.

**O que fazer.** Em `main.record_conversation_signals`, comparar a faixa do relacionamento antes e depois do evento. Quando piorar de faixa (friendly → strained, strained → hostile), gravar uma consequência curta derivada do evento.

**Onde.** `main.py` → `record_conversation_signals`; `conversation_context.py` → novo `consequence_from_event()`.

### 1.2 Encerrar assuntos em andamento — P

**Problema.** `open_threads` só cresce. Ninguém chama `touch_open_thread`, então o assunto fica `aberto` para sempre.

**O que fazer.** Três gatilhos de encerramento: (a) a pessoa diz que resolveu ("já resolvi", "deu certo", "não precisa mais"); (b) a personagem retomou e a pessoa respondeu sobre o assunto; (c) passou de 14 dias sem tocar.

**Onde.** `record_conversation_signals`, `memory_store.get_open_threads` (filtro de idade).

---

## Prioridade 2 — Memória e continuidade

### 2.1 Consolidar memória sem depender de contador — M

**Problema.** A memória de longo prazo só é atualizada a cada `MEMORY_UPDATE_INTERVAL` mensagens. Quem conversa pouco nunca tem a memória consolidada; quem conversa muito pode consolidar no meio de um assunto importante.

**O que fazer.** Consolidar também quando: a mensagem tiver marca emocional forte (intensidade ≥ 4), a sessão terminar (sem mensagem por 30 min), ou o assunto em andamento for encerrado.

**Onde.** `bot_rem.py`, `bot_ram.py`, `main.py`.

### 2.2 Decaimento de irritação por tempo — P

**Problema.** `irritation_score` só cai com pedido de desculpas. Uma briga de dois meses atrás pesa igual a uma de ontem.

**O que fazer.** Reduzir irritação proporcionalmente aos dias sem interação negativa, com piso. A confiança não decai — só a irritação, que é a mais volátil.

**Onde.** `relationship_engine.py`, junto do cálculo da faixa.

### 2.3 Memória emocional com alcance temporal — M

**Problema.** A memória emocional é uma lista recente (`limit=5`). Uma desculpa de seis meses atrás some quando entram cinco marcas novas.

**O que fazer.** Separar "recente" (últimos 30 dias, todas) de "marcante" (intensidade ≥ 4, sempre presente, no máximo 3).

**Onde.** `memory_store.get_emotional_memories`, `conversation_context.build_emotional_context`.

---

## Prioridade 3 — Convivência entre pessoas

### 3.1 Memória de grupo por canal — M

**Problema.** A personagem sabe quem está no canal agora, mas não sabe que aquelas pessoas formam um grupo recorrente ("a galera da madrugada"). Todo canal recomeça do zero.

**O que fazer.** Tabela `channel_members` com quem aparece em cada canal e com que frequência. Bloco no prompt: "neste canal costumam conversar X, Y e Z".

**Onde.** nova tabela, `conversation_context.build_presence_context`.

### 3.2 Relação entre membros — M

**Problema.** Existe `social_memory` (o que um membro diz de outro), mas não existe noção de "estes dois são amigos" ou "estes dois não se falam". A personagem não percebe a dinâmica do grupo.

**O que fazer.** Derivar laços a partir de menções mútuas e do tom das interações, sem IA. Bloco: "Pietro e Ana costumam conversar; evite tratar os dois como estranhos."

**Onde.** `social_memory.py`, nova função de análise.

### 3.3 Reconhecer quem voltou depois de sumir — P

**Problema.** A personagem trata igual quem fala todo dia e quem sumiu por um mês.

**O que fazer.** Comparar `last_interaction_at` com agora. Se > 7 dias, dar uma linha de contexto: "não falava com esta pessoa há 23 dias".

**Onde.** `conversation_context.py`, `memory_store.get_relationship`.

---

## Prioridade 4 — Qualidade das respostas

### 4.1 Memória de conversa por sessão — M

**Problema.** O contexto usa as últimas 6 mensagens do histórico. Se a conversa de hoje retoma algo de ontem, isso não aparece.

**O que fazer.** Buscar por relevância: pegar as mensagens antigas que compartilham termos com a mensagem atual (busca por palavra-chave no próprio Supabase, sem embedding).

**Onde.** `memory_store.get_history`, `main.generate_response`.

### 4.2 Evitar repetição de bordão — P

**Problema.** A Rem e a Ram têm bordões fortes. Em conversas longas começam a repetir a mesma estrutura de frase.

**O que fazer.** Detectar as últimas respostas da personagem e, se a estrutura repetir, instruir no prompt para variar. Sem bloquear a personalidade.

**Onde.** `character_voice.py`.

### 4.3 Ajuste de temperatura por contexto — P

**Problema.** `temperature=0.76` é fixa. Pergunta factual e conversa emocional usam o mesmo valor.

**O que fazer.** Mais baixa em pergunta direta/factual, mais alta em conversa afetiva e brincadeira.

**Onde.** `main.py`, `providers.py`.

---

## Prioridade 5 — Robustez e custo

### 5.1 Cache de contexto — M

**Problema.** Cada mensagem remonta o prompt inteiro: relacionamento, memórias, diário, promessas, contexto social, convivência. Muitas consultas ao Supabase por mensagem.

**O que fazer.** Cache em memória com TTL curto (60–90 s) por usuário/canal. Invalida quando algo é gravado para aquela pessoa.

**Onde.** novo `context_cache.py`, usado por `main.build_convivial_context`.

### 5.2 Orçamento de tokens no prompt — P

**Problema.** O prompt cresceu bastante na v8. Não há limite total: cada bloco tem o seu, mas a soma pode ficar grande.

**O que fazer.** Medir e cortar por prioridade quando passar de um teto (ex.: 12 mil caracteres). Blocos de menor prioridade saem primeiro.

**Onde.** `main.py`, função que monta o `system_prompt`.

### 5.3 Fila por canal, não por usuário — M

**Problema.** O lock é por usuário. Duas pessoas no mesmo canal podem gerar duas respostas simultâneas, e elas se atropelam.

**O que fazer.** Lock por canal, mantendo o por usuário como segundo nível.

**Onde.** `bot_rem.py`, `bot_ram.py`.

---

## Prioridade 6 — Manutenção do código

### 6.1 Quebrar o `main.py` — G

**Problema.** 1.962 linhas em um arquivo. Mistura roteamento, montagem de prompt, memória, comandos, agendadores e eventos do Discord.

**O que fazer.** Separar em: `context_builder.py` (montagem de prompt), `memory_signals.py` (sinais e consequências), `loops.py` (tarefas de fundo), `discord_events.py`.

**Onde.** `main.py`.

### 6.2 Testes de integração com Discord falso — M

**Problema.** Os 125 testes cobrem funções isoladas. O caminho real (`on_message` → `handle_rem_message` → resposta) não é testado.

**O que fazer.** Dublês de `message`/`channel` e um teste por fluxo: duas pessoas no canal, menção de terceiro, comando de admin, assunto em andamento.

**Onde.** `tests/`.

### 6.3 Painel de observabilidade — M

**Problema.** Diagnóstico é só `print` no log do FadeHost. Ver o que a personagem "lembra" de alguém exige abrir o Supabase.

**O que fazer.** Comando `!perfil @usuário` (admin) mostrando relacionamento, marcas emocionais, assuntos abertos e consequências em um embed.

**Onde.** `commands.py`, `admin_memory_panel.py`.

---

## Resumo por prioridade

| # | Item | Esforço |
|---|---|---|
| 1.1 | Consequências automáticas | P |
| 1.2 | Encerrar assuntos | P |
| 2.1 | Consolidar memória por evento | M |
| 2.2 | Decaimento de irritação | P |
| 2.3 | Memória emocional com alcance | M |
| 3.1 | Memória de grupo por canal | M |
| 3.2 | Relação entre membros | M |
| 3.3 | Reconhecer quem voltou | P |
| 4.1 | Memória por relevância | M |
| 4.2 | Evitar repetição de bordão | P |
| 4.3 | Temperatura por contexto | P |
| 5.1 | Cache de contexto | M |
| 5.2 | Orçamento de tokens | P |
| 5.3 | Fila por canal | M |
| 6.1 | Quebrar o main.py | G |
| 6.2 | Testes de integração | M |
| 6.3 | Painel `!perfil` | M |

**Sugestão de ordem:** 1.1 e 1.2 juntos (fecham a v8), depois 2.2 e 3.3 (baratos e com efeito perceptível), depois 5.1 e 5.2 (custo), depois 6.1 (dívida).
