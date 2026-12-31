# Rem & Ram AI — v7

Projeto de fã com duas contas independentes de Discord (Rem e Ram), executadas no mesmo processo Python. A v7 acrescenta humor/status por horário, memória social atribuída, acompanhamento de promessas, diários privados por personagem e recados bidirecionais.

## Arquivos principais

- `main.py` — composição e inicialização dos bots.
- `bot_rem.py` / `bot_ram.py` / `bot_echidna.py` — handlers separados por conta.
- `providers.py` — Gemini, Groq, Cloudflare, OpenRouter e NVIDIA NIM com fallback.
- `memory.py` / `memory_ram.py` / `memory_echidna.py` — fachadas das memórias individuais.
- `memory_store.py` — implementação comum parametrizada.
- `character_voice.py` — identidade e personalidade.
- `relationship_engine.py` — classificação local de relacionamentos.
- `social_memory.py` — relatos sociais atribuídos.
- `promises.py` — promessas e follow-ups.
- `diary.py` — diários privados.
- `presence_mood.py` — humor e status por horário, sem chamada extra de IA.
- `stickers.py` — envio nativo de stickers e cooldowns independentes.
- `spontaneous.py` — conversas, pings e follow-ups agendados.
- `commands.py` / `admin_memory_panel.py` — comandos administrativos e painel interativo de memórias.
- `echidna_lore.py` — as outras bruxas, a atmosfera do Castelo, o chá, as cartas e as omissões da Echidna (texto pronto, sem IA).
- `lore_search.py` — busca na wiki de Re:Zero, filtrada pelo arco 6.
- `echidna_quiz.py` — o banco de perguntas do `/questionar`, em três dificuldades.
- `routing.py` — roteamento de chamadas à Ram e à Echidna.
- `tests/` — suíte de testes automatizados (`pytest` e `unittest`).
- `supabase/` — esquema e migrações do banco, versionados.

## Variáveis obrigatórias

- `DISCORD_TOKEN`
- `RAM_DISCORD_TOKEN`
- `SUPABASE_URL`
- `SUPABASE_SECRET_KEY`
- Pelo menos um provedor: `GEMINI_API_KEY`, `GROQ_API_KEY`, `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`, ou `OPENROUTER_API_KEY` ou `NVIDIA_API_KEY`.

## Variáveis opcionais

- `CHANNEL_NAME` — padrão `sala-da-rem`.
- `ECHIDNA_CHANNEL_NAME` — canal exclusivo da Echidna, padrão `castelo-dos-sonhos`.
- `ECHIDNA_DISCORD_TOKEN` — token da Echidna. **Opcional**: sem ele a Echidna
  não sobe e Rem e Ram seguem normalmente.
- `TIMEZONE` — padrão `America/Sao_Paulo`.
- `DIARY_HOUR` — padrão `23` (hora local para gerar diário).
- `ADMIN_USER_IDS` — IDs Discord com acesso aos comandos administrativos, separados por vírgula. Se vazio, vale o proprietário padrão do código.
- `GEMINI_MODEL` — padrão `gemini-3.1-flash-lite`.
- `GROQ_MODEL` — padrão `openai/gpt-oss-20b`.
- `CLOUDFLARE_MODEL` — padrão `@cf/meta/llama-3.1-8b-instruct-fast`.
- `OPENROUTER_MODEL` — padrão `openrouter/free`.
- `NVIDIA_MODEL` — padrão `nvidia/nemotron-3-nano-30b-a3b`.
- `NVIDIA_MODEL` — padrão `nvidia/nemotron-3-nano-30b-a3b`.

Nunca coloque valores secretos no GitHub.

## Supabase — obrigatório antes do deploy

O esquema agora está versionado na pasta `supabase/`:

| Arquivo | Quando usar |
|---|---|
| `supabase/schema.sql` | Projeto novo, do zero: cria as 12 tabelas, a view, os triggers e a segurança. |
| `supabase/migracao_v21_observacao_passiva.sql` | Memória passiva: registra respostas/menções públicas entre membros sem a Rem responder; tabela nova, sem apagar memórias antigas. |
| `supabase/migracao_v7.sql` | Projeto já existente: aditivo, cria promessas e diários, garante colunas e restrições 0–100. Não apaga nada. |
| `supabase/seguranca_opcional.sql` | Opcional, para bancos antigos: revoga `anon`/`authenticated` de tudo. |

Execute o arquivo indicado no **SQL Editor** do Supabase. Todos são idempotentes. Detalhes em `supabase/README.md`.

## Modelos e fallback

Ordem padrão: Gemini → Groq → Cloudflare Workers AI → OpenRouter → NVIDIA NIM; pode ser ajustada por `AI_ORDER_SIMPLE`, `AI_ORDER_NORMAL` e `AI_ORDER_COMPLEX`. Não há limite diário interno de chamadas: o bot não bloqueia conversas por um contador próprio. Os provedores ainda podem impor cotas gratuitas, rate limits, limites de crédito e períodos de espera. Cooldowns locais: 15 min para rate limit/quota; 60 min para falha de autenticação; 3 min para outras falhas. Cooldowns reiniciam quando o processo é reiniciado.

## Recursos principais

- Memória e histórico separados por personagem.
- Relacionamentos individuais por usuário.
- Memória social com origem e status não verificado.
- Promessas com lembrete e resolução por assunto.
- Diário privado diário por personagem.
- Humor por horário e status dinâmico.
- Figurinhas nativas, cooldown de 3 minutos por personagem.
- Menções espontâneas, conversas entre as irmãs e intervenções ocasionais.
- Recados Rem → Ram e Ram → Rem.
- Comandos administrativos restritos a `ADMIN_USER_IDS` (veja a seção de comandos).

## Comandos

### Comandos de barra (slash)

Todos os comandos usam `/`. Os comandos de personagem aparecem na conta de cada
personagem: `/perfil` no bot da Rem responde como a Rem; no bot da Ram, como a
Ram; no bot da Echidna, como a Echidna. Os comandos administrativos gerais ficam
na conta da Rem e só funcionam para os IDs de `ADMIN_USER_IDS`. O painel
`/admin_relacionamento` existe em cada bot e consulta somente o vínculo daquela personagem.

**Qualquer pessoa do servidor:**

| Comando | O que faz |
|---|---|
| `/resetar_conversa` | Apaga o histórico recente, mantendo memórias permanentes e a relação |
| `/limpar_memoria` | Inicia a limpeza de tudo o que a personagem sabe sobre você |
| `/confirmar_limpeza` | Confirma a limpeza (vale 2 minutos) |
| `/cancelar_limpeza` | Cancela uma limpeza aguardando confirmação |
| `/sem_mencoes` | A personagem para de marcar você para puxar conversa |
| `/aceitar_mencoes` | A personagem volta a poder marcar você |
| `/minhas_promessas` | Mostra as promessas que ela acompanha para você |
| `/perfil [membro]` | Mostra o que ela lembra de um membro (relação, marcas, assuntos) |
| `/diario` | O diário privado dela |
| `/humor` | O que ela está fazendo agora |
| `/relacionamento` | Disponível para todos os membros em cada bot; mostra seu vínculo com aquela personagem |
| `/silencio` | Pausa ou reativa as respostas automáticas neste canal (Rem, Ram, Echidna e Shaula) |
| `/consequencias` | O que ficou marcado na relação |
| `/assuntos` | Assuntos que ficaram em aberto entre vocês |
| `/timeline` | A história de vocês em ordem |
| `/ranking` | Quem mais conversa com ela |
| `/aniversario [DD/MM]` | Registra (a personagem te menciona e promete lembrar) ou consulta o seu aniversário |
| `/presente <item>` | Dá um presente a ela |
| `/carta` | Ela escreve uma carta curta para você |
| `/fofoca <membro>` | Ela comenta outro membro do servidor, na frente de todos |
| `/laboratorio` | *(só Echidna)* Onde ela está, e a atmosfera do Castelo agora |
| `/carta <tema>` | *(só Echidna)* Uma carta dela — termina em "E." |
| `/observacoes` | *(só Echidna)* O que ela já concluiu sobre você |
| `/experimento` | *(só Echidna)* As perguntas que ela fez e o que você respondeu |
| `/conselho <pergunta>` | *(só Echidna)* Abre o menu das seis bruxas |
| `/questionar` | *(só Echidna)* Sessão de perguntas de Re:Zero até o arco 6 — continua sozinha, com botão Parar |
| `/satella` `/minerva` `/daphne` `/typhon` `/carmilla` `/sekhmet` | *(só Echidna)* Consulta uma bruxa direto |

`/carta` gasta uma chamada de IA e tem freio de 30 minutos por pessoa.

`/questionar` **não gasta IA**: as perguntas e as correções vêm do código
(`echidna_quiz.py`). A dificuldade sobe sozinha — 2 acertos seguidos no fácil,
3 no médio — e errar só desconta um acerto da sequência.

**O que ela lembra sozinha:** além dos comandos, o contexto de cada conversa
inclui os últimos presentes recebidos (`/presente` volta a aparecer na fala
dela), o aniversário dela (2/2) chegando, a troca de apelido do membro, o fato
de a irmã ter conversado com a pessoa no mesmo dia e — quando a irritação passa
de 70 — uma pausa explícita na conversa.

**Quem vê o quê:** `/relacionamento` aparece no menu de comandos para todos os membros
nos quatro bots e qualquer pessoa pode executá-lo. O painel responde em mensagem privada
(ephemeral), mostrando apenas o vínculo de quem chamou o comando. `/admin_relacionamento`
também é privado e exclusivo do dono;
no bot de cada personagem, permite consultar o vínculo de um membro com aquela
personagem. Os demais comandos de consulta mantêm a visibilidade indicada em suas
descrições. Ficam privados também os que mexem em configuração ou apagam dados
(`/resetar_conversa`, `/limpar_memoria`, `/confirmar_limpeza`, `/cancelar_limpeza`,
`/sem_mencoes`, `/aceitar_mencoes`) e os de administração.

**Somente administração:**

| Comando | O que faz |
|---|---|
| `/admin_painel` | Abre o painel privado de memórias de Rem e Ram |
| `/admin_ajustar_relacao` | Ajusta confiança, afinidade, respeito, intimidade, irritação ou admiração |
| `/admin_relacionamento <membro>` | No bot de cada personagem, abre o mesmo painel visual de `/relacionamento` para o membro escolhido |
| `/admin_esquecer_membro` | Apaga tudo o que as personagens sabem de um membro |
| `/admin_status` | Latência, acerto do cache e linhas de memória |

Os comandos antigos com `!` **não existem mais**. Mensagens que começam com `!`
agora são tratadas como conversa normal.

### Painel de memórias (`/admin_painel`)

- Selecione Rem ou Ram, escolha a pessoa-alvo (menção, nome ou ID), adicione
  lembranças e liste, edite ou exclua os registros.
- O painel mostra **nome e foto** da pessoa-alvo, não o ID cru.
- Cada registro é salvo no Supabase separado por personagem e usuário. A
  personagem correspondente recebe esses fatos como acontecimentos vividos.
- As lembranças do painel usam a tabela `sisters_shared_memory`.

O reset de conversa remove apenas o histórico curto da personagem com o autor. A limpeza completa remove os dados pessoais e o relacionamento daquele membro com aquela personagem, além de registros atribuídos que possam ser identificados com segurança.

## Testes

Com Python 3.13 e dependências instaladas (`pip install -r requirements.txt`):

```bash
python -m compileall -q .
python -m pytest -q
python -m unittest discover -s tests -v
```

A suíte deve ser executada com as dependências de `requirements.txt` instaladas. Os testes automatizados não substituem a validação integrada com Discord, Supabase e provedores reais.

Os testes rodam sem tokens e sem banco: os módulos de memória são simulados. O pacote `tzdata` é obrigatório no Windows e em contêineres mínimos, senão `ZoneInfo("America/Sao_Paulo")` falha.

## Documentação complementar

- `docs/DOCUMENTACAO_COMPLETA_V7.md` — visão técnica extensa de arquitetura, variáveis, modelos, memória, Supabase e funcionalidades.
- `supabase/README.md` — esquema do banco, tabelas e como executar cada script.
- `docs/MIGRACAO_SUPABASE_V7.md` — como executar e entender a migração.
- `docs/CHANGELOG.md` — resumo das alterações.
- `docs/` — auditorias, diagnósticos e notas de correção (histórico).
- `docs/ANALISE_CODIGO_2026-12.md` — análise externa do código com os problemas encontrados.
- `docs/ECHIDNA.md` — ficha da personagem Echidna.
- `docs/ECHIDNA_VOZ.md` — pesquisa de voz: como a Echidna fala, age e pensa.
- `docs/BASE_PERSONALIDADE_E_FONTES.md` — fontes e regras de personalidade.
- `docs/RELACIONAMENTOS_E_COMPORTAMENTO.md` — funcionamento dos relacionamentos.
- `docs/GDD_ADAPTADO.md` — documento de design do projeto.

## Linha do tempo

Realidade alternativa depois do arco 3 de Re:Zero. Rem manteve suas memórias; nenhuma das irmãs conhece o Retorno pela Morte; o membro do Discord não é Subaru.

Este é um projeto de fã, não oficial.

## Memória de Continuidade Global

Guarda a **história da própria personagem**, e não a relação dela com um membro.
Se a Rem começa a namorar o Pietro, qualquer membro que falar com ela (e a Ram,
que é irmã dela) passa a saber disso, hoje e daqui a meses.

- **Captura automática**: durante as conversas, as personagens registram sozinhas
  os acontecimentos duradouros (namoro, término, amizade, segredo, promessa...).
  Só vale o que ela confirmou na própria resposta, com um trecho literal como prova.
- **Painel completo** (`/painel` > *Continuidade global*): cadastrar, ver, corrigir
  o texto, mudar a audiência, fixar marcos, aprovar ou rejeitar e apagar.
- **Situação atual** continua verdadeira até ser alterada; **acontecimento** é
  histórico permanente. Quando a situação muda (um término), o passado continua
  como lembrança.
- **Marcos** 📌: namoros, términos, noivados, casamentos e grandes mudanças ficam
  fixados e voltam ao prompt para sempre, por mais antigos que sejam. Você também
  pode fixar qualquer acontecimento.
- **Audiência**: quem sabe de cada registro. `Rem e Ram` (padrão das irmãs), `só
  ela` (padrão da Echidna) ou `todas`. DMs, canais ocultos e segredos ficam sempre
  só com a personagem que os viveu.
- **Iniciativa própria**: um acontecimento novo (até 72 h) pode ser comentado
  espontaneamente pela própria personagem, no máximo 2 vezes.
- **Você tem a palavra final**: uma situação que você definiu no painel não é
  sobrescrita pela captura; a mudança vira um registro ⏳ pendente. Com
  `WORLD_AUTO_APPROVAL=1`, *tudo* que for capturado espera a sua aprovação.
- **Privacidade do membro**: quando alguém limpa a própria memória, o que foi
  capturado automaticamente sobre ele também é apagado.

### Como usar

1. Rode `supabase/migracao_v15.sql` no Supabase (depois da v13; serve com ou sem a v14).
2. Faça o deploy. Nada mais é obrigatório: a captura já vem ligada.
3. No Discord, abra `/painel` e clique em **Continuidade global** para
   acompanhar o que foi registrado (🤖 = automático, ⏳ = pendente, 📌 = marco).

Variáveis opcionais: `WORLD_AUTO_CAPTURE`, `WORLD_AUTO_APPROVAL`,
`WORLD_AUTO_AUDIENCE`, `WORLD_CAPTURE_COOLDOWN` (veja `.env.example`).

Código em `world_continuity.py` (armazenamento, audiência e prompt) e
`world_capture.py` (captura automática); testes em `tests/test_world_continuity.py`
e `tests/test_world_capture.py`. Detalhes em `docs/MEMORIA_CONTINUIDADE_GLOBAL.md`.

## Romance

Rem e Ram podem desenvolver sentimentos pelos membros e namorar.

- `/namorar`: pede a personagem em namoro. Ela aceita ou recusa (sem IA).
- `/terminar`: termina o namoro. `/status_namoro`: como ela se sente (só você vê).
- Se a felicidade dela ficar baixa por dias, ela avisa, pede para conversar e só
  depois termina. Você (dono) recebe uma DM com 24 h para impedir.
- `/admin_romance` (dono): ver, **proteger** (nunca termina sozinho), terminar, ajustar interesse.
- Namoro que já existe (ex.: Ram e o dono): rode `/admin_romance` com a ação Proteger.
  Isso não altera nenhuma memória.

### Como usar

1. Rode `supabase/migracao_v16.sql` no Supabase (cria a tabela-base do namoro).
2. Rode `supabase/migracao_v17.sql` (adiciona preferências e a tabela separada de memórias românticas).
3. Faça o deploy.
4. Proteja os namoros que já existem com `/admin_romance`.

Além de `/namorar`, `/terminar` e `/status_namoro`, o casal passa a ter `/encontro`, `/nosso_resumo`, `/album`, `/apelido`, `/surpresa`, `/reconciliar`, `/preferencias_casal`, `/primeiras_vezes` e `/tempo_juntos`. Presentes e cartas feitos durante o namoro também viram marcos. Lembranças de acontecimentos pessoais são capturadas de forma conservadora, com assunto e contexto, em `romance_memories`, sem misturá-las às memórias gerais. Assuntos pendentes podem ser retomados naturalmente; os mesmos fatos não devem aparecer a cada conversa.

A fase do relacionamento é narrativa (início, confortável, profundo ou desgastado); preferências, piadas internas e hábitos são individuais para cada casal. O agendador anuncia os aniversários mensais. A limpeza de memória da própria personagem também remove seus dados românticos.

Variáveis: `ROMANCE_ENABLED`, `ROMANCE_AUTO_BREAKUP` (veja `.env.example`).
Código em `romance.py`; testes em `tests/test_romance.py`.

## NVIDIA NIM (opcional)

Para ativar o provedor NVIDIA, configure `NVIDIA_API_KEY` nas variáveis de ambiente.
O código usa o endpoint OpenAI-compatible `https://integrate.api.nvidia.com/v1`.
O modelo padrão é `nvidia/nemotron-3-nano-30b-a3b`; altere `NVIDIA_MODEL` se
seu catálogo/conta disponibilizar outro modelo. A NVIDIA entra como fallback na
ordem padrão e também pode ser posicionada usando `AI_ORDER_SIMPLE`,
`AI_ORDER_NORMAL` e `AI_ORDER_COMPLEX`. O `/limites_ia` mostra chamadas observadas
e períodos de espera, mas o saldo/limites da conta devem ser conferidos no painel
da NVIDIA.


## Relacionamento avançado

A evolução por atributos independentes, memórias emocionais, reações de retorno e o comando privado `/relacionamento` estão descritos em [`docs/RELACIONAMENTO_AVANCADO.md`](docs/RELACIONAMENTO_AVANCADO.md). Antes do deploy, execute `supabase/migracao_v20_relacionamento_avancado.sql` no SQL Editor do Supabase. Em uma instalação nova, rode primeiro o schema base e as migrações necessárias das personagens (v10/Echidna e v18/Shaula), depois a v20.


### Memória passiva de conversas públicas da Rem

A Rem registra, sem responder, mensagens que sejam respostas a outro membro ou menções direcionadas a outros membros no canal configurado. Cada observação é associada aos IDs dos participantes e recuperada separadamente para a pessoa correspondente. Mensagens de bots/webhooks, comandos e textos que aparentem conter credenciais/dados altamente sensíveis são ignorados. Para ativar em banco existente, execute `supabase/migracao_v21_observacao_passiva.sql`. A migração é aditiva e não modifica as memórias armazenadas anteriormente.
