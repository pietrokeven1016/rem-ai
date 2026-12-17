-- Migração v10 — Echidna, a Bruxa da Ganância
--
-- Aditiva e idempotente. Rodar no SQL Editor do Supabase, no projeto do bot.
--
-- Echidna entra como terceira personagem. Ela tem memória e relações
-- próprias (não é irmã de Rem e Ram), mas compartilha a memória social e a
-- tabela de promessas.

-- =========================================================
-- 1. Tabelas próprias da Echidna
-- =========================================================
create table if not exists public.echidna_conversation_history (
    id          bigint generated always as identity primary key,
    user_id     text        not null,
    role        text        not null check (role in ('user', 'assistant')),
    content     text        not null,
    channel_id  text,
    author_name text,
    created_at  timestamptz not null default now()
);

create index if not exists idx_echidna_conversation_history_user_id
    on public.echidna_conversation_history (user_id, id desc);
create index if not exists idx_echidna_conversation_history_channel
    on public.echidna_conversation_history (channel_id, id desc);

create table if not exists public.echidna_user_memory (
    user_id      text        primary key,
    memory_text  text        not null default '',
    updated_at   timestamptz not null default now()
);

create table if not exists public.echidna_user_relationships (
    user_id              text        primary key,
    trust_score          integer     not null default 50,
    affinity_score       integer     not null default 50,
    irritation_score     integer     not null default 0,
    relationship_summary text        not null default '',
    display_name         text,
    interaction_count    integer     not null default 0,
    last_interaction_at  timestamptz,
    last_echidna_ping_at timestamptz,
    echidna_ping_opt_out boolean     not null default false,
    birthday_month       int,
    birthday_day         int,
    updated_at           timestamptz not null default now()
);

create table if not exists public.echidna_private_diary (
    entry_date  date        primary key,
    entry_text  text        not null,
    created_at  timestamptz not null default now()
);

-- Echidna não tem irmã, então não usa tabela de memória social própria:
-- ela lê a mesma `social_memory` da Rem.

-- =========================================================
-- 2. Restrições que citavam apenas 'rem' e 'ram'
-- =========================================================
-- As tabelas abaixo nasceram com check (character in ('rem','ram')).
-- Sem incluir 'echidna', toda gravação dela falha.

do $$
begin
    -- emotional_memories
    if to_regclass('public.emotional_memories') is not null then
        alter table public.emotional_memories
            drop constraint if exists emotional_memories_character_check;
        alter table public.emotional_memories
            add constraint emotional_memories_character_check
            check (character in ('rem', 'ram', 'echidna'));
    end if;

    -- lasting_consequences
    if to_regclass('public.lasting_consequences') is not null then
        alter table public.lasting_consequences
            drop constraint if exists lasting_consequences_character_check;
        alter table public.lasting_consequences
            add constraint lasting_consequences_character_check
            check (character in ('rem', 'ram', 'echidna'));
    end if;

    -- open_threads
    if to_regclass('public.open_threads') is not null then
        alter table public.open_threads
            drop constraint if exists open_threads_character_check;
        alter table public.open_threads
            add constraint open_threads_character_check
            check (character in ('rem', 'ram', 'echidna'));
    end if;
end $$;

-- =========================================================
-- 3. Conferência
-- =========================================================
-- select table_name from information_schema.tables
-- where table_schema = 'public' and table_name like 'echidna%'
-- order by table_name;
-- Esperado: 4 tabelas.
--
-- select conname, pg_get_constraintdef(oid) from pg_constraint
-- where conname like '%character_check';
-- Esperado: 3 constraints contendo 'echidna'.
