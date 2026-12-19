-- Migração v15 — Continuidade Global com captura automática e painel completo
--
-- Aditiva e idempotente. Rode no SQL Editor do Supabase DEPOIS da v13.
-- Se você já rodou a v14 (versão com painel), rode esta em seguida: ela só
-- acrescenta colunas. Se nunca rodou a v14, esta migração cria tudo sozinha.
--
-- (Quem rodou a "v14" da outra versão, com as tabelas character_world_events e
--  character_world_state, não precisa apagá-las: o bot não usa mais essas
--  tabelas. Veja supabase/remover_tabelas_world_antigas.sql para limpar.)
--
-- Novidades em relação à v14:
--   source             'admin' (cadastrado no painel) ou 'auto' (capturado
--                      pelas personagens durante as conversas)
--   status             'active' ou 'pending' (aguardando aprovação no painel)
--   pinned             marco: volta sempre ao prompt, por mais antigo que seja
--   event_type         tipo do acontecimento (relationship_started, ...)
--   subject_*          membro envolvido (só quando a captura confirma isso);
--                      usado para devolver o assunto quando ele volta a
--                      conversar e para apagar tudo se ele limpar a memória
--   evidence           trecho literal da resposta que comprova o fato
--   fingerprint        impede registrar o mesmo fato duas vezes
--   proposed_*         situação que um registro pendente aplicará ao ser aprovado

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
    share_count    integer     not null default 0,
    last_shared_at timestamptz,
    created_at     timestamptz not null default now()
);

-- world_state
alter table public.world_state
    add column if not exists source text not null default 'admin'
        check (source in ('admin', 'auto')),
    add column if not exists subject_user_id text,
    add column if not exists subject_name text not null default '';

-- world_events
alter table public.world_events
    add column if not exists source text not null default 'admin'
        check (source in ('admin', 'auto')),
    add column if not exists status text not null default 'active'
        check (status in ('active', 'pending')),
    add column if not exists event_type text not null default 'other',
    add column if not exists pinned boolean not null default false,
    add column if not exists subject_user_id text,
    add column if not exists subject_name text not null default '',
    add column if not exists evidence text not null default '',
    add column if not exists fingerprint text,
    add column if not exists source_channel_id text,
    add column if not exists source_message_id text,
    add column if not exists proposed_label text,
    add column if not exists proposed_value text;

create index if not exists idx_world_events_recent
    on public.world_events (created_at desc);
create index if not exists idx_world_events_character
    on public.world_events (character, created_at desc);
create index if not exists idx_world_events_pinned
    on public.world_events (created_at desc) where pinned;
create index if not exists idx_world_events_pending
    on public.world_events (created_at desc) where status = 'pending';
create index if not exists idx_world_events_subject
    on public.world_events (subject_user_id) where subject_user_id is not null;
create index if not exists idx_world_state_subject
    on public.world_state (subject_user_id) where subject_user_id is not null;
create unique index if not exists ux_world_events_fingerprint
    on public.world_events (fingerprint) where fingerprint is not null;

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

-- Conferência (deve listar 12 colunas de world_events + 3 de world_state):
-- select table_name, column_name from information_schema.columns
-- where table_schema = 'public'
--   and table_name in ('world_state', 'world_events')
--   and column_name in ('source','status','pinned','event_type','subject_user_id',
--                       'subject_name','evidence','fingerprint','source_channel_id',
--                       'source_message_id','proposed_label','proposed_value')
-- order by table_name, column_name;
