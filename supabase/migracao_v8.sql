-- =====================================================================
-- Rem & Ram AI — migração v8 (aditiva)
-- =====================================================================
-- Convivência entre várias pessoas, memória emocional, consequências
-- duradouras, assuntos em andamento e verificação de relatos.
--
-- Não apaga tabela, coluna nem registro. Seguro executar mais de uma vez.
-- Execute no SQL Editor do Supabase antes de subir o código da v8.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Histórico por pessoa DENTRO do canal
-- ---------------------------------------------------------------------
-- A v7 guardava o histórico por usuário. Isso fazia a personagem tratar
-- duas pessoas na mesma conversa como se fossem uma só. Agora cada
-- mensagem também registra em qual canal aconteceu, para o contexto
-- conseguir mostrar quem falou e quem acabou de chegar.

alter table public.conversation_history
    add column if not exists channel_id text,
    add column if not exists author_name text;

alter table public.ram_conversation_history
    add column if not exists channel_id text,
    add column if not exists author_name text;

create index if not exists idx_conversation_history_channel
    on public.conversation_history (channel_id, id desc);
create index if not exists idx_ram_conversation_history_channel
    on public.ram_conversation_history (channel_id, id desc);


-- ---------------------------------------------------------------------
-- 2. Memórias emocionais
-- ---------------------------------------------------------------------
-- Momentos marcantes de verdade, que a personagem deve lembrar com o tom
-- certo: uma desculpa aceita, um elogio sincero, uma ofensa grave, um
-- momento de vulnerabilidade. Não decaem como a irritação.

create table if not exists public.emotional_memories (
    id            bigint generated always as identity primary key,
    character     text        not null check (character in ('rem', 'ram')),
    user_id       text        not null,
    user_name     text        not null default '',
    channel_id    text,
    kind          text        not null
                  check (kind in ('afeto', 'ofensa', 'desculpa', 'vulnerabilidade',
                                  'orgulho', 'decepcao', 'brincadeira')),
    intensity     smallint    not null default 1 check (intensity between 1 and 5),
    summary       text        not null,
    source_text   text,
    created_at    timestamptz not null default now()
);

create index if not exists idx_emotional_memories_user
    on public.emotional_memories (character, user_id, created_at desc);
create index if not exists idx_emotional_memories_channel
    on public.emotional_memories (character, channel_id, created_at desc);

alter table public.emotional_memories enable row level security;
revoke all on public.emotional_memories from anon, authenticated;
grant all on public.emotional_memories to service_role;


-- ---------------------------------------------------------------------
-- 3. Consequências duradouras
-- ---------------------------------------------------------------------
-- O que mudou de forma permanente no jeito de tratar alguém. Diferente do
-- relacionamento numérico: isto é uma frase que a personagem carrega.

create table if not exists public.lasting_consequences (
    id            bigint generated always as identity primary key,
    character     text        not null check (character in ('rem', 'ram')),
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

alter table public.lasting_consequences enable row level security;
revoke all on public.lasting_consequences from anon, authenticated;
grant all on public.lasting_consequences to service_role;


-- ---------------------------------------------------------------------
-- 4. Assuntos em andamento
-- ---------------------------------------------------------------------
-- Conversa que ficou pela metade: a personagem retoma quando a pessoa
-- volta, em vez de recomeçar do zero.

create table if not exists public.open_threads (
    id            bigint generated always as identity primary key,
    character     text        not null check (character in ('rem', 'ram')),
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

alter table public.open_threads enable row level security;
revoke all on public.open_threads from anon, authenticated;
grant all on public.open_threads to service_role;


-- ---------------------------------------------------------------------
-- 5. Verificação de relatos
-- ---------------------------------------------------------------------
-- `social_memory.verification_status` passa a aceitar também
-- 'confirmado' e 'desmentido', com quem verificou e quando.
-- Os valores antigos ('nao_verificado') continuam válidos.

alter table public.social_memory
    add column if not exists verified_by text,
    add column if not exists verified_at timestamptz;

alter table public.ram_social_memory
    add column if not exists verified_by text,
    add column if not exists verified_at timestamptz;

do $$
begin
    alter table public.social_memory
        drop constraint if exists social_memory_verification_status_check;
    alter table public.social_memory
        add constraint social_memory_verification_status_check
        check (verification_status in ('nao_verificado', 'confirmado', 'desmentido'))
        not valid;

    alter table public.ram_social_memory
        drop constraint if exists ram_social_memory_verification_status_check;
    alter table public.ram_social_memory
        add constraint ram_social_memory_verification_status_check
        check (verification_status in ('nao_verificado', 'confirmado', 'desmentido'))
        not valid;
end;
$$;


-- ---------------------------------------------------------------------
-- 5b. Memória de grupo por canal
-- ---------------------------------------------------------------------
-- Quem costuma conversar em cada canal. Permite à personagem reconhecer
-- um grupo recorrente ("a galera da madrugada") em vez de tratar cada
-- canal como se fosse a primeira vez.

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

alter table public.channel_members enable row level security;
revoke all on public.channel_members from anon, authenticated;
grant all on public.channel_members to service_role;


-- ---------------------------------------------------------------------
-- 6. Triggers de updated_at nas tabelas novas
-- ---------------------------------------------------------------------
-- As funções abaixo vivem no schema.sql, que só é rodado em projeto novo.
-- A v8 as cria aqui também (create or replace, idempotente) para não
-- depender de o banco ter sido criado pelo schema.sql.

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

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

select public.apply_updated_at_trigger('lasting_consequences');
select public.apply_updated_at_trigger('open_threads');

grant usage, select on all sequences in schema public to service_role;

-- Fim da migração v8.
