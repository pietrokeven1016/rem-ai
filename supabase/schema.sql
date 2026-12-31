-- =====================================================================
-- Rem & Ram AI — esquema do Supabase (PostgreSQL)
-- =====================================================================
-- Este arquivo é a FONTE DE VERDADE do esquema do projeto.
-- Reconstruído a partir do código e das tabelas existentes no projeto
-- Supabase "rem-memory" (12 tabelas em 16/12/2026, 16 a partir da v8).
--
-- `rem_shared_memory` foi removida: não era lida nem escrita por nenhum fluxo
-- do bot. A memória compartilhada de verdade é `sisters_shared_memory`.
--
-- Como usar:
--   * Projeto novo, do zero  -> execute este arquivo inteiro.
--   * Projeto já existente   -> execute a migração da versão atual; para o
--     relacionamento avançado, use `migracao_v20_relacionamento_avancado.sql`.
--
-- O arquivo é idempotente: usa IF NOT EXISTS / ADD COLUMN IF NOT EXISTS,
-- então pode ser executado novamente sem erro e sem apagar dados.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 0. Extensões e funções utilitárias
-- ---------------------------------------------------------------------
create extension if not exists pgcrypto;

-- Mantém `updated_at` sempre coerente em qualquer UPDATE.
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

-- Aplica o trigger de updated_at a uma tabela que tenha a coluna.
-- (chamada no fim de cada bloco de tabela)
create or replace function public.apply_updated_at_trigger(table_name text)
returns void
language plpgsql
as $$
begin
    execute format(
        'drop trigger if exists trg_%1$s_updated_at on public.%1$I;',
        table_name
    );
    execute format(
        'create trigger trg_%1$s_updated_at before update on public.%1$I
         for each row execute function public.set_updated_at();',
        table_name
    );
end;
$$;


-- =====================================================================
-- 1. REM — histórico e memória individual
-- =====================================================================

create table if not exists public.conversation_history (
    id          bigint generated always as identity primary key,
    user_id     text        not null,
    role        text        not null check (role in ('user', 'assistant')),
    content     text        not null,
    channel_id  text,
    author_name text,
    created_at  timestamptz not null default now()
);

create index if not exists idx_conversation_history_user_id
    on public.conversation_history (user_id, id desc);
create index if not exists idx_conversation_history_channel
    on public.conversation_history (channel_id, id desc);

create table if not exists public.user_memory (
    user_id      text        primary key,
    memory_text  text        not null default '',
    updated_at   timestamptz not null default now()
);

create table if not exists public.user_relationships (
    user_id              text        primary key,
    trust_score          integer     not null default 50,
    affinity_score       integer     not null default 50,
    respect_score        integer     not null default 50,
    intimacy_score       integer     not null default 20,
    irritation_score     integer     not null default 0,
    admiration_score     integer     not null default 0,
    relationship_summary text        not null default '',
    display_name         text,
    interaction_count    integer     not null default 0,
    last_interaction_at  timestamptz,
    last_rem_ping_at     timestamptz,
    rem_ping_opt_out     boolean     not null default false,
    updated_at           timestamptz not null default now()
);

create table if not exists public.rem_private_diary (
    entry_date  date        primary key,
    entry_text  text        not null,
    created_at  timestamptz not null default now()
);

create table if not exists public.social_memory (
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

create index if not exists idx_social_memory_subject
    on public.social_memory (subject_user_id, created_at desc);
create index if not exists idx_social_memory_source
    on public.social_memory (source_user_id, created_at desc);


-- =====================================================================
-- 2. RAM — histórico e memória individual (tabelas espelhadas)
-- =====================================================================

create table if not exists public.ram_conversation_history (
    id          bigint generated always as identity primary key,
    user_id     text        not null,
    role        text        not null check (role in ('user', 'assistant')),
    content     text        not null,
    channel_id  text,
    author_name text,
    created_at  timestamptz not null default now()
);

create index if not exists idx_ram_conversation_history_user_id
    on public.ram_conversation_history (user_id, id desc);
create index if not exists idx_ram_conversation_history_channel
    on public.ram_conversation_history (channel_id, id desc);

create table if not exists public.ram_user_memory (
    user_id      text        primary key,
    memory_text  text        not null default '',
    updated_at   timestamptz not null default now()
);

create table if not exists public.ram_user_relationships (
    user_id              text        primary key,
    trust_score          integer     not null default 50,
    affinity_score       integer     not null default 50,
    respect_score        integer     not null default 50,
    intimacy_score       integer     not null default 20,
    irritation_score     integer     not null default 0,
    admiration_score     integer     not null default 0,
    relationship_summary text        not null default '',
    display_name         text,
    interaction_count    integer     not null default 0,
    last_interaction_at  timestamptz,
    last_ram_ping_at     timestamptz,
    ram_ping_opt_out     boolean     not null default false,
    updated_at           timestamptz not null default now()
);

create table if not exists public.ram_social_memory (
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

create index if not exists idx_ram_social_memory_subject
    on public.ram_social_memory (subject_user_id, created_at desc);
create index if not exists idx_ram_social_memory_source
    on public.ram_social_memory (source_user_id, created_at desc);

create table if not exists public.ram_private_diary (
    entry_date  date        primary key,
    entry_text  text        not null,
    created_at  timestamptz not null default now()
);


-- =====================================================================
-- 2b. Memória emocional, consequências duradouras e assuntos em andamento
-- =====================================================================

create table if not exists public.emotional_memories (
    id            bigint generated always as identity primary key,
    character     text        not null check (character in ('rem', 'ram', 'echidna', 'shaula')),
    user_id       text        not null,
    user_name     text        not null default '',
    channel_id    text,
    kind          text        not null
                  check (kind in ('afeto', 'ofensa', 'desculpa', 'vulnerabilidade',
                                  'orgulho', 'decepcao', 'brincadeira', 'ajuda',
                                  'promessa_cumprida', 'interesse', 'conversa_marcante')),
    intensity     smallint    not null default 1 check (intensity between 1 and 5),
    summary       text        not null,
    source_text   text,
    created_at    timestamptz not null default now()
);

create index if not exists idx_emotional_memories_user
    on public.emotional_memories (character, user_id, created_at desc);
create index if not exists idx_emotional_memories_channel
    on public.emotional_memories (character, channel_id, created_at desc);

create table if not exists public.lasting_consequences (
    id            bigint generated always as identity primary key,
    character     text        not null check (character in ('rem', 'ram', 'echidna', 'shaula')),
    user_id       text        not null,
    user_name     text        not null default '',
    consequence   text        not null,
    cause         text,
    active        boolean     not null default true,
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now()
);

create index if not exists idx_lasting_consequences_user
    on public.lasting_consequences (character, user_id, active);

create table if not exists public.open_threads (
    id            bigint generated always as identity primary key,
    character     text        not null check (character in ('rem', 'ram', 'echidna', 'shaula')),
    user_id       text        not null,
    user_name     text        not null default '',
    channel_id    text,
    topic         text        not null,
    detail        text,
    status        text        not null default 'aberto'
                  check (status in ('aberto', 'retomado', 'encerrado')),
    last_touched_at timestamptz not null default now(),
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now()
);

create index if not exists idx_open_threads_user
    on public.open_threads (character, user_id, status, last_touched_at desc);


-- =====================================================================
-- 3. Tabelas compartilhadas pelas duas personagens
-- =====================================================================

-- Memória compartilhada: recados entre irmãs, episódios verificados e
-- as lembranças criadas pelo painel administrativo (/painel).
--   created_by: 'rem' | 'ram' | 'admin_verified'
--   memory_key: 'admin_memory:<personagem>:<user_id>:<hex>' para o painel
--               'verified_episode:<...>' para episódios verificados
create table if not exists public.channel_members (
    id            bigint generated always as identity primary key,
    channel_id    text        not null,
    user_id       text        not null,
    user_name     text        not null default '',
    message_count integer     not null default 0,
    first_seen_at timestamptz not null default now(),
    last_seen_at  timestamptz not null default now(),
    unique (channel_id, user_id)
);

create index if not exists idx_channel_members_channel
    on public.channel_members (channel_id, last_seen_at desc);


create table if not exists public.sisters_shared_memory (
    memory_key      text        primary key,
    memory_value    text        not null,
    source_user_id  text,
    created_by      text        not null default 'rem',
    created_at      timestamptz not null default now(),
    updated_at      timestamptz not null default now()
);

create index if not exists idx_sisters_shared_memory_created_by
    on public.sisters_shared_memory (created_by, updated_at desc);
create index if not exists idx_sisters_shared_memory_source
    on public.sisters_shared_memory (source_user_id);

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


-- =====================================================================
-- 4. View de leitura dos relacionamentos
-- =====================================================================
-- Apenas a Rem e a Ram lado a lado, para consulta humana no painel do
-- Supabase. O código NÃO usa esta view: ele lê as tabelas diretamente.

create or replace view public.user_relationships_visualizacao as
select
    coalesce(r.user_id, m.user_id)              as user_id,
    coalesce(r.display_name, m.display_name)    as display_name,
    r.trust_score                               as rem_trust_score,
    r.affinity_score                            as rem_affinity_score,
    r.respect_score                             as rem_respect_score,
    r.intimacy_score                            as rem_intimacy_score,
    r.irritation_score                          as rem_irritation_score,
    r.admiration_score                          as rem_admiration_score,
    r.relationship_summary                      as rem_summary,
    r.interaction_count                         as rem_interaction_count,
    r.updated_at                                as rem_updated_at,
    m.trust_score                               as ram_trust_score,
    m.affinity_score                            as ram_affinity_score,
    m.respect_score                             as ram_respect_score,
    m.intimacy_score                            as ram_intimacy_score,
    m.irritation_score                          as ram_irritation_score,
    m.admiration_score                          as ram_admiration_score,
    m.relationship_summary                      as ram_summary,
    m.interaction_count                         as ram_interaction_count,
    m.updated_at                                as ram_updated_at
from public.user_relationships r
full outer join public.ram_user_relationships m
    on m.user_id = r.user_id;


-- =====================================================================
-- 5. Triggers de updated_at
-- =====================================================================
select public.apply_updated_at_trigger('user_memory');
select public.apply_updated_at_trigger('ram_user_memory');
select public.apply_updated_at_trigger('user_relationships');
select public.apply_updated_at_trigger('ram_user_relationships');
select public.apply_updated_at_trigger('sisters_shared_memory');
select public.apply_updated_at_trigger('character_promises');
select public.apply_updated_at_trigger('lasting_consequences');
select public.apply_updated_at_trigger('open_threads');


-- =====================================================================
-- 6. Segurança: RLS
-- =====================================================================
-- O bot acessa tudo com a chave `service_role`, que ignora RLS.
-- Com RLS ligada e SEM policies para `anon`/`authenticated`, nenhuma
-- chave pública (usada por um site ou painel) consegue ler estes dados.
-- Isso é intencional: são memórias privadas de membros do servidor.

alter table public.conversation_history      enable row level security;
alter table public.user_memory               enable row level security;
alter table public.user_relationships        enable row level security;
alter table public.rem_private_diary         enable row level security;
alter table public.social_memory             enable row level security;
alter table public.ram_conversation_history  enable row level security;
alter table public.ram_user_memory           enable row level security;
alter table public.ram_user_relationships    enable row level security;
alter table public.ram_social_memory         enable row level security;
alter table public.ram_private_diary         enable row level security;
alter table public.channel_members        enable row level security;
alter table public.sisters_shared_memory     enable row level security;
alter table public.character_promises        enable row level security;
alter table public.emotional_memories        enable row level security;
alter table public.lasting_consequences      enable row level security;
alter table public.open_threads              enable row level security;

-- Revoga qualquer acesso herdado de `anon` e `authenticated`.
-- A `service_role` mantém acesso total (padrão do Supabase).
do $$
declare
    t text;
begin
    foreach t in array array[
        'conversation_history', 'user_memory', 'user_relationships',
        'rem_private_diary', 'social_memory',
        'ram_conversation_history', 'ram_user_memory', 'ram_user_relationships',
        'ram_social_memory', 'ram_private_diary', 'sisters_shared_memory',
        'character_promises', 'emotional_memories', 'lasting_consequences',
        'open_threads', 'channel_members'
    ]
    loop
        execute format('revoke all on public.%I from anon, authenticated;', t);
        execute format('grant all on public.%I to service_role;', t);
    end loop;
end;
$$;

-- Sequences das tabelas com identity também precisam da service_role.
grant usage, select on all sequences in schema public to service_role;

-- A view respeita as permissões de quem consulta (e não do dono),
-- fechando o caminho de leitura que contornava a RLS das tabelas.
alter view public.user_relationships_visualizacao set (security_invoker = true);
revoke all on public.user_relationships_visualizacao from anon, authenticated;
grant select on public.user_relationships_visualizacao to service_role;


-- =====================================================================
-- 7. Limites de intervalo nos atributos de relacionamento
-- =====================================================================
-- NOT VALID: vale para registros novos e alterados, sem falhar se
-- algum registro antigo estiver fora da faixa.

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


-- =====================================================================
-- 7b. Continuidade Global (v14 + v15)
-- =====================================================================
-- A história da própria personagem. Ver migracao_v15.sql para o significado
-- de cada coluna.

create table if not exists public.world_state (
    character    text        not null
                 check (character in ('rem', 'ram', 'echidna')),
    state_key    text        not null,
    label        text        not null default '',
    state_value  text        not null,
    audience     text        not null default 'sisters'
                 check (audience in ('self', 'sisters', 'all')),
    source       text        not null default 'admin'
                 check (source in ('admin', 'auto')),
    subject_user_id text,
    subject_name text        not null default '',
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
    source         text        not null default 'admin'
                   check (source in ('admin', 'auto')),
    status         text        not null default 'active'
                   check (status in ('active', 'pending')),
    event_type     text        not null default 'other',
    pinned         boolean     not null default false,
    subject_user_id text,
    subject_name   text        not null default '',
    evidence       text        not null default '',
    fingerprint    text,
    source_channel_id text,
    source_message_id text,
    proposed_label text,
    proposed_value text,
    share_count    integer     not null default 0,
    last_shared_at timestamptz,
    created_at     timestamptz not null default now()
);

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
revoke all on public.world_state  from anon, authenticated;
revoke all on public.world_events from anon, authenticated;
grant all on public.world_state  to service_role;
grant all on public.world_events to service_role;
grant usage, select on all sequences in schema public to service_role;


-- =====================================================================
-- 8. Fim
-- =====================================================================
-- Conferência rápida: deve listar 19 tabelas + 1 view.
--
--   select table_name from information_schema.tables
--   where table_schema = 'public' order by table_name;
