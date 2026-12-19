-- Verificação do banco do bot — só leitura, não altera nada.
-- Cole no SQL Editor do Supabase e confira cada bloco.

-- =========================================================
-- 1. TABELAS: quais existem, quais faltam
-- =========================================================
with esperadas(nome) as (
    values
        -- v8
        ('emotional_memories'), ('lasting_consequences'), ('open_threads'),
        ('channel_members'),
        -- v14/v15
        ('world_state'), ('world_events'),
        -- v9
        ('gifts'), ('command_cooldowns'),
        -- base do bot
        ('user_relationships'), ('ram_user_relationships'),
        ('conversation_history'), ('ram_conversation_history'),
        ('user_memories'), ('ram_user_memories'),
        ('social_memory'), ('ram_social_memory'),
        ('sisters_shared_memory'),
        ('rem_private_diary'), ('ram_private_diary')
)
select
    e.nome as tabela,
    case when t.table_name is null then 'FALTANDO' else 'ok' end as situacao
from esperadas e
left join information_schema.tables t
       on t.table_schema = 'public' and t.table_name = e.nome
order by (t.table_name is null) desc, e.nome;

-- =========================================================
-- 2. COLUNAS DE ANIVERSÁRIO (v9)
-- =========================================================
select table_name, column_name
from information_schema.columns
where table_schema = 'public'
  and column_name in ('birthday_month', 'birthday_day')
order by table_name, column_name;

-- Esperado: 4 linhas (2 em user_relationships, 2 em ram_user_relationships).
-- Se vier vazio, rode supabase/migracao_v9.sql de novo.

-- =========================================================
-- 3. COLUNAS DA v8
-- =========================================================
select table_name, column_name
from information_schema.columns
where table_schema = 'public'
  and (
        (table_name in ('conversation_history', 'ram_conversation_history')
         and column_name in ('channel_id', 'author_name'))
     or (table_name in ('social_memory', 'ram_social_memory')
         and column_name in ('verified_by', 'verified_at'))
      )
order by table_name, column_name;

-- Esperado: 8 linhas.

-- =========================================================
-- 3b. COLUNAS DA v15 (continuidade global com captura automática)
-- =========================================================
select table_name, column_name
from information_schema.columns
where table_schema = 'public'
  and (
        (table_name = 'world_events'
         and column_name in ('source', 'status', 'event_type', 'pinned',
                             'subject_user_id', 'subject_name', 'evidence',
                             'fingerprint', 'source_channel_id',
                             'source_message_id', 'proposed_label',
                             'proposed_value'))
     or (table_name = 'world_state'
         and column_name in ('source', 'subject_user_id', 'subject_name'))
      )
order by table_name, column_name;

-- Esperado: 15 linhas (12 em world_events + 3 em world_state).
-- Se vier menos, rode supabase/migracao_v15.sql.

-- =========================================================
-- 4. CONTAGEM DE LINHAS POR TABELA
-- =========================================================
select 'user_relationships' as tabela, count(*) as linhas from public.user_relationships
union all select 'ram_user_relationships', count(*) from public.ram_user_relationships
union all select 'conversation_history', count(*) from public.conversation_history
union all select 'ram_conversation_history', count(*) from public.ram_conversation_history
union all select 'emotional_memories', count(*) from public.emotional_memories
union all select 'lasting_consequences', count(*) from public.lasting_consequences
union all select 'open_threads', count(*) from public.open_threads
union all select 'channel_members', count(*) from public.channel_members
union all select 'sisters_shared_memory', count(*) from public.sisters_shared_memory
union all select 'gifts', count(*) from public.gifts
union all select 'command_cooldowns', count(*) from public.command_cooldowns
union all select 'world_state', count(*) from public.world_state
union all select 'world_events', count(*) from public.world_events
order by tabela;

-- Se alguma linha der erro de "relation does not exist", é porque aquela
-- tabela não foi criada: confira o bloco 1.

-- =========================================================
-- 5. CONSTRAINTS DE ANIVERSÁRIO (opcional)
-- =========================================================
select conname
from pg_constraint
where conname like '%birthday%'
order by conname;

-- Esperado: 4 constraints.
