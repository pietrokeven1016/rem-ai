-- Migração v14 — Memória de Continuidade Global
--
-- Aditiva e idempotente. Rodar no SQL Editor do Supabase, depois da v13.
--
-- Diferente das memórias existentes (que são sempre "personagem + membro"),
-- esta camada guarda a HISTÓRIA DA PRÓPRIA PERSONAGEM. Vale para qualquer
-- pessoa que converse com ela, sem depender de quem está falando.
--
-- Duas tabelas:
--   world_state    situações que continuam verdadeiras até alguém alterá-las
--                  (ex.: Rem | relacionamento | Namorando Pietro)
--   world_events   histórico permanente de acontecimentos; nada é apagado
--                  quando o estado atual muda
--
-- `audience` define quais personagens sabem de cada registro:
--   self     só a dona do registro
--   sisters  a dona e a irmã (Rem <-> Ram)
--   all      todas as personagens, inclusive a Echidna

create table if not exists public.world_state (
    character    text        not null
                 check (character in ('rem', 'ram', 'echidna')),
    state_key    text        not null,
    label        text        not null default '',
    state_value  text        not null,
    audience     text        not null default 'sisters'
                 check (audience in ('self', 'sisters', 'all')),
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now(),
    primary key (character, state_key)
);

create table if not exists public.world_events (
    id             bigint generated always as identity primary key,
    character      text        not null
                   check (character in ('rem', 'ram', 'echidna')),
    summary        text        not null,
    audience       text        not null default 'sisters'
                   check (audience in ('self', 'sisters', 'all')),
    -- quantas vezes a personagem já comentou isto por iniciativa própria
    share_count    integer     not null default 0,
    last_shared_at timestamptz,
    created_at     timestamptz not null default now()
);

create index if not exists idx_world_events_recent
    on public.world_events (created_at desc);
create index if not exists idx_world_events_character
    on public.world_events (character, created_at desc);

alter table public.world_state  enable row level security;
alter table public.world_events enable row level security;

do $$
declare
    t text;
begin
    foreach t in array array['world_state', 'world_events']
    loop
        execute format('revoke all on public.%I from anon, authenticated;', t);
        execute format('grant all on public.%I to service_role;', t);
    end loop;
end;
$$;

grant usage, select on all sequences in schema public to service_role;
