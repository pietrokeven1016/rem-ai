-- =====================================================================
-- Rem & Ram AI — migração v7 (aditiva)
-- =====================================================================
-- Execute no SQL Editor do Supabase ANTES de ativar a v7.
--
-- O que faz:
--   1. cria `character_promises`, `rem_private_diary` e `ram_private_diary`;
--   2. liga RLS e revoga acesso de `anon`/`authenticated` nessas tabelas;
--   3. adiciona as restrições de intervalo 0–100 nos relacionamentos da Ram;
--   4. garante as colunas de ping/contagem usadas pelo código nos
--      relacionamentos da Rem e da Ram.
--
-- Não apaga tabela, coluna nem registro. É seguro executar mais de uma vez.
-- O esquema completo (para um projeto novo) está em `schema.sql`.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Promessas
-- ---------------------------------------------------------------------
create table if not exists public.character_promises (
    id           bigint generated always as identity primary key,
    character    text        not null check (character in ('rem', 'ram')),
    user_id      text        not null,
    user_name    text        not null default '',
    promise_text text        not null,
    due_at       timestamptz,
    status       text        not null default 'pending'
                 check (status in ('pending', 'reminded', 'resolved', 'cancelled')),
    reminded_at  timestamptz,
    resolved_at  timestamptz,
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now()
);

create index if not exists idx_character_promises_pending
    on public.character_promises (character, user_id, status, due_at);

alter table public.character_promises enable row level security;
revoke all on public.character_promises from anon, authenticated;
grant all on public.character_promises to service_role;


-- ---------------------------------------------------------------------
-- 2. Diários privados
-- ---------------------------------------------------------------------
create table if not exists public.rem_private_diary (
    entry_date  date        primary key,
    entry_text  text        not null,
    created_at  timestamptz not null default now()
);

create table if not exists public.ram_private_diary (
    entry_date  date        primary key,
    entry_text  text        not null,
    created_at  timestamptz not null default now()
);

alter table public.rem_private_diary enable row level security;
alter table public.ram_private_diary enable row level security;
revoke all on public.rem_private_diary from anon, authenticated;
revoke all on public.ram_private_diary from anon, authenticated;
grant all on public.rem_private_diary to service_role;
grant all on public.ram_private_diary to service_role;


-- ---------------------------------------------------------------------
-- 3. Colunas que o código usa nos relacionamentos
-- ---------------------------------------------------------------------
-- `memory_store.py` faz select de display_name, interaction_count e
-- last_interaction_at, e usa last_<rem|ram>_ping_at e <rem|ram>_ping_opt_out.
-- ADD COLUMN IF NOT EXISTS não afeta registros existentes.

alter table public.user_relationships
    add column if not exists display_name        text,
    add column if not exists interaction_count   integer     not null default 0,
    add column if not exists last_interaction_at timestamptz,
    add column if not exists last_rem_ping_at    timestamptz,
    add column if not exists rem_ping_opt_out    boolean     not null default false;

alter table public.ram_user_relationships
    add column if not exists display_name        text,
    add column if not exists interaction_count   integer     not null default 0,
    add column if not exists last_interaction_at timestamptz,
    add column if not exists last_ram_ping_at    timestamptz,
    add column if not exists ram_ping_opt_out    boolean     not null default false;


-- ---------------------------------------------------------------------
-- 4. Restrições de intervalo (NOT VALID: não falham com dados antigos)
-- ---------------------------------------------------------------------
alter table public.user_relationships
    drop constraint if exists user_relationships_trust_range,
    drop constraint if exists user_relationships_affinity_range,
    drop constraint if exists user_relationships_irritation_range;
alter table public.user_relationships
    add constraint user_relationships_trust_range
        check (trust_score between 0 and 100) not valid,
    add constraint user_relationships_affinity_range
        check (affinity_score between 0 and 100) not valid,
    add constraint user_relationships_irritation_range
        check (irritation_score between 0 and 100) not valid;

alter table public.ram_user_relationships
    drop constraint if exists ram_user_relationships_trust_range,
    drop constraint if exists ram_user_relationships_affinity_range,
    drop constraint if exists ram_user_relationships_irritation_range;
alter table public.ram_user_relationships
    add constraint ram_user_relationships_trust_range
        check (trust_score between 0 and 100) not valid,
    add constraint ram_user_relationships_affinity_range
        check (affinity_score between 0 and 100) not valid,
    add constraint ram_user_relationships_irritation_range
        check (irritation_score between 0 and 100) not valid;


-- ---------------------------------------------------------------------
-- 5. Sequences
-- ---------------------------------------------------------------------
grant usage, select on all sequences in schema public to service_role;

-- Fim da migração v7.
