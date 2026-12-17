# Migração Supabase — Rem & Ram AI v7

## É obrigatória?

Sim, antes de ativar os recursos novos da v7 de promessas e diários. O arquivo `supabase/migracao_v7.sql` é aditivo e não apaga as dez tabelas antigas.

O esquema completo, para um projeto novo, está em `supabase/schema.sql`.

## O que cria

1. `character_promises` — promessas por personagem/usuário, prazo, status e timestamps.
2. `rem_private_diary` — uma entrada privada por data da Rem.
3. `ram_private_diary` — uma entrada privada por data da Ram.

Também cria índices para as consultas de promessas e adiciona quatro restrições `NOT VALID` à `ram_user_relationships` para manter confiança, afinidade e irritação entre 0–100 e interação não negativa. `NOT VALID` evita a verificação retroativa de todas as linhas antigas no momento da migração, mas as novas operações passam a obedecer às restrições.

## O que não faz

- Não apaga tabelas antigas.
- Não limpa históricos.
- Não apaga memórias pessoais.
- Não apaga relacionamentos.
- Não substitui as chaves do projeto.

## Como executar

1. Abra o projeto correto no Supabase.
2. Entre em SQL Editor.
3. Crie uma nova query.
4. Cole o conteúdo de `supabase/migracao_v7.sql`.
5. Execute uma vez.
6. Se o SQL concluir sem erro, faça o deploy da aplicação v7.

O script usa `IF NOT EXISTS` e verifica o nome das constraints para tolerar execução repetida em condições normais. Ainda assim, faça backup antes de alterações de banco.

## Segurança das tabelas novas

A migração habilita RLS em todas as três tabelas novas, revoga acesso de `anon` e `authenticated`, e concede operações à `service_role`. O backend deve usar a chave privada configurada em `SUPABASE_SECRET_KEY` e essa credencial deve ter as permissões esperadas de backend.

## Endurecimento opcional de tabelas antigas

O arquivo `supabase/seguranca_opcional.sql` revoga privilégios `anon`/`authenticated` nas tabelas privadas antigas e na view `user_relationships_visualizacao`.

**Não execute automaticamente.** Antes, confirme que nenhum site, painel ou integração sua utiliza a chave anon para ler essas tabelas/view. O bot não precisa dessas permissões públicas, mas outro aplicativo seu pode depender delas.

A view antiga foi observada com RLS desabilitado e privilégios para `anon` e `authenticated`. Revogar esses privilégios reduz o risco de exposição por API REST, mas pode afetar clientes front-end que usam esse acesso.
