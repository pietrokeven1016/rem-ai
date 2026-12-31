-- Migração v21 — memória passiva de conversas públicas observadas pela Rem.
-- ADITIVA: cria uma tabela independente e NÃO altera/apaga nenhuma memória antiga.
-- Execute no SQL Editor do Supabase antes do redeploy.

create table if not exists public.observed_conversations (
    character text not null default 'rem',
    observed_user_id text not null,
    guild_id text,
    channel_id text not null,
    message_id text not null,
    interaction_kind text not null check (interaction_kind in ('reply', 'mention')),
    occurred_at timestamptz not null,
    participants jsonb not null default '[]'::jsonb,
    author_user_id text not null,
    author_name text not null,
    content text not null,
    reply_to_message_id text,
    reply_to_user_id text,
    reply_to_name text,
    reply_to_content text,
    recorded_at timestamptz not null default now(),
    constraint observed_conversations_character_check check (character = 'rem'),
    constraint observed_conversations_pk primary key (character, observed_user_id, message_id)
);

create index if not exists observed_conversations_user_time_idx
    on public.observed_conversations (character, observed_user_id, occurred_at desc);

create index if not exists observed_conversations_channel_time_idx
    on public.observed_conversations (channel_id, occurred_at desc);

alter table public.observed_conversations enable row level security;

-- A tabela não permite reescrita nem limpeza em massa. DELETE fica disponível
-- apenas para o fluxo explícito de /limpar_memoria, que filtra personagem e
-- observed_user_id do membro que pediu a limpeza. Nenhum deploy executa DELETE.
revoke all on public.observed_conversations from anon, authenticated;
revoke update, truncate on public.observed_conversations from service_role;
grant select, insert, delete on public.observed_conversations to service_role;

drop policy if exists observed_conversations_service_role_select
    on public.observed_conversations;
create policy observed_conversations_service_role_select
    on public.observed_conversations
    for select to service_role
    using (true);

drop policy if exists observed_conversations_service_role_insert
    on public.observed_conversations;
create policy observed_conversations_service_role_insert
    on public.observed_conversations
    for insert to service_role
    with check (true);

drop policy if exists observed_conversations_service_role_delete
    on public.observed_conversations;
create policy observed_conversations_service_role_delete
    on public.observed_conversations
    for delete to service_role
    using (true);

comment on table public.observed_conversations is
    'Cópias individuais de mensagens públicas entre membros observadas pela Rem. Registros independentes do histórico/memória anterior.';

-- Conferência após executar:
-- select count(*) from public.observed_conversations;
-- select column_name from information_schema.columns
-- where table_schema='public' and table_name='observed_conversations'
-- order by ordinal_position;
