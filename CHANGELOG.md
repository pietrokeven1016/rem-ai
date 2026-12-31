# Changelog — Rem & Ram AI

## v16 — romance entre as personagens e os membros

- Novo módulo `romance.py` e nova tabela `romance_state` (`supabase/migracao_v16.sql`,
  que só cria a tabela e não mexe em nenhum dado existente).
- **Interesse romântico** (0-100) de Rem e Ram por cada membro: cresce devagar com
  convivência boa e cai com irritação (um ajuste por dia).
- **/namorar**: a personagem aceita ou recusa por regras locais (interesse, confiança,
  afinidade, irritação, tempo de espera depois de uma recusa ou de um término,
  exclusividade). Sem IA. Se aceitar, grava a situação "Relacionamento" e um marco
  fixado na Continuidade Global.
- **Felicidade no namoro** com balanço diário. Se ficar baixa por dias: ela mostra
  tristeza, depois avisa que precisa conversar, depois o dono recebe uma DM com 24 h
  para impedir, e só então ela termina. Sumiço curto não pesa e o sumiço sozinho nunca
  derruba a felicidade abaixo de um piso (sem culpa por ausência).
- **/terminar** (o membro termina) e **/status_namoro** (só o membro vê; sem números).
- **/admin_romance** (dono): ver, proteger, tirar a proteção, terminar e ajustar interesse.
- **Proteção**: namoro protegido nunca termina sozinho. Para o namoro que já existe
  (ex.: Ram e o dono), use `/admin_romance` com a ação Proteger: isso só cria a linha
  nova do romance, sem alterar nenhuma memória.
- **Regra de ouro**: o romance nunca apaga nem sobrescreve memórias existentes. Se a
  situação "Relacionamento" foi definida pelo dono, a mudança vira registro pendente
  para ele aprovar no painel.
- Variáveis: `ROMANCE_ENABLED` (liga/desliga tudo) e `ROMANCE_AUTO_BREAKUP`
  (desligado = o bot só avisa o dono e nunca termina sozinho).
- Regra fixa de conteúdo no prompt: romance leve, nada sexual ou explícito.
- Testes novos em `tests/test_romance.py`.
- Ideias novas e o que falta em `docs/BACKLOG_IDEIAS.md`.

## v15 — continuidade global com captura automática e painel completo

- Nova captura automática (`world_capture.py`): depois de responder, a personagem
  pode registrar acontecimentos duradouros da conversa. Exige confirmação na
  própria resposta e um trecho literal como evidência; perguntas, brincadeiras,
  hipóteses e fatos do cânone de Re:Zero são descartados.
- Registros têm origem (`admin` ou `auto`) e status (`active` ou `pending`). Uma
  situação definida pelo administrador nunca é sobrescrita pela captura: a
  mudança vira um registro pendente. `WORLD_AUTO_APPROVAL=1` exige aprovação para tudo.
- Painel `/painel > Continuidade global`: ver, editar texto, mudar audiência,
  fixar/soltar marcos, aprovar/rejeitar pendentes e remover; detalhes mostram a
  evidência de cada registro automático.
- Marcos fixados (`pinned`): namoros, términos, noivados, casamentos e grandes
  mudanças voltam sempre ao prompt, mesmo antigos. Acontecimentos em que o
  membro que está conversando participou também voltam.
- Privacidade: DMs, canais invisíveis ao @everyone e segredos ficam com audiência
  `self`. A audiência padrão das capturas em canais públicos segue a personagem
  (irmãs para Rem/Ram, só ela para a Echidna) e pode ser alterada com `WORLD_AUTO_AUDIENCE`.
- Quando um membro limpa a própria memória, o que a captura registrou sobre ele é
  apagado (o que o administrador cadastrou é preservado).
- Repetições são evitadas por impressão digital do fato e por comparação com a
  situação atual; há intervalo mínimo entre análises (`WORLD_CAPTURE_COOLDOWN`).
- O bloco de continuidade tem teto de tamanho no prompt (3.800 caracteres).
- Adicionados `supabase/migracao_v15.sql` e `supabase/remover_tabelas_world_antigas.sql`;
  `schema.sql` e `verificar_banco.sql` passam a incluir `world_state` e `world_events`.

## v14 — memória de continuidade global

- Adicionado `world_continuity.py` e as tabelas `world_state` e `world_events`.
- Situação atual por personagem e histórico permanente; Rem, Ram e Echidna
  consultam o que lhes é visível pela audiência (`self`, `sisters`, `all`).
- Iniciativa própria: acontecimentos novos podem ser comentados espontaneamente.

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
