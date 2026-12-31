-- ============================================================================
-- Migração v16 — Romance entre personagens e membros
-- ============================================================================
-- SEGURA: só CRIA uma tabela nova. Não altera, não apaga e não move nenhuma
-- linha das tabelas que já existem (memórias, relações, world_state etc.).
-- Rode quantas vezes quiser: "if not exists" não repete nada.
-- Faça o backup antes por costume: python scripts/backup_supabase.py
-- ============================================================================

create table if not exists public.romance_state (
    character          text        not null,          -- 'rem' ou 'ram'
    user_id            text        not null,          -- id do membro no Discord
    user_name          text        not null default '',
    interest           integer     not null default 0  check (interest  between 0 and 100),
    happiness          integer     not null default 50 check (happiness between 0 and 100),
    status             text        not null default 'none'
                                   check (status in ('none', 'dating', 'ended')),
    protected          boolean     not null default false,  -- true = nunca termina sozinho
    since              timestamptz,                         -- começo do namoro
    ended_at           timestamptz,
    end_reason         text        not null default '',
    last_request_at    timestamptz,                         -- último /namorar
    last_refusal_at    timestamptz,                         -- última recusa
    last_seen_at       timestamptz,                         -- última conversa
    last_interest_day  date,                                -- 1 ajuste de interesse por dia
    last_tick_day      date,                                -- 1 balanço de felicidade por dia
    unhappy_since      timestamptz,
    warning_stage      integer     not null default 0 check (warning_stage between 0 and 3),
    stage_at           timestamptz,                         -- quando entrou no estágio atual
    breakup_notice_at  timestamptz,                         -- aviso ao dono antes do término
    created_at         timestamptz not null default now(),
    updated_at         timestamptz not null default now(),
    primary key (character, user_id)
);

create index if not exists idx_romance_dating
    on public.romance_state (character) where status = 'dating';
create index if not exists idx_romance_user
    on public.romance_state (user_id);

alter table public.romance_state enable row level security;
revoke all on public.romance_state from anon, authenticated;
grant all on public.romance_state to service_role;

-- Conferência (deve listar 1 linha):
-- select table_name from information_schema.tables
-- where table_schema = 'public' and table_name = 'romance_state';
