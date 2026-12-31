-- Migração v18 — Shaula. Aditiva e idempotente: não apaga dados.
-- Rodar no SQL Editor do Supabase ANTES de ligar o bot da Shaula.

create table if not exists public.shaula_conversation_history (
    id          bigint generated always as identity primary key,
    user_id     text        not null,
    role        text        not null check (role in ('user', 'assistant')),
    content     text        not null,
    channel_id  text,
    author_name text,
    created_at  timestamptz not null default now()
);
create index if not exists idx_shaula_history_user
    on public.shaula_conversation_history (user_id, id desc);
create index if not exists idx_shaula_history_channel
    on public.shaula_conversation_history (channel_id, id desc);

create table if not exists public.shaula_user_memory (
    user_id      text        primary key,
    memory_text  text        not null default '',
    updated_at   timestamptz not null default now()
);

create table if not exists public.shaula_user_relationships (
    user_id              text        primary key,
    trust_score          integer     not null default 50,
    affinity_score       integer     not null default 50,
    irritation_score     integer     not null default 0,
    relationship_summary text        not null default '',
    display_name         text,
    interaction_count    integer     not null default 0,
    last_interaction_at  timestamptz,
    last_shaula_ping_at  timestamptz,
    shaula_ping_opt_out  boolean     not null default false,
    birthday_month       int,
    birthday_day         int,
    updated_at           timestamptz not null default now()
);

alter table public.shaula_conversation_history enable row level security;
alter table public.shaula_user_memory          enable row level security;
alter table public.shaula_user_relationships   enable row level security;
revoke all on public.shaula_conversation_history, public.shaula_user_memory,
              public.shaula_user_relationships from anon, authenticated;
grant all on public.shaula_conversation_history, public.shaula_user_memory,
             public.shaula_user_relationships to service_role;

-- Libera 'shaula' nas tabelas compartilhadas que restringem a personagem.
do $$
declare r record;
begin
    for r in
        select conrelid::regclass as tabela, conname from pg_constraint
        where connamespace = 'public'::regnamespace and contype = 'c'
          and conname like '%\_character\_check'
    loop
        execute format('alter table %s drop constraint %I', r.tabela, r.conname);
        execute format(
            'alter table %s add constraint %I check (character in (''rem'',''ram'',''echidna'',''shaula''))',
            r.tabela, r.conname);
    end loop;
end $$;

-- Conferência: deve listar as restrições já com 'shaula'.
select conrelid::regclass as tabela, pg_get_constraintdef(oid)
from pg_constraint where conname like '%character_check';
