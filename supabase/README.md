# Esquema do Supabase — Rem & Ram AI

O esquema do banco agora está versionado aqui. Antes, o README mandava executar
`supabase_migration_v7.sql`, mas nenhum `.sql` existia no repositório.

| Arquivo | Quando usar |
|---|---|
| `schema.sql` | Projeto **novo**, do zero. Cria as 12 tabelas, a view, os triggers e as políticas de segurança. |
| `migracao_v7.sql` | Projeto **já existente**. Aditivo: cria as tabelas de promessas e diários, garante as colunas novas e adiciona as restrições de intervalo. Não apaga nada. |
| `seguranca_opcional.sql` | Opcional, para bancos antigos. Revoga o acesso de `anon`/`authenticated` a tudo. Leia o aviso dentro do arquivo antes. |
| `remover_rem_shared_memory.sql` | Opcional. Apaga a tabela `rem_shared_memory`, que o código não usa mais. Confira o conteúdo antes: não tem rollback. |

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
