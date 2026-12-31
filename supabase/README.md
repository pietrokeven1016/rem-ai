# Esquema do Supabase — Rem & Ram AI

O esquema do banco agora está versionado aqui. Antes, o README mandava executar
`supabase_migration_v7.sql`, mas nenhum `.sql` existia no repositório.

| Arquivo | Quando usar |
|---|---|
| `schema.sql` | Projeto **novo**, do zero. Cria as 12 tabelas, a view, os triggers e as políticas de segurança. |
| `migracao_v7.sql` | Projeto **já existente**. Aditivo: cria as tabelas de promessas e diários, garante as colunas novas e adiciona as restrições de intervalo. Não apaga nada. |
| `seguranca_opcional.sql` | Opcional, para bancos antigos. Revoga o acesso de `anon`/`authenticated` a tudo. Leia o aviso dentro do arquivo antes. |
| `remover_rem_shared_memory.sql` | Opcional. Apaga a tabela `rem_shared_memory`, que o código não usa mais. Confira o conteúdo antes: não tem rollback. |
| `migracao_v16.sql` | Cria a tabela-base de relacionamentos românticos entre Rem/Ram e membros. |
| `migracao_v17.sql` | Depois da v16: acrescenta preferências/estado narrativo e cria a tabela isolada de memórias românticas. |

Todos são idempotentes: podem ser executados mais de uma vez sem erro.

## Como executar

1. Abra o projeto no [Supabase](https://supabase.com/dashboard) → **SQL Editor**.
2. Cole o conteúdo do arquivo indicado e clique em **Run**.
3. Confira no **Table Editor** se as tabelas esperadas aparecem.

## Tabelas do projeto

| Tabela | Personagem | Conteúdo |
|---|---|---|
| `conversation_history` | Rem | Histórico curto (máx. 60 registros por usuário) |
| `user_memory` | Rem | Resumo de longo prazo por usuário |
| `user_relationships` | Rem | Confiança, afinidade, irritação, pings |
| `rem_private_diary` | Rem | Diário privado (1 entrada por dia) |
| `social_memory` | Rem | Relatos sociais atribuídos (não verificados) |
| `ram_conversation_history` | Ram | Histórico curto |
| `ram_user_memory` | Ram | Resumo de longo prazo |
| `ram_user_relationships` | Ram | Confiança, afinidade, irritação, pings |
| `ram_social_memory` | Ram | Relatos sociais atribuídos |
| `ram_private_diary` | Ram | Diário privado |
| `sisters_shared_memory` | Ambas | Recados entre irmãs, episódios verificados e lembranças do `/painel` |
| `character_promises` | Ambas | Promessas, com prazo e status |

Mais a view `user_relationships_visualizacao` (só leitura, para olhar no painel do Supabase; o código não a usa).

## Segurança

- O bot usa a chave **`service_role`**, que ignora RLS. É o único jeito de ler dados de todos os membros.
- Por isso **a chave `service_role` nunca pode ir para o GitHub nem para o navegador**. Ela fica só na variável `SUPABASE_SECRET_KEY` do host.
- Todas as tabelas têm RLS ligada e **nenhuma policy** para `anon`/`authenticated`: com a chave pública, ninguém lê nada.
- A view usa `security_invoker = true` para não servir de atalho em volta da RLS.

## Conferir o esquema real

Se quiser comparar o banco de produção com estes arquivos:

```sql
select table_name, column_name, data_type
from information_schema.columns
where table_schema = 'public'
order by table_name, ordinal_position;
```

## Mudanças futuras

Toda alteração de banco entra como um arquivo novo nesta pasta (`migracao_v8.sql`, etc.) e um commit. Nunca altere `schema.sql` sem refletir a mudança numa migração — o `schema.sql` descreve o estado atual, a migração descreve o caminho.


---

## v8 — convivência, memória emocional e assuntos em andamento

Rode **depois** da v7, no SQL Editor:

```
supabase/migracao_v8.sql
```

Ela é aditiva e idempotente. O que entra:

| Tabela / coluna | Para quê |
|---|---|
| `conversation_history.channel_id` e `.author_name` | a personagem saber **quem** falou e em qual canal, tratando duas pessoas na mesma conversa como duas pessoas |
| `ram_conversation_history.channel_id` e `.author_name` | o mesmo para a Ram |
| `emotional_memories` | momentos marcantes (desculpa, ofensa, afeto, vulnerabilidade) que não decaem |
| `lasting_consequences` | o que mudou de forma permanente no jeito de tratar alguém |
| `open_threads` | assuntos que ficaram pela metade e podem ser retomados |
| `social_memory.verified_by` / `.verified_at` | quem verificou um relato e quando |
| `verification_status` aceitando `confirmado` / `desmentido` | verificação de relatos |

### Depois da migração

1. Rode o backup antes, se quiser segurança: `python scripts/backup_supabase.py`.
2. Redeploy no FadeHost para o código novo entrar no ar.

### Comandos novos

```
!verificar_relato                 lista os relatos recentes com o id de cada um
!verificar_relato 12 confirmar    marca o relato 12 como confirmado
!verificar_relato 12 desmentir    marca o relato 12 como desmentido
!verificar_relato 12 resetar      volta para "não verificado"
```

Só a administração (definida em `ADMIN_USER_IDS`) pode usar.

### Backup e restauração

```
python scripts/backup_supabase.py                          # grava em backups/
python scripts/restore_supabase.py backups/arquivo.json --dry-run
python scripts/restore_supabase.py backups/arquivo.json --yes
```

O backup só lê. A restauração não grava nada sem `--yes`.
Os arquivos de backup contêm dados privados dos membros: a pasta `backups/` está no `.gitignore`.


---

## Rodada de melhorias (após a v8)

Não há SQL novo obrigatório além do `migracao_v8.sql`: tudo desta rodada
usa as tabelas da v8. A única adição é `channel_members`, já incluída no
`migracao_v8.sql` — se você rodou o arquivo antes de a tabela entrar nele,
rode o arquivo de novo (é idempotente).

Conferência:

```sql
select table_name from information_schema.tables
where table_schema = 'public'
  and table_name in ('emotional_memories', 'lasting_consequences',
                     'open_threads', 'channel_members')
order by table_name;
```

Devem aparecer as 4 tabelas.

### O que mudou no comportamento

| Melhoria | Efeito |
|---|---|
| Consequência automática | quando a relação piora de faixa (friendly → strained → hostile), nasce uma frase permanente |
| Encerrar assuntos | "já resolvi" fecha os assuntos abertos; 14 dias sem toque expira o resto |
| Irritação decai | 1 ponto por dia sem interação negativa, no máximo 10 por vez |
| Ausência | a personagem reconhece quem ficou mais de 7 dias sem falar |
| Memória de grupo | sabe quem costuma conversar em cada canal |
| Memória por relevância | recupera trechos antigos do mesmo assunto por palavra-chave |
| Variação | detecta bordão repetido e pede estrutura diferente |
| Temperatura | 0,55 em pergunta factual, 0,88 em conversa afetiva |
| Cache | contexto reaproveitado por 75 s, invalidado quando algo é gravado |
| Teto de prompt | corta blocos menos importantes acima de 14 mil caracteres |
| Fila por canal | duas pessoas no mesmo canal não geram respostas simultâneas |

### Comandos novos

```
!perfil @membro        relacionamento, marcas emocionais, consequências e assuntos
```

Só administração.

## Migração v14/v15 — Memória de Continuidade Global

Rode `migracao_v15.sql` no SQL Editor, depois da v13. É aditiva e idempotente e
serve nos dois casos: se você já tinha rodado a `migracao_v14.sql`, ela só
acrescenta colunas; se nunca rodou, ela cria as tabelas sozinha.

Tabelas: `world_state` (situações atuais da personagem) e `world_events`
(histórico permanente, com origem automática ou manual, status pendente/ativo,
marcos fixados e o trecho que comprova cada fato).

```sql
select table_name, column_name from information_schema.columns
where table_schema = 'public'
  and table_name in ('world_state', 'world_events')
  and column_name in ('source', 'status', 'pinned', 'fingerprint')
order by table_name, column_name;
```

Devem aparecer 5 linhas. Sem a v15 o bot continua funcionando normalmente: a
continuidade global fica vazia e a captura automática avisa no log e não grava.

Se você rodou a "v14" da outra versão do projeto (tabelas
`character_world_events` e `character_world_state`), o bot atual não lê essas
tabelas. Confira o conteúdo e, se quiser, apague com
`remover_tabelas_world_antigas.sql`.

## Romance e memória do casal

Para bancos já existentes, execute `migracao_v16.sql` e depois `migracao_v17.sql`. A v17 preserva as linhas atuais de `romance_state` e cria `romance_memories`, separada das memórias gerais. A limpeza individual de memória também apaga os dados românticos da personagem correspondente.


## Migração v20 — relacionamento avançado

Execute `migracao_v20_relacionamento_avancado.sql` no SQL Editor para adicionar os eixos respeito, intimidade e admiração às quatro personagens e permitir os novos tipos de memórias emocionais. A migração é aditiva; não apaga os dados existentes.


## Migração v21 — observação passiva da Rem

Execute `migracao_v21_observacao_passiva.sql` em projetos existentes antes do deploy da memória passiva. A migração cria somente a tabela nova `observed_conversations`, com índices e acesso para `service_role`. Ela não apaga, limpa, migra ou reescreve `conversation_history`, `user_memory`, memórias emocionais, consequências ou relacionamentos. Os registros observados são armazenados separadamente e sem política de expiração automática.
