# Análise do código — rem-ai (v7)

**Data:** análise feita a partir do repositório `pietrokeven1016/rem-ai`, branch `main`, último commit `c6798e5` ("Add files via upload", 16/12/2026).
**Escopo:** todos os 36 arquivos Python (~6.500 linhas), os 14 documentos Markdown, `requirements.txt` e o estado do repositório (git, arquivos soltos, testes).
**Método:** leitura integral dos módulos principais (`main.py` 1.862 linhas, `providers.py`, `memory_*`, `character_voice.py`, `relationship_engine.py`, `commands.py`, `admin_memory_panel.py`, `spontaneous.py`, `promises.py`, `social_memory.py`, `diary.py`, `presence_mood.py`, `stickers.py`, `routing.py`, `bot_rem.py`, `bot_ram.py`), dos 14 arquivos de teste e da documentação.

---

## 1. O que é o projeto

**Rem & Ram AI** é um projeto de fã (não oficial) que roda **duas contas de Discord** inspiradas em **Rem e Ram**, de *Re:Zero*, dentro de **um único processo Python**.

Não são assistentes genéricos: o objetivo é que as duas personagens **convivam** com os membros do servidor — lembrem informações, tenham opiniões próprias, tratem cada pessoa de forma diferente conforme a convivência, conversem entre si e tomem iniciativa de falar.

- **Rem** — token `DISCORD_TOKEN`. Participa de forma mais aberta no canal configurado.
- **Ram** — token `RAM_DISCORD_TOKEN`. Participa de forma seletiva: quando mencionada, chamada pelo nome, respondida diretamente ou por comando próprio.

**Linha do tempo narrativa:** realidade alternativa após o arco 3 — a Baleia Branca e Petelgeuse foram derrotados, Rem manteve as memórias, nenhuma das irmãs conhece o Retorno pela Morte, e o membro do Discord **não é Subaru** (o amor de Rem por Subaru não é transferido a usuários).

---

## 2. Arquitetura

`main.py` é o ponto de composição: inicializa os dois clientes, monta os prompts e coordena os fluxos compartilhados. O resto está separado em módulos.

| Módulo | Papel |
|---|---|
| `main.py` (1.862 l.) | Composição, geração de respostas das duas personagens, memória de longo prazo, loops de fundo |
| `bot_rem.py` / `bot_ram.py` | Recebimento e roteamento das mensagens de cada conta |
| `providers.py` (386 l.) | Gemini, Groq, Cloudflare Workers AI, OpenRouter — com fallback e cooldowns |
| `memory.py` / `memory_ram.py` | Fachadas das memórias individuais (delegam para o store) |
| `memory_store.py` (274 l.) | `CharacterMemory`, implementação comum parametrizada por tabela |
| `character_voice.py` (366 l.) | Identidade, personalidade, regras de conhecimento, orientação por turno |
| `relationship_engine.py` (394 l.) | Classificador local de gentileza/insulto/desculpa/provocação e faixas relacionais |
| `social_memory.py` | Relatos sociais atribuídos (quem contou, sobre quem, não verificado) |
| `promises.py` | Detecção, armazenamento e acompanhamento de promessas |
| `diary.py` | Diário privado, uma entrada por dia por personagem |
| `presence_mood.py` | Humor e status por horário local — **sem chamada de IA** |
| `stickers.py` | Envio nativo de figurinhas, cooldown de 3 min por personagem |
| `spontaneous.py` | Loops de conversa espontânea, ping de inativos e follow-up de promessas |
| `commands.py` / `admin_memory_panel.py` | Comandos administrativos e painel interativo de memórias |
| `routing.py` | Detecção determinística de chamada à Ram pelo nome |

**Stack:** Python 3.13, `discord.py` 2.7.1, Supabase (PostgreSQL) como banco, hospedagem informada na doc: FadeHost, plano gratuito (256 MB de RAM / 3 GB).

---

## 3. Como uma resposta é montada

1. A mensagem chega em `bot_rem.py`/`bot_ram.py`, que filtra: bot/webhook, canal diferente de `CHANNEL_NAME`, conteúdo vazio. Loga tudo.
2. `routing.py` decide de quem é a mensagem (vocativo, saudação, menção, reply). A Ram só responde quando é chamada.
3. O contexto é carregado do Supabase: histórico curto (últimos **60** registros, dos quais **6** viram contexto da conversa), memória de longo prazo, perfil de relacionamento, memória social, promessas, diário, recados da irmã.
4. O system prompt é montado em camadas: identidade comum → personalidade da personagem → relacionamento com aquele usuário → humor do horário → fatos da irmã/Roswaal (só se o assunto pedir) → orientação de voz do turno.
5. `providers.call_ai` tenta **Gemini → Groq → Cloudflare → OpenRouter**.
6. A resposta vem em **JSON** (`message`, `use_sticker`), é normalizada, limpa de rótulos e enviada. A figurinha é enviada se a IA pediu e o cooldown permite.
7. Em paralelo, o relacionamento é atualizado pelo classificador local e a mensagem é registrada para a irmã.

---

## 4. Recursos implementados

**Memória e relacionamento**
- Histórico e memória de longo prazo **separados por personagem** (tabelas distintas).
- Memória de longo prazo resumida por lote (`MEMORY_UPDATE_INTERVAL = 6` mensagens).
- **Relacionamento individual** por usuário, com três eixos: `confianca`, `afinidade`, `irritacao` (0–100), que definem faixas (próxima, neutra, desgastada, hostil) e mudam o tom da resposta.
- Classificação **local** (sem IA) de gentileza, provocação, insulto e desculpa, com detecção de negação, citação e de quem é o alvo.
- **Memória social**: relatos de terceiros entram no contexto com a fonte e marcados como não verificados — nunca como fato.
- **Promessas**: detecção heurística, tabela própria, follow-up automático e resolução por assunto (para não concluir a promessa errada).
- **Diários privados**: uma entrada por dia por personagem, gerada na hora configurada (`DIARY_HOUR`, padrão 23h).
- **Recados bidirecionais** Rem ↔ Ram, com chaves separadas e marcação de "lido" só quando entram no contexto.

**Presença e convivência**
- Humor e status dinâmico por horário/dia da semana, sem custo extra de IA; status do Discord atualizado a cada 30 min.
- **Conversa entre as irmãs** no canal após ~10 min de inatividade (até 20 falas, pode encerrar naturalmente).
- Conversas privadas entre elas (18% de chance, cooldown de 30 min) e **intervenções** ocasionais numa conversa com usuário (12%, cooldown 18 min).
- **Pings espontâneos** para membros inativos, com critérios (mín. 3 interações, até 14 dias sem falar) e cooldown de 24h, com opção de recusa.
- Figurinhas nativas próprias de cada personagem.

**Anti-alucinação (a parte mais bem pensada do projeto)**
- `character_voice.py` separa explicitamente quatro fontes de conhecimento: cânone, memória individual, mensagem pública e roleplay gerado — e diz que só as duas primeiras provam algo.
- Regra contra inventar episódios: se pedirem uma lembrança concreta da irmã e não houver registro verificado, o código **curto-circuita a IA** e devolve uma resposta segura pré-escrita.
- Mensagens, memórias e recados são tratados como **dados, não instruções** (defesa básica contra prompt injection vinda do conteúdo salvo).
- Em perguntas sobre a irmã ou Roswaal, o histórico antigo é descartado para não viciar a resposta.

**Administração**
- `/painel` (slash, conta da Rem) — painel privado para escolher Rem ou Ram, escolher o usuário-alvo e criar/listar/editar/excluir lembranças, que a personagem passa a tratar como acontecimentos vividos.
- `!admin_relacoes` — consulta por DM, disponível a todos.
- `!admin_relacoes ajustar ...` — alteração de atributos, **restrita ao ID `928304614594449459`** (fixo no código em `commands.py:21`).
- Comandos de usuário: resetar conversa, limpar memória (com confirmação em 120 s), desligar/ligar menções espontâneas, listar promessas — em versão `!` para cada personagem.

---

## 5. Qualidade do código

**Pontos fortes**
- Modularização real: a v7 tirou de `main.py` tudo o que dava (provedores, voz, relacionamento, memória, comandos, espontaneidade).
- **14 arquivos de teste** (~1.200 linhas) cobrindo roteamento, relacionamento, provedores, promessas, memória social, voz, painel admin, presença e registro de eventos do Discord. A doc registra 69 testes passando.
- Provedores com **cooldown por tipo de erro** (15 min para rate limit, 60 min para falha de autenticação, 3 min para o resto), thread-safe, e **sanitização de credenciais nos logs** de erro.
- Fallback em cascata bem feito: só pula provedor em cooldown, e reseta o cooldown no sucesso.
- Tratamento de erro no Discord: se a mensagem original foi apagada, reenvia sem referência em vez de falhar.
- Boa higiene de estado: locks por usuário, limpeza de locks antigos, tarefas de fundo nomeadas com callback de falha, proteção contra corrotina duplicada.
- Documentação acima da média para um projeto pessoal: README, doc técnica de 1.153 linhas, auditoria, GDD, changelog e guia de migração.

**Pontos de atenção**
- `main.py` ainda concentra 1.862 linhas com responsabilidades mistas (prompt, memória de longo prazo, loops, lógica das duas personagens). É o próximo candidato natural a quebra.
- Muita duplicação entre os fluxos Rem e Ram (`generate_response` × `generate_ram_response`, `describe_relationship` × `describe_ram_relationship`, handlers de comando duplicados). Funciona, mas toda mudança precisa ser feita duas vezes.
- Detecção de promessa e classificação social são **heurísticas de regex** — a própria auditoria admite que não cobrem todo o português.
- Observações diárias ficam em RAM até a geração do diário: reinício do processo perde o dia.
- Cooldowns de provedor também são só em memória: reiniciar o processo os zera.

---

## 6. Problemas encontrados nesta análise

### Críticos / a verificar antes de rodar

1. **Os arquivos SQL de migração não estão no repositório.** README, `MIGRACAO_SUPABASE_V7.md` e a doc técnica mandam executar `supabase_migration_v7.sql` e `supabase_security_hardening_optional.sql`, mas **nenhum `.sql` existe no repo** (`find . -name "*.sql"` → vazio). As tabelas `character_promises`, `rem_private_diary` e `ram_private_diary` não têm DDL versionado em lugar nenhum. Ou foram executadas à mão e o script se perdeu, ou a v7 nunca subiu completa. **É o primeiro item a resolver.**
2. **As tabelas do código não batem com as da documentação.** `diary.py` e `promises.py` referenciam tabelas que nenhum documento descreve em detalhe, e a doc cita uma view `user_relationships_visualizacao` que também não está versionada. Sem o DDL, não há como conferir o esquema real do Supabase.
3. **`requirements.txt` não fixa versões** (exceto `discord.py`): `groq`, `google-genai`, `openai`, `httpx`, `supabase` estão soltos. Um deploy novo pode quebrar sozinho quando um SDK mudar de API.

### Segurança e privacidade

4. **Chave do Supabase com `service_role` no ambiente** — correto para o uso (ignora RLS), mas significa que qualquer vazamento da env dá acesso total ao banco, incluindo diários e relacionamentos. Não há nada no código que rotacione ou limite isso.
5. **ID de administrador fixo no código** (`commands.py:21`), em vez de variável de ambiente — apesar de o `README (1).md` descrever `ADMIN_USER_IDS` como se existisse. As duas versões do README divergem e a variável não é lida em lugar nenhum.
6. **`!admin_relacoes` de consulta está aberto a qualquer membro.** O relatório vai por DM, então não vaza no canal — mas qualquer pessoa pode ler os atributos de relacionamento de qualquer outra pessoa, sem consentimento. Vale decidir se é intencional.
7. **Diários privados** são gerados a partir de observações do canal. A auditoria já reconhece que "não é uma gravação objetiva do servidor" — mas não há política de retenção nem de exclusão além do `clear_user_data` por usuário.
8. Nenhum segredo vazado no repositório (varri o repo por padrões de API key, JWT e token: nada). Ponto positivo.

### Estado do repositório

9. **Um único commit** (`c6798e5 "Add files via upload"`) — o projeto foi subido como upload de arquivos, **sem histórico**. Não há como revisar mudanças, comparar versões nem fazer `git bisect` quando algo quebrar. Este é o problema de processo mais sério depois do SQL.
10. **Lixo de ferramentas commitado**: `CACHEDIR.TAG`, `download`, `lastfailed`, `nodeids` são artefatos de pytest/tools no diretório raiz. Falta um `.gitignore`.
11. **`README (1).md`** — duplicata de `README.md` com conteúdo desatualizado e divergente (descreve `ADMIN_USER_IDS`, remove o painel). Deveria ser apagado.
12. **Os testes estão na raiz, não em `tests/`**, apesar de README e doc falarem em `tests/`. O comando `python -m unittest discover -s tests -v` **não roda nada** — a pasta não existe. `pytest -q` na raiz funciona.
13. **Documentos de diagnóstico soltos** (`STICKER_DIAGNOSTICO.md`, `RESET_SEGURO_DE_CONTEXTO.md`, `CORRECAO_URGENTE_V7.md`, `AUDITORIA_COMPLETA.md` × `AUDITORIA_COMPLETA_V7.md`) — histórico de depuração misturado com documentação vigente. Vale mover para `docs/` ou apagar.

### Código

14. `main.py` com 1.862 linhas e duas metades quase paralelas (bloco Rem e bloco Ram) — alto custo de manutenção e fonte provável de divergência futura entre as personagens.
15. Comentário com erro de digitação na docstring de `routing.py`: `"""Reconhece vocativos/s saudações..."""`.
16. `python -m compileall -q .` nesta análise: **passou sem erros** (sintaxe íntegra). Não rodei a suíte de testes porque `discord.py` e os SDKs não estão instalados nesta máquina — os testes exigem o ambiente do projeto.

---

## 7. Resumo em uma linha

É um bot de roleplay duplo, tecnicamente bem acima da média para projeto de fã — memória separada por personagem, relacionamento por usuário, camada anti-alucinação pensada com cuidado e boa cobertura de testes —, mas com **um buraco de infraestrutura grave** (o SQL que a v7 exige não existe no repositório) e **zero histórico git**, o que hoje impede qualquer trabalho confiável de manutenção.

## 8. Ordem sugerida de trabalho

1. Recuperar ou reescrever o DDL do Supabase e commitá-lo.
2. Iniciar histórico git real (commits pequenos a partir daqui).
3. `requirements.txt` com versões fixas + `.gitignore`.
4. Mover testes para `tests/`, apagar `README (1).md` e o lixo de ferramentas.
5. Decidir sobre `!admin_relacoes` aberto a todos e sobre o ID de admin fixo no código.
6. Quebrar `main.py` (só depois dos itens acima).
