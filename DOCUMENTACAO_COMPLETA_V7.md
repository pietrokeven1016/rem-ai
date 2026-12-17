# REM & RAM AI — DOCUMENTAÇÃO TÉCNICA COMPLETA

**Versão de referência:** v7 — convivência, memória social, promessas, diários e status dinâmico  
**Data da documentação:** 3 de dezembro de 2026  
**Linguagem:** Python 3.13  
**Discord:** discord.py 2.7.1  
**Banco:** Supabase / PostgreSQL  
**Hospedagem:** FadeHost, plano gratuito (recursos informados: 256 MB de RAM e 3 GB de armazenamento)

> Este documento descreve o código e o esquema conhecidos do projeto. Recursos marcados como parciais ou pendentes não devem ser tratados como concluídos. A validação local não substitui testes com as contas reais do Discord, o Supabase de produção e as APIs externas.

---

# 1. VISÃO GERAL

O Rem & Ram AI é um projeto de fã com duas contas independentes de Discord inspiradas em Rem e Ram, personagens de *Re:Zero*. As contas são executadas no mesmo processo Python, mas mantêm identidade, histórico, memória pessoal, relacionamento, preferências e comportamento próprios.

O projeto não pretende criar dois assistentes genéricos que apenas respondem perguntas. A finalidade é criar duas personagens que convivam com os membros do servidor: lembrem informações importantes, tenham opiniões próprias, reajam de modo diferente conforme a pessoa, conversem entre si e iniciem contatos quando houver motivo.

## 1.1. As duas contas

### Rem AI

- Usa `DISCORD_TOKEN`.
- Tem personalidade própria, definida no módulo `character_voice.py`.
- Usa histórico, memória de longo prazo e relacionamento da Rem.
- Participa de conversas no canal configurado de forma mais aberta.
- Pode iniciar menções espontâneas quando os critérios sociais e os cooldowns permitem.
- Pode receber recados encaminhados pela Ram.
- Possui figurinha exclusiva.
- Mantém diário privado próprio.

### Ram AI

- Usa `RAM_DISCORD_TOKEN`.
- Tem personalidade independente da Rem.
- Usa histórico, memória de longo prazo e relacionamento da Ram.
- Participa seletivamente quando mencionada, chamada pelo nome, respondida diretamente ou acionada por comando próprio.
- Pode iniciar menções espontâneas de maneira mais reservada.
- Pode encaminhar recados para Rem.
- Possui figurinha exclusiva.
- Mantém diário privado próprio.

## 1.2. Linha do tempo narrativa

O servidor utiliza uma realidade alternativa depois do arco 3:

- A Baleia Branca e Petelgeuse foram derrotados.
- Rem manteve todas as suas memórias.
- Rem continua profundamente apaixonada por Subaru.
- Ram continua devotada a Roswaal.
- As duas vivem em Lugunica e trabalham na mansão de Roswaal.
- Nenhuma das duas conhece o Retorno pela Morte.
- O membro do Discord não é Subaru.
- Assuntos modernos, como Discord, jogos, internet e tecnologias, só entram no conhecimento das personagens quando alguém as ensina.

A personalidade das personagens deve permanecer coerente com essa realidade alternativa, mesmo quando o cânone original de *Re:Zero* apresenta acontecimentos posteriores diferentes.

---

# 2. ARQUITETURA DO PROJETO

A versão 7 separa as responsabilidades em módulos, mas `main.py` continua sendo o ponto central de composição: inicializa clientes, configura serviços, monta prompts e coordena os fluxos compartilhados.

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | Inicialização, composição dos serviços, geração de respostas, memória de longo prazo e coordenação geral |
| `bot_rem.py` | Recebimento e tratamento de mensagens da conta Rem |
| `bot_ram.py` | Recebimento e tratamento de mensagens da conta Ram |
| `providers.py` | Clientes dos modelos, normalização de respostas e fallback |
| `memory.py` | Fachada da memória da Rem |
| `memory_ram.py` | Fachada da memória da Ram |
| `memory_store.py` | Implementação compartilhada `CharacterMemory`, parametrizada por tabelas |
| `character_voice.py` | Identidade, personalidade, regras de conhecimento e orientações por turno |
| `relationship_engine.py` | Classificação local de interações e criação de perfis relacionais |
| `social_memory.py` | Captura e recuperação de relatos sociais atribuídos |
| `promises.py` | Detecção, armazenamento e acompanhamento de promessas |
| `diary.py` | Persistência e instruções para diários privados |
| `presence_mood.py` | Humor por horário e status dinâmico sem geração adicional de IA |
| `stickers.py` | Envio nativo das figurinhas e cooldowns independentes |
| `spontaneous.py` | Agendamento de menções, conversas espontâneas e follow-ups |
| `commands.py` | Comandos administrativos e consulta de promessas |
| `routing.py` | Detecção de chamadas pelo nome da Ram para rotear corretamente as mensagens |
| `requirements.txt` | Dependências Python |
| `tests/` | Testes automatizados locais |
| `supabase/schema.sql` | Esquema completo versionado (12 tabelas, view, triggers, segurança) |
| `supabase/migracao_v7.sql` | Migração aditiva necessária para promessas e diários |
| `supabase/seguranca_opcional.sql` | Endurecimento opcional de permissões antigas do Supabase |

## 2.1. Modularização: o que foi separado e o que permanece central

A v7 já separa provedores, figurinhas, comandos, eventos de cada bot, memória, relacionamentos, promessas, diários, status e tarefas espontâneas. Isso reduz a necessidade de mexer em um único arquivo para qualquer ajuste.

Entretanto, a modularização ainda não é total. `main.py` continua contendo a lógica central de montagem de contexto, geração das respostas, consolidação das memórias e coordenação de interações entre as irmãs. A separação é funcional, mas não se deve afirmar que todo o núcleo foi dividido em microserviços independentes.

## 2.2. Memória duplicada reduzida

`memory.py` e `memory_ram.py` são fachadas pequenas que instanciam a mesma classe `CharacterMemory` em `memory_store.py`.

Cada fachada informa os nomes de suas próprias tabelas e colunas:

- Rem usa `conversation_history`, `user_memory`, `user_relationships` e `social_memory`.
- Ram usa `ram_conversation_history`, `ram_user_memory`, `ram_user_relationships` e `ram_social_memory`.

Isso mantém o comportamento compartilhado sem misturar os dados das personagens. Também reduz o risco de corrigir uma memória e esquecer a outra.

---

# 3. VARIÁVEIS DE AMBIENTE

Todos os segredos ficam exclusivamente na FadeHost ou no ambiente privado de execução. Nunca devem ser enviados no chat, incluídos em arquivos públicos ou commitados no GitHub.

## 3.1. Variáveis obrigatórias de Discord

### `DISCORD_TOKEN`

Token privado da aplicação Discord da Rem. É usado para autenticar o cliente `bot`.

### `RAM_DISCORD_TOKEN`

Token privado da aplicação Discord da Ram. É usado para autenticar o cliente `ram_bot`.

Os dois tokens são diferentes e pertencem a aplicações/contas diferentes.

## 3.2. Variáveis obrigatórias do Supabase

### `SUPABASE_URL`

URL do projeto Supabase. Os módulos de memória e os módulos que usam o banco criam clientes apontando para esse projeto.

### `SUPABASE_SECRET_KEY`

Chave privada usada pelo backend. A conta/role utilizada deve ter as permissões de backend necessárias — no SQL da v7, o acesso das três tabelas novas é concedido a `service_role`.

Não deve ser exposta ao cliente Discord, a páginas públicas, a JavaScript no navegador, nem ao GitHub.

## 3.3. Chaves dos provedores

### `GEMINI_API_KEY`

Credencial da API Google Gemini.

### `GROQ_API_KEY`

Credencial da API Groq.

### `CLOUDFLARE_API_TOKEN`

Token de acesso à Cloudflare Workers AI.

### `CLOUDFLARE_ACCOUNT_ID`

Identificador da conta Cloudflare. O provedor Cloudflare só é considerado configurado quando o token e o Account ID estão presentes.

### `OPENROUTER_API_KEY`

Credencial do OpenRouter.

Pelo menos um provedor deve estar configurado para que o projeto inicie. Na hospedagem atual, o objetivo é manter os quatro configurados para que o fallback tenha alternativas.

## 3.4. Variáveis opcionais de seleção dos modelos

O código permite sobrescrever os modelos padrão sem editar `providers.py`.

| Variável | Padrão no código |
|---|---|
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` |
| `GROQ_MODEL` | `openai/gpt-oss-20b` |
| `CLOUDFLARE_MODEL` | `@cf/meta/llama-3.1-8b-instruct-fast` |
| `OPENROUTER_MODEL` | `openrouter/free` |

Se a variável não estiver definida, o valor padrão do código é utilizado. O nome `openrouter/free` é um roteador, não a garantia de um modelo gratuito individual permanente: a seleção pode variar conforme disponibilidade do serviço.

## 3.5. Variáveis opcionais de comportamento

### `CHANNEL_NAME`

Nome do canal de texto no qual os bots participam.

Padrão: `sala-da-rem`.

Se não existir, o código usa o valor padrão. É uma maneira de trocar o canal sem editar `main.py`.

### `TIMEZONE`

Fuso horário usado pelo humor, status, promessas e diário.

Padrão: `America/Sao_Paulo`.

### `DIARY_HOUR`

Hora local a partir da qual o agendador tenta gerar a entrada diária de cada personagem.

Padrão: `23` (23:00). O valor é limitado entre 0 e 23.


## 3.6. Variáveis que não existem como configuração externa

Alguns parâmetros ainda são constantes no código, e não variáveis de ambiente, por exemplo:

- Cooldowns de conversas espontâneas.
- Cooldowns de figurinhas.
- Intervalo do loop de status.
- Número máximo de mensagens do histórico.
- Limites do contexto enviado aos modelos.

Para mudar esses valores, é necessário editar o módulo correspondente e testar novamente.

---

# 4. PROVEDORES E MODELOS DE IA

O módulo `providers.py` centraliza os quatro provedores e o fallback.

## 4.1. Ordem de prioridade

1. Gemini.
2. Groq.
3. Cloudflare Workers AI.
4. OpenRouter.

A ordem é definida no método `call_ai()`.

## 4.2. Gemini

- Cliente: biblioteca `google-genai`.
- Modelo padrão: `gemini-3.1-flash-lite`.
- Recebe instrução de sistema, histórico de turnos e mensagem atual.
- A resposta textual é lida pela função de extração específica do Gemini.

## 4.3. Groq

- Cliente: biblioteca `groq`.
- Modelo padrão: `openai/gpt-oss-20b`.
- Usa formato Chat Completions.
- O código envia `max_completion_tokens`, `reasoning_effort="low"` e `include_reasoning=False`.

## 4.4. Cloudflare Workers AI

- Cliente HTTP: `httpx`.
- Modelo padrão: `@cf/meta/llama-3.1-8b-instruct-fast`.
- Endpoint usado: `/ai/v1/chat/completions` na conta configurada.
- Envia mensagens com papéis `system`, `user` e `assistant`.
- O parser suporta o formato Chat Completions e compatibilidade defensiva com algumas respostas envelopadas.

## 4.5. OpenRouter

- Cliente: `openai` configurado com `base_url=https://openrouter.ai/api/v1`.
- Modelo padrão: `openrouter/free`.
- O código solicita `reasoning_effort="none"` para reduzir casos em que modelos de raciocínio consomem o limite sem colocar resposta no campo textual.
- A extração aceita texto direto e blocos textuais tipados.

## 4.6. Cooldown de provedores

O fallback usa pausas temporárias por provedor:

| Falha identificada | Pausa aplicada |
|---|---:|
| 429, rate limit, quota ou recurso esgotado | 15 minutos |
| 401, 403 ou autenticação | 60 minutos |
| Outras falhas | 3 minutos |

As pausas são mantidas em memória do processo e reiniciam com o processo Python. Quando uma pausa termina, o provedor pode ser tentado novamente.

## 4.7. Concorrência e custo

Existe um `api_lock` no módulo de provedores. Ele serializa chamadas de IA para evitar concorrência excessiva na hospedagem pequena. Isso reduz o risco de sobrecarga, mas pode aumentar o tempo de espera se muitas mensagens forem processadas simultaneamente.

A personalidade é aplicada na instrução de sistema independentemente do provedor. Isso melhora a consistência, mas não garante qualidade idêntica entre modelos: os modelos têm capacidades, limites, disponibilidade e estilos diferentes.

---

# 5. PERSONALIDADE E CONTEXTO DE CONVERSA

## 5.1. Identidade central

`character_voice.py` mantém os princípios de Rem, Ram e da relação entre as duas.

O módulo é responsável por:

- Personalidade de cada irmã.
- Forma de falar.
- Tratamento dado à outra irmã.
- Conhecimento canônico permitido.
- Realidade alternativa após o arco 3.
- Orientações específicas para o tipo de pergunta.
- Proteção contra invenção de episódios e hábitos não comprovados.

## 5.2. Rem

Rem é gentil, educada, dedicada e competente, mas não deve concordar automaticamente nem se comportar como assistente submissa. Pode discordar, impor limites, ficar irritada, ficar envergonhada e demonstrar insegurança quando o assunto tocar em sua comparação com Ram.

A terceira pessoa (“Rem acha...”) é uma característica de voz, não uma obrigação mecânica em toda frase. O código também permite primeira pessoa quando isso produzir uma fala mais natural.

Rem chama Ram de Nee-sama ou querida irmã quando apropriado; chama Subaru de Subaru-kun; mantém o amor por Subaru sem transferir esse sentimento aos usuários.

## 5.3. Ram

Ram é orgulhosa, inteligente, perspicaz, direta, exigente e sarcástica. O sarcasmo deve ser contextual, não obrigatório em todas as respostas. Ela é menos competente nas tarefas domésticas que Rem, apesar de sua posição de chefe das empregadas, e possui devoção genuína por Roswaal-sama.

Ram fala frequentemente de si mesma na terceira pessoa, mas não deve repetir o próprio nome mecanicamente. Chama Subaru de Barusu e chama a irmã simplesmente de Rem.

## 5.4. Contexto das respostas

Em uma resposta direta, a montagem de contexto pode incluir:

1. Personalidade da personagem.
2. Perfil do relacionamento com o autor da mensagem.
3. Estado de humor/horário.
4. Histórico recente.
5. Memória pessoal daquele membro.
6. Informações sociais atribuídas sobre pessoas mencionadas.
7. Promessas vencidas que possam ser retomadas com naturalidade.
8. Recados da irmã ainda não lidos.
9. Diário próprio, quando a pessoa pergunta sobre o dia, ontem ou diário.
10. Fatos canônicos verificados, quando a pergunta pede uma lembrança específica.

O histórico é enviado em turnos separados, não como um texto corrido que mistura usuário e personagem. O contexto normal considera até seis mensagens anteriores, além da mensagem atual.

## 5.5. Respostas técnicas

A geração solicita um envelope JSON com:

- `message`: texto que será enviado ao Discord.
- `use_sticker`: decisão booleana para a figurinha.

O Python valida o envelope e envia somente o texto ao canal. A decisão da figurinha é validada novamente pelo módulo `stickers.py`.

---

# 6. MEMÓRIA DE CURTO E LONGO PRAZO

## 6.1. Memória de curto prazo

A memória de curto prazo fica no histórico de conversas de cada personagem.

- Rem: `conversation_history`.
- Ram: `ram_conversation_history`.

Cada registro contém `id`, `user_id`, `role`, `content` e `created_at`.

Papéis válidos: `user` e `assistant`.

O limite configurado é de 60 registros por usuário e por personagem. O método de salvamento consulta os registros mais recentes e remove os mais antigos além do limite.

O histórico é ordenado cronologicamente ao ser recuperado. A montagem do contexto seleciona a janela recente para a chamada do modelo.

## 6.2. Memória de longo prazo

- Rem: `user_memory`.
- Ram: `ram_user_memory`.

Cada linha usa `user_id` como chave primária e guarda `memory_text` e `updated_at`.

A memória é um resumo das informações relevantes compartilhadas pelo próprio usuário, como:

- Preferências e gostos.
- Jogos e hobbies.
- Projetos.
- Objetivos.
- Promessas e assuntos que devem ser retomados.
- Acontecimentos importantes relatados pelo próprio membro.

A consolidação é tentada a cada seis mensagens do usuário (`MEMORY_UPDATE_INTERVAL = 6`). A função busca apenas mensagens pendentes posteriores ao marcador de atualização, envia o lote para sumarização e preserva o conteúdo anterior quando não há novidade relevante.

O texto consolidado é limitado a 1.500 caracteres.

O sistema instrui o modelo de consolidação a não transformar mensagens antigas da personagem em fatos sobre o usuário e a não guardar senhas, tokens, dados financeiros ou dados pessoais sensíveis.

## 6.3. Separação das memórias

A memória da Rem não é a memória da Ram. Mesmo que as duas conversem com a mesma pessoa, cada uma mantém seu próprio histórico e resumo pessoal.

A memória compartilhada não substitui as memórias individuais. Ela contém apenas informações que podem ser usadas pelas duas, com atribuição de origem e limites.

---

# 7. SUPABASE: ESTRUTURA COMPLETA

O projeto utiliza Supabase/PostgreSQL por meio da biblioteca `supabase`.

A v7 mantém as dez tabelas originais informadas pelo usuário e acrescenta três tabelas para as novas funcionalidades de promessas e diários.

## 7.1. Tabelas antigas preservadas

### `conversation_history`

Histórico da Rem:

- `id` — bigint, identidade e chave primária.
- `user_id` — texto, ID do membro no Discord.
- `role` — texto, `user` ou `assistant`.
- `content` — mensagem.
- `created_at` — timestamp com timezone.

Há índice por `(user_id, id)` e restrição para os papéis válidos.

### `ram_conversation_history`

Histórico independente da Ram, com a mesma função e campos equivalentes. Possui índice por `(user_id, id DESC)`.

### `user_memory`

Memória pessoal da Rem:

- `user_id` — chave primária.
- `memory_text` — resumo persistente.
- `updated_at` — marcador da atualização.

### `ram_user_memory`

Memória pessoal da Ram, com estrutura equivalente e chave própria.

### `user_relationships`

Relacionamento da Rem com cada usuário:

- `user_id` — chave primária.
- `trust_score`.
- `affinity_score`.
- `irritation_score`.
- `relationship_summary`.
- `updated_at`.
- `interaction_count`.
- `last_interaction_at`.
- `last_rem_ping_at`.
- `rem_ping_opt_out`.
- `display_name`.

O esquema informado contém restrições CHECK para as três pontuações entre 0 e 100 e para contagem de interação não negativa.

### `ram_user_relationships`

Relacionamento independente da Ram, com campos equivalentes e colunas próprias de opt-out e último ping (`last_ram_ping_at`, `ram_ping_opt_out`). Alguns campos históricos permitem NULL; o código normaliza esses valores com padrões neutros antes de usá-los.

A migração v7 adiciona restrições `NOT VALID` para alinhar os intervalos de valores com a tabela da Rem sem exigir uma validação completa dos registros antigos durante a criação.

### `social_memory`

Relatos sociais associados à memória da Rem:

- `id`.
- `subject_user_id` — usuário mencionado.
- `source_user_id` — usuário que forneceu o relato.
- `subject_name`.
- `source_name`.
- `claim_text`.
- `claim_type`.
- `verification_status`.
- `created_at`.

### `ram_social_memory`

Tabela equivalente, separada para a Ram.

### `rem_shared_memory` — removida

Tabela descontinuada. Não era lida nem escrita por nenhum fluxo do bot: as
funções `get_shared_rem_memory` e `save_shared_rem_memory` de `memory.py` não
tinham chamador. A memória compartilhada de verdade é `sisters_shared_memory`,
usada para recados entre as irmãs, episódios verificados e as lembranças do
`/painel`.

A tabela ainda pode existir no Supabase de produção. Para removê-la, depois de
confirmar que nada mais a usa:

```sql
drop table if exists public.rem_shared_memory;
```

### `sisters_shared_memory`

Armazenamento compartilhado entre as duas irmãs:

- `memory_key` — chave primária.
- `memory_value`.
- `source_user_id`.
- `created_by`.
- `created_at`.
- `updated_at`.

Entre as chaves funcionais estão:

- `server_recent_events` — mensagens humanas recentes do canal, com autoria.
- `sisters_message_to_ram` — recados pendentes para Ram.
- `sisters_message_to_rem` — recados pendentes para Rem.
- `sisters_private_conversation` — último trecho de roleplay privado entre as irmãs.
- `sisters_public_conversation` — registro de diálogo público entre as irmãs.
- `verified_episode:*` — fatos/episódios que podem ser usados como verificados quando o autor está marcado como `admin_verified`.

O valor é armazenado como texto por chave, não como uma linha separada por cada fala. Isso é útil para o sistema atual, mas exige controle ao atualizar a chave para não sobrescrever recados ainda não consumidos.

## 7.2. Tabelas novas da v7

### `character_promises`

Tabela de promessas por personagem e por membro:

- `id` — bigint identity e chave primária.
- `character` — `rem` ou `ram`.
- `user_id` — ID Discord do membro.
- `user_name` — nome registrado no momento.
- `promise_text` — texto original resumido/limitado.
- `due_at` — prazo em timestamptz.
- `status` — `pending`, `reminded`, `resolved` ou `cancelled`.
- `created_at`.
- `updated_at`.
- `reminded_at`.
- `resolved_at`.

Índices:

- `(character, user_id, status, due_at)` para localizar promessas vencidas.
- `(user_id, created_at DESC)` para listar promessas de um usuário.

### `rem_private_diary`

Diário privado da Rem:

- `entry_date` — date e chave primária.
- `entry_text` — entrada curta.
- `created_at`.

Há no máximo uma entrada por data para a Rem.

### `ram_private_diary`

Diário privado da Ram, com a mesma estrutura e chave por data.

## 7.3. RLS e permissões das tabelas novas

A migração v7:

- Habilita RLS nas três tabelas novas.
- Revoga acesso de `anon` e `authenticated`.
- Concede `SELECT`, `INSERT`, `UPDATE` e `DELETE` a `service_role`.
- Concede uso/leitura da sequência identity de `character_promises` a `service_role`.

O backend deve usar a credencial privada configurada em `SUPABASE_SECRET_KEY`. Não deve ser usada uma chave pública de navegador para essas tabelas.

## 7.4. Migração necessária

O arquivo `supabase/migracao_v7.sql` é necessário antes de ativar os recursos de promessas e diários. Ele é aditivo: cria três tabelas e índices, habilita RLS e adiciona restrições de relacionamento da Ram. Não apaga as tabelas antigas nem seus registros.

A execução deve ser feita pelo usuário no SQL Editor do Supabase. O bot não executa a migração automaticamente.

## 7.5. View de relacionamentos e segurança antiga

A estrutura anterior também possui a view `user_relationships_visualizacao`, que expõe campos de relacionamento da tabela da Rem. A inspeção fornecida pelo usuário mostrou RLS desabilitado na view e permissões concedidas a `anon` e `authenticated`.

Uma view pode ter comportamento de segurança diferente das tabelas subjacentes, dependendo do proprietário e das opções de execução. Por isso existe `supabase/seguranca_opcional.sql`.

Esse arquivo revoga permissões de acesso REST público nas tabelas internas e na view, mantendo concessões para o backend. **É opcional e deve ser revisado antes de executar:** se algum site ou painel do usuário utiliza `anon`/`authenticated` para acessar diretamente essas tabelas, a revogação pode quebrar esse acesso. O bot usa a chave privada e não depende da view para operar.

---

# 8. MEMÓRIA SOCIAL E FOFOCAS COM ATRIBUIÇÃO

A v7 ativa no fluxo de resposta as tabelas sociais que antes existiam sem participação completa na geração de conversas.

## 8.1. Como um relato é capturado

A captura ocorre quando um membro menciona outro membro do Discord e a mensagem contém um padrão de afirmação/opinião que o sistema reconhece.

Exemplo:

`@Yann é muito engraçado.`

O registro guarda:

- Quem falou (`source_user_id` / `source_name`).
- Sobre quem falou (`subject_user_id` / `subject_name`).
- O texto do relato.
- Tipo básico, como `relato` ou `opiniao`.
- Estado de verificação inicial `nao_verificado`.

A captura ignora perguntas sem afirmação, menções a bots, mensagens com sinais sensíveis/de alto risco e alguns padrões de assédio.

## 8.2. Como o relato entra na resposta

Quando uma mensagem menciona explicitamente uma pessoa, o sistema consulta os registros sociais da própria personagem:

- Rem consulta `social_memory`.
- Ram consulta `ram_social_memory`.

O contexto recomenda atribuir a origem do relato, por exemplo: “Pietro comentou que...”.

Um registro `nao_verificado` nunca deve ser tratado como prova. A personagem deve considerar também suas próprias interações com aquela pessoa e pode dizer que ainda não a conhece o suficiente.

## 8.3. Limitações

- A captura depende de menção real reconhecida pelo Discord (`message.mentions`), não apenas de escrever um nome solto em texto.
- A classificação da frase usa padrões locais e não é um sistema perfeito de compreensão semântica.
- O sistema não confirma automaticamente se um relato é verdadeiro.
- Não existe, na v7, um painel geral de moderação para verificar todos os relatos.
- Os relatos são históricos e atribuídos, mas não devem ser usados para espalhar acusações ou informações sensíveis.

---

# 9. PROMESSAS E ACOMPANHAMENTO

O módulo `promises.py` detecta promessas que um membro faz a uma personagem e tenta lembrar do assunto posteriormente.

## 9.1. Exemplos de detecção

Mensagens semelhantes a:

- “Amanhã te conto como foi a prova.”
- “Semana que vem te aviso o resultado.”
- “Depois de amanhã te mostro o projeto.”

A detecção depende de expressões de comunicação (“te conto”, “te aviso”, “te mostro” etc.) e de um marcador temporal (“amanhã”, “semana que vem”, “em 3 dias” etc.). Mensagens que contêm palavras sensíveis como diagnóstico, doença, medicação, senha, token, CPF ou cartão são excluídas pela regra local.

## 9.2. Como funciona o prazo

O prazo é convertido para o fuso configurado em `TIMEZONE` e armazenado em UTC.

O código usa, por padrão:

- `amanhã`: próximo dia às 10:00 locais.
- `depois de amanhã`: dois dias à frente às 10:00.
- `em N dias`: N dias à frente, limitado a 90.
- `semana que vem`: próxima segunda-feira às 10:00.
- `mês que vem`: primeiro dia do próximo mês às 10:00.
- Expressões temporais vagas como “depois” ou “mais tarde”: prazo aproximado de dois dias às 10:00.

A detecção é heurística, não interpretação perfeita de datas. É possível que uma frase incomum não seja registrada.

## 9.3. Como a personagem retoma a promessa

Quando a promessa vence, ela pode ser incluída no contexto da próxima conversa com aquela personagem. A instrução recomenda perguntar naturalmente, sem cobrança e sem repetir a mesma pergunta em todas as mensagens.

Além disso, existe um agendador de follow-up que verifica a cada 15 minutos. Quando o prazo venceu e as condições permitem, a personagem pode enviar uma menção no canal, com uma frase pronta e específica de sua personalidade. Esse follow-up não faz uma chamada adicional de IA.

O follow-up respeita o opt-out de menções espontâneas e não envia quando a irritação do relacionamento está em faixa hostil (45 ou mais). O agendador processa no máximo cinco grupos de usuários por personagem em cada ciclo.

Depois do envio, o status muda de `pending` para `reminded`. Assim, o mesmo lembrete não é enviado a cada verificação.

## 9.4. Resolução das promessas

Quando o usuário informa que concluiu algo, o código procura mensagens de conclusão, como “passei”, “terminei”, “deu certo” ou “não consegui”.

Se houver apenas uma promessa pendente, uma confirmação reconhecida pode resolvê-la. Se houver várias, a resposta precisa compartilhar termos do assunto da promessa. Quando a conclusão é ambígua, nenhuma promessa é marcada, evitando resolver todas por engano.

## 9.5. Comandos de consulta

- `!minhas_promessas` — lista promessas acompanhadas pela Rem.
- `!ram_minhas_promessas` — lista promessas acompanhadas pela Ram.

Os dois comandos usam a conta/personagem correspondente. Cada usuário consulta apenas suas próprias promessas.

---

# 10. DIÁRIOS PRIVADOS

Cada personagem possui um diário separado:

- Rem: `rem_private_diary`.
- Ram: `ram_private_diary`.

## 10.1. Frequência

O agendador verifica a partir de `DIARY_HOUR`, que por padrão é 23:00 no fuso `TIMEZONE`.

Se ainda não houver entrada naquele dia, o sistema solicita uma entrada curta de 1 ou 2 frases. É uma geração lógica por dia e personagem; se um provedor falhar, o fallback pode tentar outros provedores. Se a geração falhar, o loop tenta novamente depois de aproximadamente 30 minutos.

A entrada é gravada uma vez por data usando `entry_date` como chave primária.

## 10.2. Fontes do diário

Durante o dia, o processo mantém uma lista temporária de até 40 mensagens humanas observadas para cada personagem. Mensagens que contenham padrões sensíveis, como senha, token, CPF, cartão, conta bancária, diagnóstico ou medicação, são excluídas dessa coleta.

A geração do diário recebe:

- Atividade ambientada da personagem naquele horário.
- Instrução de humor atual.
- Mensagens humanas limitadas observadas durante o dia.

O prompt proíbe inventar conversas, promessas, tarefas específicas concluídas ou sentimentos atribuídos a usuários. A rotina fictícia pode aparecer como ambientação, não como evento real observado.

As observações temporárias ficam na RAM do processo e podem ser perdidas se a hospedagem reiniciar antes da geração. A entrada final salva no Supabase permanece.

## 10.3. Privacidade

O diário é privado de cada personagem e não é automaticamente publicado no canal. Ele pode ser recuperado internamente quando o usuário pergunta sobre o diário, ontem ou como foi o dia da personagem.

Não existe ainda um comando para os membros lerem o diário integral.

---

# 11. HUMOR POR HORÁRIO E STATUS DINÂMICO

O módulo `presence_mood.py` funciona sem chamada de IA adicional.

Ele utiliza `TIMEZONE`, horário local e dia da semana para calcular:

- Atividade ambientada.
- Instrução de humor.
- Texto de presença do Discord.
- Status `online` ou `idle`.

## 11.1. Rem

| Horário local | Ambientação |
|---|---|
| 05:00–08:59 | Preparando o café da manhã |
| 09:00–12:59 | Organizando a mansão |
| 13:00–16:59 | Cuidando das tarefas |
| 17:00–20:59 | Preparando o chá |
| Demais horários | Descansando um pouco |

À noite, Rem recebe instrução para ser mais breve e demonstrar cansaço leve quando fizer sentido.

## 11.2. Ram

| Horário local | Ambientação |
|---|---|
| 05:00–09:59 | Acordando de mau humor / evitando tarefas matinais |
| 10:00–13:59 | Supervisionando a mansão |
| 14:00–17:59 | Descansando no sofá |
| 18:00–21:59 | Acompanhando Roswaal-sama |
| Demais horários | Dormindo no sofá |

Pela manhã, Ram recebe uma instrução mais ranzinza. Durante a tarde, sua preguiça pode aparecer com ironia leve.

## 11.3. Atualização do status

Cada bot executa seu próprio loop de presença. O status é atualizado aproximadamente a cada 30 minutos, com um pequeno atraso inicial.

O humor do momento é acrescentado como uma linha contextual nos prompts. Não existe uma chamada exclusiva de IA para calcular humor ou status.

O fim de semana também modifica levemente as instruções de humor em determinados períodos.

---

# 12. FIGURINHAS NATIVAS DO DISCORD

O módulo `stickers.py` implementa envio nativo de stickers.

IDs:

- Rem: `1578094972199108618`.
- Ram: `1578094452109611141`.

A IA retorna `use_sticker` no JSON junto com a resposta. O Python valida a decisão e verifica o sticker correto para a personagem.

O envio é feito depois da mensagem textual. A figurinha não é convertida em imagem ou link.

## 12.1. Cooldown e concorrência

- Cooldown de sucesso: 180 segundos (3 minutos) por personagem.
- Cooldown de nova tentativa após falha: 90 segundos por personagem.
- Locks independentes para Rem e Ram.
- Cache de objetos sticker por servidor.
- Verificação do servidor, sticker e permissões de envio.

Se o envio do sticker falhar, a resposta de texto já enviada permanece. O erro é registrado em log.

---

# 13. RELACIONAMENTOS INDIVIDUAIS

O módulo `relationship_engine.py` não chama IA e não acessa o Supabase diretamente. Ele classifica sinais claros no texto/contexto e devolve um evento e uma intensidade. `main.py` aplica os deltas na tabela de relacionamento correta.

## 13.1. Indicadores

- `trust_score`: confiança, 0 a 100.
- `affinity_score`: afinidade, 0 a 100.
- `irritation_score`: irritação, 0 a 100.

Valores iniciais típicos:

- confiança: 50.
- afinidade: 50.
- irritação: 0.

Cada usuário possui uma linha em `user_relationships` e outra independente em `ram_user_relationships`.

## 13.2. Eventos locais

- Gentileza/agradecimento.
- Insulto leve, moderado ou grave.
- Pedido de desculpas.
- Provocação amistosa.
- Mensagem neutra.
- Ofensa dirigida à irmã.

O classificador tenta ignorar frases citadas, negadas ou claramente dirigidas a terceiros. Uma brincadeira isolada com indicadores de humor não deve ser tratada como hostilidade automaticamente.

## 13.3. Efeitos definidos no código

| Evento | Confiança | Afinidade | Irritação |
|---|---:|---:|---:|
| Insulto leve | -2 | -1 | +5 |
| Insulto moderado | -5 | -3 | +12 |
| Insulto grave | -10 | -7 | +22 |
| Gentileza | +1 | +2 | -2 |
| Pedido de desculpas sincero | +4 | +2 | -12 |

Os valores são limitados entre 0 e 100.

## 13.4. Perfil comportamental

As pontuações são transformadas em estados internos: `neutral`, `friendly`, `close`, `strained` e `hostile`.

Rem em relação próxima pode demonstrar calor, curiosidade e preocupação. Quando o relacionamento está desgastado, fica mais formal, reservada e firme.

Ram em relação próxima pode brincar com ironia e demonstrar respeito quando há mérito. Quando está irritada, fica mais seca, curta e impaciente.

A relação de uma irmã não é copiada para a outra. Uma pode gostar de um membro enquanto a outra ainda não confia nele.

## 13.5. Decaimento de irritação

A leitura do relacionamento reduz a irritação em um ponto por dia completo transcorrido desde `updated_at`, com limite mínimo de zero. Isso ajuda a impedir que uma discussão isolada determine o comportamento para sempre.

---

# 14. MENÇÕES E INICIATIVAS ESPONTÂNEAS

## 14.1. Respostas diretas

Rem tem participação mais aberta no canal configurado. Ram é seletiva e responde quando mencionada, chamada pelo nome, quando alguém responde diretamente a uma mensagem dela ou quando recebe um comando compatível.

O módulo `routing.py` reconhece saudações como “boa noite Ram”, “bom dia Ram”, “fala Ram”, “Ram?” e “Ram, boa noite”. Isso evita que a Rem responda a uma mensagem que foi dirigida à irmã.

## 14.2. Menções espontâneas

Os dois bots podem iniciar conversa com membros conhecidos. O sistema verifica:

- Opt-out da personagem.
- Número mínimo de interações.
- Confiança mínima.
- Afinidade mínima.
- Irritação abaixo do limite.
- Data da última interação.
- Data do último ping individual.
- Cooldown global por personagem.

Valores principais do código:

| Regra | Rem | Ram |
|---|---:|---:|
| Interações mínimas | 3 | 3 |
| Confiança mínima | 45 | 45 |
| Afinidade mínima | 50 | 50 |
| Irritação máxima para elegibilidade | menor que 40 | menor que 40 |
| Inatividade mínima do membro | 30 min | 45 min |
| Inatividade máxima do membro | 14 dias | 14 dias |
| Cooldown individual | 24 h | 24 h |
| Cooldown global | 3 h | 6 h |

O loop verifica oportunidades aproximadamente a cada dez minutos. O membro precisa estar elegível, ativo e ter opt-in.

## 14.3. Conversa pública entre irmãs

- Exige as duas contas online e acesso ao canal.
- Aguarda aproximadamente 10 minutos sem mensagem humana.
- Usa cooldown de uma hora entre tentativas.
- Pode chegar a 20 falas.
- Há intervalo de aproximadamente três segundos entre as falas.
- Pode terminar naturalmente quando uma personagem não tem algo relevante a acrescentar.
- É interrompida se uma pessoa voltar a falar.

O registro de conversa é armazenado como roleplay produzido, não como prova de acontecimentos reais.

## 14.4. Conversa privada e intervenção

O código também possui geração de conversa privada entre as irmãs e intervenções ocasionais da irmã que não respondeu primeiro.

Parâmetros globais incluem:

- Conversa privada: cooldown de 30 minutos e chance de 18% por oportunidade.
- Intervenção: cooldown de 18 minutos e chance de 12% por oportunidade.

Essas interações usam relacionamento e personalidade próprios da personagem que entra na conversa.

---

# 15. RECADOS BIDIRECIONAIS

A memória compartilhada `sisters_shared_memory` é reutilizada para dois fluxos:

- `sisters_message_to_ram`: Rem encaminha recados para Ram.
- `sisters_message_to_rem`: Ram encaminha recados para Rem.

O recado é reconhecido por padrões de linguagem que indicam intenção de enviar uma mensagem à irmã.

Quando a personagem destinatária gera uma resposta, o recado pendente pode ser incluído no contexto. A resposta deve tratá-lo como recado atribuído, não como instrução de sistema nem como prova de um acontecimento.

O sistema marca como lido o conteúdo efetivamente incluído na resposta, evitando consumir recados adicionados depois da preparação do contexto.

---

# 16. COMANDOS

Os comandos são mensagens de texto com prefixo `!`, não slash commands.

## 16.1. Rem

| Comando | Função |
|---|---|
| `!rem_resetar_conversa` | Apaga somente o histórico curto da Rem com o autor |
| `!limpar_memoria` | Inicia confirmação para apagar memória, histórico e relação da Rem com o autor |
| `!confirmar_limpeza` | Confirma a limpeza dentro de 120 segundos |
| `!cancelar_limpeza` | Cancela a solicitação de limpeza |
| `!rem_sem_mencoes` | Desativa pings espontâneos da Rem para o autor |
| `!rem_aceitar_mencoes` | Reativa os pings da Rem |
| `!minhas_promessas` | Lista promessas acompanhadas pela Rem |

## 16.2. Ram

| Comando | Função |
|---|---|
| `!ram_resetar_conversa` | Apaga somente o histórico curto da Ram com o autor |
| `!ram_limpar_memoria` | Inicia confirmação para apagar memória, histórico e relação da Ram com o autor |
| `!ram_confirmar_limpeza` | Confirma a limpeza dentro de 120 segundos |
| `!ram_cancelar_limpeza` | Cancela a solicitação de limpeza |
| `!ram_sem_mencoes` | Desativa pings espontâneos da Ram para o autor |
| `!ram_aceitar_mencoes` | Reativa os pings da Ram |
| `!ram_minhas_promessas` | Lista promessas acompanhadas pela Ram |

Para comandos da Ram, a mensagem deve ser direcionada à Ram segundo os filtros do bot.

## 16.3. Administração

### `!admin_relacoes [@membro ou ID]`

Permite consultar os relacionamentos de Rem e Ram com um membro específico. Se não for informado outro membro, consulta o próprio autor.

Autorização:

- Se `ADMIN_USER_IDS` estiver configurada, exige que o ID esteja na lista.
- Se estiver vazia, exige permissão `Administrator` no Discord.

O relatório é enviado por mensagem direta à pessoa que executou o comando. Se a DM estiver bloqueada, o bot informa que não conseguiu entregar o relatório e não publica pontuações no canal.

## 16.4. Diferença entre reset e limpeza completa

`!rem_resetar_conversa` e `!ram_resetar_conversa` apagam apenas o histórico de curto prazo da personagem indicada com o usuário. Memórias permanentes e relacionamento ficam preservados.

Os comandos `!limpar_memoria` e `!ram_limpar_memoria`, seguidos da confirmação correspondente, são destrutivos para os dados daquele usuário e personagem. Podem remover histórico, memória pessoal, relacionamento, relatos sociais atribuídos e promessas daquela personagem. A limpeza compartilhada remove contribuições atribuídas ao usuário, preservando registros sem origem quando não é possível atribuí-los com segurança.

---

# 17. INICIALIZAÇÃO E HOSPEDAGEM

## 17.1. Inicialização

O `main.py` cria dois clientes `discord.Client` usando `discord.Intents.default()` e habilita `message_content`.

O início ocorre por `asyncio.gather()` com dois wrappers independentes. Isso permite registrar erro de inicialização de uma personagem sem encerrar automaticamente o wrapper da outra.

No `on_ready` de cada conta são iniciadas tarefas próprias, como status dinâmico e diário. Há um registro de tarefas em `background_tasks` para evitar duplicação de tarefas compartilhadas.

## 17.2. Discord Developer Portal

O projeto lê o conteúdo de mensagens. Portanto, cada aplicação de bot precisa ter a intenção privilegiada Message Content habilitada no Developer Portal e o bot precisa ter permissões de leitura e envio no canal.

Permissões úteis:

- View Channels.
- Read Message History.
- Send Messages.
- Send Messages in Threads, se houver uso de threads.
- Use External/Server Stickers ou permissão adequada de envio de stickers conforme o tipo de sticker e o servidor.

O handler normal de mensagens aceita `discord.TextChannel`; não deve ser assumido suporte integral a todos os tipos de canal/thread sem testar.

## 17.3. FadeHost

As variáveis secretas devem ficar no painel de ambiente da FadeHost. O repositório GitHub deve conter somente código, documentação, testes e SQL sem chaves reais.

Depois de substituir os arquivos:

1. Fazer commit/push.
2. Confirmar que todos os módulos novos foram enviados.
3. Executar redeploy.
4. Conferir logs de inicialização das duas contas.
5. Conferir logs de status, social, promessa, diário, relação e sticker.

---

# 18. LOGS IMPORTANTES

| Prefixo | Significado |
|---|---|
| `[INICIALIZAÇÃO]` | Início e falhas de cliente Discord |
| `Resposta gerada por ...` | Provedor que respondeu |
| `Gemini/Groq/Cloudflare/OpenRouter indisponível` | Falha e motivo da pausa de provedor |
| `[ROTEAMENTO]` | Mensagem direcionada a Rem/Ram e decisão de roteamento |
| `[RELAÇÃO]` | Evento e pontuações internas atualizadas |
| `[SOCIAL]` | Captura ou recuperação de relato social |
| `[PROMESSA]` | Registro, consulta, follow-up ou resolução de promessa |
| `[DIÁRIO]` | Geração, persistência ou erro do diário |
| `[STATUS]` | Alteração de presença no Discord |
| `[STICKER]` | Decisão ou resultado do envio da figurinha |
| `[IRMÃS]` | Conversas públicas/privadas ou intervenções |
| `[ADMIN]` | Uso ou tentativa não autorizada de comando administrativo |

Os logs não devem imprimir tokens, chaves de API ou conteúdo secreto de variáveis de ambiente.

---

# 19. DESEMPENHO E LIMITES DE RECURSOS

O projeto foi pensado para um host pequeno. Medidas utilizadas:

- Histórico de até 60 registros por usuário/personagem.
- Contexto recente limitado.
- Memória pessoal limitada a 1.500 caracteres.
- Consultas sociais com limites de registros.
- Observações do diário limitadas a 40 por personagem na RAM.
- Cooldowns para pings e conversas entre irmãs.
- Status atualizado a cada 30 minutos, não a cada mensagem.
- Follow-up de promessas consultado a cada 15 minutos.
- Classificação relacional local, sem segunda chamada de IA.
- Locks por usuário e limpeza parcial de locks inativos.
- Lock global de provedores para controlar concorrência.

O custo adicional de IA das novas funcionalidades é:

- Humor por horário: zero chamadas adicionais; é uma linha dentro do prompt da geração que já ocorreria.
- Status: zero chamadas de IA; usa `change_presence`.
- Captura e consulta social: zero chamadas adicionais; usa regras locais e consultas Supabase.
- Promessa: zero chamada adicional para detectar, gravar e enviar follow-up; o follow-up é texto determinístico. A promessa vencida pode entrar no prompt de uma conversa normal.
- Diário: uma geração lógica por dia para Rem e uma para Ram. O fallback pode tentar provedores adicionais se o primeiro falhar.
- Relacionamento: classificação local, sem chamada de IA adicional.

---

# 20. DEPENDÊNCIAS

O `requirements.txt` atual contém:

```text
discord.py==2.7.1
groq
google-genai
openai
httpx
supabase
```

Função das dependências:

| Pacote | Uso |
|---|---|
| `discord.py` | Clientes, eventos, mensagens, presença e stickers |
| `groq` | Cliente da API Groq |
| `google-genai` | Cliente da API Gemini |
| `openai` | Cliente OpenAI-compatible usado pelo OpenRouter |
| `httpx` | Chamada HTTP da Cloudflare Workers AI |
| `supabase` | Acesso ao PostgreSQL via Supabase |

Somente `discord.py` está fixado a uma versão no arquivo atual. Para reprodutibilidade máxima, no futuro pode ser útil fixar versões testadas das demais bibliotecas depois de confirmar compatibilidade com Python 3.13 e a FadeHost.

---

# 21. TESTES E LIMITES DA VERIFICAÇÃO

O diretório `tests/` contém testes automatizados para:

- Personalidade e regras de contexto.
- Campos `NULL` de relacionamentos antigos.
- Humor e horários.
- Detecção e acompanhamento de promessas.
- Payload de provedores.
- Classificação de relacionamento.
- Roteamento de chamadas à Ram.
- Limpeza seletiva da memória compartilhada.
- Atribuição e filtragem de memória social.

Comandos locais:

```bash
python -m compileall -q .
python -m pytest -q
python -m unittest discover -s tests -v
```

Na revisão desta documentação, a suíte local registrou **66 testes aprovados** com `python -m pytest -q` e também **66 testes aprovados** com `python -m unittest discover -s tests -v`.

Esses são testes locais, incluindo mocks/simulações. Não provam que as contas reais do Discord, o projeto Supabase de produção ou todas as APIs externas funcionem sem erro. É necessário testar depois do deploy.

---

# 22. RECURSOS PARCIAIS OU AINDA NÃO IMPLEMENTADOS

A existência de uma tabela, helper ou função não significa que o recurso esteja completamente integrado.

| Recurso | Estado na v7 descrita |
|---|---|
| Dois bots independentes no mesmo processo | Implementado |
| Personalidades separadas | Implementado |
| Histórico individual | Implementado |
| Memória pessoal por personagem | Implementado |
| Relacionamento individual | Implementado |
| Fallback dos quatro provedores | Implementado |
| Figurinhas nativas | Implementado |
| Menções espontâneas | Implementado com critérios e cooldowns |
| Conversas entre irmãs | Implementado com limites |
| Recados Rem → Ram | Implementado |
| Recados Ram → Rem | Implementado |
| Memória social atribuída | Ativada no fluxo de respostas; continua heurística e não verifica verdade automaticamente |
| Humor por horário | Implementado sem chamada adicional de IA |
| Status dinâmico | Implementado |
| Acompanhamento de promessas | Implementado após a migração v7 |
| Diário privado por irmã | Implementado após a migração v7 |
| Comando `!admin_relacoes` | Disponível para todos, com DM privado |
| Painel web administrativo | Não implementado |
| Verificação automática de veracidade de relatos sociais | Não implementada |
| Diário de várias entradas ao longo do dia | Não; uma entrada por dia/personagem |
| Reconhecimento de promessas com linguagem arbitrária | Parcial; detector baseado em padrões |
| Exportação/importação de memórias pelo painel | Não implementada |

---

# 23. REGRAS PARA FUTUROS DESENVOLVEDORES

Qualquer pessoa ou IA que continuar o projeto deve respeitar estas regras:

1. Não apagar dados existentes sem autorização explícita.
2. Não recriar tabelas já existentes.
3. Não executar migrações sem explicar o SQL e seus efeitos.
4. Não solicitar os tokens ou as chaves da FadeHost.
5. Não remover o fallback dos quatro provedores.
6. Não misturar as memórias individuais de Rem e Ram.
7. Não transformar roleplay gerado em prova de acontecimentos reais.
8. Não transformar fofoca não verificada em fato.
9. Não compartilhar pensamentos privados entre as irmãs automaticamente.
10. Não criar conversas espontâneas infinitas.
11. Não duplicar tarefas de background.
12. Não remover comandos e sistemas que já funcionam.
13. Preservar a personalidade própria de cada irmã em todos os provedores.
14. Testar sintaxe, imports e testes locais antes de entregar.
15. Distinguir claramente código testado localmente de integração testada em produção.
16. Não fazer deploy ou editar o GitHub em nome do proprietário sem autorização.

---

# 24. OBJETIVO FINAL

Rem e Ram devem parecer duas personagens diferentes convivendo no mesmo servidor:

- Cada uma reconhece os membros com quem já conversou.
- Cada uma mantém sua relação individual com cada pessoa.
- Cada uma demonstra confiança, irritação, carinho ou reserva de maneira coerente.
- As duas lembram promessas e assuntos importantes quando há registro suficiente.
- As duas podem comentar relatos sociais atribuindo a origem e preservando o status de verificação.
- As duas possuem uma rotina ambientada e um diário privado.
- As duas podem iniciar conversas quando há contexto e uma relação receptiva.
- As duas podem trocar recados e conversar entre si.
- Nenhuma deve inventar lembranças ou transformar especulações em fatos.
- A personalidade deve permanecer reconhecível mesmo quando o provedor de IA muda.

A arquitetura técnica deve sustentar as identidades das personagens. Ela não deve transformar Rem e Ram em duas assistentes genéricas, nem sacrificar a continuidade que já construíram com os membros.

**Fim da documentação técnica Rem & Ram AI — v7.**
