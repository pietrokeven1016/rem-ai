-- Migração v11 — Echidna: observações, experimentos, chá, cartas e omissões
--
-- Aditiva e idempotente. Rodar no SQL Editor do Supabase, no projeto do bot,
-- depois da v10.
--
-- A ideia desta migração: a Echidna não guarda "memória afetiva". Ela guarda
-- o que DESCOBRIU sobre as pessoas. São coisas diferentes, e a tabela
-- `echidna_observations` é a que faz essa distinção existir.

-- =========================================================
-- 1. Observações: o que ela descobriu sobre alguém
-- =========================================================
-- Não é resumo de conversa: é conclusão. "Fala de si na terceira pessoa
-- quando está com medo." "Disse que viria e não veio duas vezes."
create table if not exists public.echidna_observations (
    id          bigint generated always as identity primary key,
    user_id     text        not null,
    subject     text        not null default '',   -- quem foi observado
    observation text        not null,              -- o que ela concluiu
    category    text        not null default 'geral',
    confidence  integer     not null default 50,   -- 0-100, quanto ela aposta
    times_seen  integer     not null default 1,
    source      text        not null default 'conversa',
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now()
);

create index if not exists idx_echidna_observations_user
    on public.echidna_observations (user_id, updated_at desc);
create index if not exists idx_echidna_observations_category
    on public.echidna_observations (category);

-- =========================================================
-- 2. Experimentos: as perguntas que ela faz para ver a reação
-- =========================================================
create table if not exists public.echidna_experiments (
    id          bigint generated always as identity primary key,
    user_id     text        not null,
    question    text        not null,
    answer      text,
    theme       text        not null default 'geral',
    answered_at timestamptz,
    created_at  timestamptz not null default now()
);

create index if not exists idx_echidna_experiments_user
    on public.echidna_experiments (user_id, created_at desc);
create index if not exists idx_echidna_experiments_open
    on public.echidna_experiments (user_id, answered_at);

-- =========================================================
-- 3. O chá: ritual com estado
-- =========================================================
-- Uma linha por pessoa. Ela oferece, a pessoa aceita ou recusa, e isso muda
-- a próxima conversa. Pouco, mas cria ritual.
create table if not exists public.echidna_tea (
    user_id        text        primary key,
    offered_count  integer     not null default 0,
    accepted_count integer     not null default 0,
    refused_count  integer     not null default 0,
    last_offered_at timestamptz,
    last_choice    text        not null default '',
    preference     text        not null default '',
    updated_at     timestamptz not null default now()
);

-- =========================================================
-- 4. Cartas: as que ela escreveu, para não repetir
-- =========================================================
create table if not exists public.echidna_letters (
    id          bigint generated always as identity primary key,
    user_id     text        not null,
    body        text        not null,
    created_at  timestamptz not null default now()
);

create index if not exists idx_echidna_letters_user
    on public.echidna_letters (user_id, created_at desc);

-- =========================================================
-- 5. Omissões: quando ela respondeu pela metade
-- =========================================================
-- A Echidna mente por omissão. Esta tabela guarda o que ela deixou de fora,
-- para que, se a pessoa insistir na direção certa, ela possa admitir:
-- "Você notou. Isso é raro."
create table if not exists public.echidna_omissions (
    id           bigint generated always as identity primary key,
    user_id      text        not null,
    topic        text        not null,
    hidden_part  text        not null,
    hinted_at    timestamptz,
    revealed_at  timestamptz,
    created_at   timestamptz not null default now()
);

create index if not exists idx_echidna_omissions_user
    on public.echidna_omissions (user_id, revealed_at);

-- =========================================================
-- 6. Verificação
-- =========================================================
-- Rode depois de aplicar, para confirmar que tudo existe:
--   select table_name from information_schema.tables
--   where table_schema = 'public' and table_name like 'echidna%'
--   order by table_name;
--
-- Esperado (9 tabelas): echidna_conversation_history, echidna_experiments,
-- echidna_letters, echidna_observations, echidna_omissions, echidna_private_diary,
-- echidna_tea, echidna_user_memory, echidna_user_relationships.
