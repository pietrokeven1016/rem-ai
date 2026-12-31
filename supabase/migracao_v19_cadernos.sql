-- Migração v19 — um caderno de relatos para cada personagem. Aditiva: não apaga dados.
-- Rodar no SQL Editor do Supabase ANTES de atualizar o bot.
-- Rem continua em social_memory e Ram em ram_social_memory.

create table if not exists public.echidna_social_memory (
    id                   bigint generated always as identity primary key,
    subject_user_id      text        not null,
    source_user_id       text        not null,
    subject_name         text        not null default '',
    source_name          text        not null default '',
    claim_text           text        not null,
    claim_type           text        not null default 'relato',
    verification_status  text        not null default 'nao_verificado'
                         check (verification_status in ('nao_verificado', 'confirmado', 'desmentido')),
    verified_by          text,
    verified_at          timestamptz,
    created_at           timestamptz not null default now()
);
create index if not exists idx_echidna_social_memory_subject
    on public.echidna_social_memory (subject_user_id, created_at desc);
create index if not exists idx_echidna_social_memory_source
    on public.echidna_social_memory (source_user_id, created_at desc);
alter table public.echidna_social_memory enable row level security;
revoke all on public.echidna_social_memory from anon, authenticated;
grant all on public.echidna_social_memory to service_role;

create table if not exists public.shaula_social_memory (
    id                   bigint generated always as identity primary key,
    subject_user_id      text        not null,
    source_user_id       text        not null,
    subject_name         text        not null default '',
    source_name          text        not null default '',
    claim_text           text        not null,
    claim_type           text        not null default 'relato',
    verification_status  text        not null default 'nao_verificado'
                         check (verification_status in ('nao_verificado', 'confirmado', 'desmentido')),
    verified_by          text,
    verified_at          timestamptz,
    created_at           timestamptz not null default now()
);
create index if not exists idx_shaula_social_memory_subject
    on public.shaula_social_memory (subject_user_id, created_at desc);
create index if not exists idx_shaula_social_memory_source
    on public.shaula_social_memory (source_user_id, created_at desc);
alter table public.shaula_social_memory enable row level security;
revoke all on public.shaula_social_memory from anon, authenticated;
grant all on public.shaula_social_memory to service_role;
