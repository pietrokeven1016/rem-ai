# Changelog — Rem & Ram AI

## v7 — convivência e continuidade

- Adicionado humor por horário/dia por meio de `presence_mood.py`, sem chamada extra de IA.
- Adicionado status dinâmico independente para Rem e Ram.
- Ativada a captura/consulta de memória social com atribuição de fonte e status de não verificado.
- Adicionado rastreamento de promessas por personagem e membro.
- Adicionados follow-ups determinísticos de promessas e comando de consulta por personagem.
- Adicionados diários privados separados por personagem, uma entrada diária cada.
- Adicionados recados bidirecionais Rem → Ram e Ram → Rem.
- Adicionado comando administrativo `!admin_relacoes`, com entrega de dados por DM.
- Adicionada variável `CHANNEL_NAME`, padrão `sala-da-rem`.
- Adicionadas variáveis `TIMEZONE`, `DIARY_HOUR` e `ADMIN_USER_IDS`.
- Separados handlers de cada conta, provedores, stickers, comandos, espontaneidade e memória comum em módulos próprios.
- Corrigido roteamento de saudações e vocativos dirigidos à Ram.
- Melhorada a resolução de promessas para evitar concluir assuntos diferentes por engano.
- Adicionada migração SQL aditiva para promessas e diários; nenhum dado antigo é apagado.

## v6 — relacionamento individual

- Perfis individuais de Rem e Ram por usuário.
- Classificação local de gentileza, provocação, insulto e desculpas.
- Reações diferentes para relações próximas, neutras, desgastadas e hostis.
- Fallback de quatro provedores preservado.
- Cooldowns de figurinhas independentes.

## v5 e anteriores

- Histórico e memórias individuais.
- Conversas entre irmãs.
- Sistema de recados.
- Menções espontâneas.
- Figurinhas nativas.
- Organização inicial das personalidades.

## Ajuste de permissões
- `!admin_relacoes` agora pode ser utilizado por qualquer membro do servidor, sem exigir permissão de administrador ou `ADMIN_USER_IDS`.
- O relatório continua sendo enviado por mensagem direta ao solicitante, sem publicar pontuações no canal.


## Atualização — Controle privado de relacionamentos

- Adicionado `!admin_relacoes ajustar` para modificar confiança, afinidade e irritação de Rem ou Ram.
- Alterações autorizadas exclusivamente para o ID Discord `928304614594449459`.
- Suporte a qualquer membro por menção/ID e ao próprio administrador usando `eu`.
- Ajustes incrementais positivos/negativos; persistência usa as funções existentes do Supabase e respeita o intervalo 0–100.
- A personalidade de cada personagem continua lendo seu próprio relacionamento, então Rem e Ram podem reagir de formas diferentes à mesma pessoa.
- Adicionados testes automatizados para autorização, ajuste individual, ajuste próprio e limites.

## Painel administrativo de memórias

- Adicionado o comando slash `/painel` na conta Discord da Rem, com autorização exclusiva para `928304614594449459`.
- Criado painel privado com seleção de personagem (Rem/Ram), seleção do usuário-alvo, cadastro, consulta, edição e exclusão de lembranças.
- Memórias administrativas persistidas em `sisters_shared_memory`, com chaves isoladas por personagem e usuário, sem nova migração.
- O contexto de cada personagem carrega somente as lembranças administrativas vinculadas ao usuário com quem ela está falando e as trata como acontecimentos já vividos na continuidade do roleplay.
- Mantida também a forma de texto `/painel` como alternativa ao slash command oficial.

## Manutenção de repositório — dezembro/2026

Nenhuma mudança de comportamento das personagens, exceto as duas de permissão
listadas no fim.

### Esquema do banco versionado

- Criado `supabase/schema.sql`: esquema completo do Supabase (12 tabelas, view
  `user_relationships_visualizacao`, triggers de `updated_at`, RLS e revogação
  de `anon`/`authenticated`).
- Criado `supabase/migracao_v7.sql`: migração aditiva e idempotente. Cria
  `character_promises`, `rem_private_diary` e `ram_private_diary`, garante as
  colunas `display_name`, `interaction_count`, `last_interaction_at`,
  `last_rem_ping_at`, `rem_ping_opt_out`, `last_ram_ping_at` e
  `ram_ping_opt_out` nos relacionamentos, e adiciona as restrições 0–100.
- Criado `supabase/seguranca_opcional.sql` (antes citado na documentação como
  `supabase_security_hardening_optional.sql`, que não existia).
- Os três arquivos SQL citados no README não existiam no repositório; os nomes
  na documentação foram atualizados para os caminhos reais.

### Dependências e ambiente

- `requirements.txt` com versões fixas (antes só `discord.py` tinha versão).
- Adicionado `tzdata`: sem ele, `ZoneInfo("America/Sao_Paulo")` falha no Windows
  e em contêineres mínimos, e 11 testes quebravam.
- Adicionado `.env.example` com todas as variáveis lidas pelo código.
- Adicionado `.gitignore`.

### Testes

- Testes movidos para `tests/` (o README mandava rodar
  `unittest discover -s tests`, mas a pasta não existia).
- Adicionado `tests/conftest.py`, que põe a raiz no `sys.path`.
- `test_voice_guidance.py` foi reescrito: lia `build_turn_voice_guidance` de
  `main.py`, onde a função não existe (é importada de `character_voice`), e por
  isso o arquivo inteiro falhava na coleta. As asserções também dependiam de
  frases que já não existem no prompt.
- Novos testes para permissão da consulta de relacionamentos e para
  `ADMIN_USER_IDS`.
- Suíte atual: **91 testes aprovados**.

### Permissões

- `ADMIN_USER_IDS` (variável de ambiente, IDs separados por vírgula) passa a
  definir quem são os administradores. Antes o ID estava fixo em `commands.py`.
  Se a variável não existir, vale o proprietário original.
- `!admin_relacoes` (consulta) agora é restrito à administração. Antes qualquer
  membro podia ler confiança, afinidade e irritação de qualquer outra pessoa
  por DM, sem consentimento.

### Limpeza

- Removidos do repositório: `CACHEDIR.TAG`, `download`, `lastfailed`,
  `nodeids` (artefatos de pytest/ferramentas) e `README (1).md` (duplicata
  desatualizada).
- Documentos de auditoria e diagnóstico movidos para `docs/`.

## Remoção de código morto

- Removidas `get_shared_rem_memory` e `save_shared_rem_memory` de `memory.py`:
  nenhuma tinha chamador no projeto.
- Removida a tabela `rem_shared_memory` do `schema.sql`, do
  `seguranca_opcional.sql` e da documentação. A memória compartilhada em uso é
  `sisters_shared_memory`.
- Removido o parâmetro `extra_clear_tables` de `CharacterMemory`, que existia
  só para limpar essa tabela no `clear_user_data`.
- Criado `supabase/remover_rem_shared_memory.sql` para quem quiser apagar a
  tabela no banco de produção (opcional e sem rollback; o script explica como
  conferir o conteúdo antes).
