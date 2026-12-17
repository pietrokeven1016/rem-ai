-- Migração v13 — Sistema de Provações da Echidna
--
-- Aditiva e idempotente. Rodar no SQL Editor do Supabase, depois da v12.
--
-- Cinco tabelas:
--   provas_progresso    uma linha por jogador: em que etapa está, o que fez
--   provas_interacao    o estado dos botões/modais da etapa atual
--   provas_tentativas   o histórico de tentativas (auditoria e estatística)
--   provas_titulos      catálogo de títulos (o que existe no jogo)
--   provas_titulos_user os títulos que cada jogador desbloqueou
--
-- O título EQUIPADO fica em `provas_progresso.equipped_title`, porque é uma
-- linha por jogador: não tem como equipar dois.

-- =========================================================
-- 1. Progresso
-- =========================================================

create table if not exists public.provas_progresso (
    user_id         text        primary key,
    current_stage   text        not null default 'P1',
    -- jogando | concluido
    status          text        not null default 'jogando',
    -- ["P1","P2",...] na ordem em que foram concluídas
    completed       jsonb       not null default '[]'::jsonb,
    -- {"P1": [1], "PR1": [1,2]} — dicas já desbloqueadas
    hints           jsonb       not null default '{}'::jsonb,
    -- título em uso, no lugar do nome nos bots integrados
    equipped_title  text,
    -- só o proprietário usa o sistema enquanto está em testes
    access          text        not null default 'owner',
    created_at      timestamptz not null default now(),
    updated_at      timestamptz not null default now()
);

-- Se a v13 já rodou antes com outro nome de coluna, garante as que faltam.
alter table public.provas_progresso
    add column if not exists equipped_title text;
alter table public.provas_progresso
    add column if not exists access text not null default 'owner';

create index if not exists idx_provas_progresso_status
    on public.provas_progresso (status);

-- =========================================================
-- 2. Estado das interações (botões e modais)
-- =========================================================

create table if not exists public.provas_interacao (
    user_id       text        primary key,
    stage_id      text        not null,
    -- a sequência de botões já clicada, em maiúsculas: "BD"
    sequence      text        not null default '',
    -- clique registrado desde a última mensagem enviada
    pending       text        not null default '',
    attempts      integer     not null default 0,
    -- o modal da etapa já foi validado?
    modal_done    boolean     not null default false,
    -- a etapa já foi liberada (F1 -> modal -> mapa)
    unlocked      boolean     not null default false,
    updated_at    timestamptz not null default now()
);

-- =========================================================
-- 3. Tentativas (histórico)
-- =========================================================

create table if not exists public.provas_tentativas (
    id          bigint generated always as identity primary key,
    user_id     text        not null,
    stage_id    text        not null,
    answer      text,
    correct     boolean     not null default false,
    kind        text        not null default 'text',  -- text | modal | sequence
    created_at  timestamptz not null default now()
);

create index if not exists idx_provas_tentativas_user
    on public.provas_tentativas (user_id, created_at desc);
create index if not exists idx_provas_tentativas_stage
    on public.provas_tentativas (stage_id);

-- =========================================================
-- 4. Catálogo de títulos
-- =========================================================

create table if not exists public.provas_titulos (
    slug        text        primary key,
    name        text        not null,
    description text        not null default '',
    origin      text        not null default '',
    created_at  timestamptz not null default now()
);

insert into public.provas_titulos (slug, name, description, origin)
values (
    'desbravador_da_ganancia',
    'Desbravador da Ganância',
    'Aquele que atravessou as memórias do passado, compreendeu os segredos do '
    'presente e desvendou os mistérios do futuro. Sua curiosidade despertou o '
    'interesse da própria Bruxa da Ganância.',
    'Provações da Echidna'
)
on conflict (slug) do nothing;

-- =========================================================
-- 5. Títulos por jogador
-- =========================================================

create table if not exists public.provas_titulos_user (
    user_id     text        not null,
    slug        text        not null,
    unlocked_at timestamptz not null default now(),
    origin      text        not null default 'Provações da Echidna',
    primary key (user_id, slug)
);

create index if not exists idx_provas_titulos_user_user
    on public.provas_titulos_user (user_id);

-- =========================================================
-- 6. Restrições
-- =========================================================
-- O bot acessa com a service_role, que ignora RLS. Sem RLS, a chave anônima
-- conseguiria ler o progresso de todo mundo se alguém a tivesse.

alter table public.provas_progresso    enable row level security;
alter table public.provas_interacao    enable row level security;
alter table public.provas_tentativas   enable row level security;
alter table public.provas_titulos      enable row level security;
alter table public.provas_titulos_user enable row level security;

revoke all on public.provas_progresso     from anon, authenticated;
revoke all on public.provas_interacao     from anon, authenticated;
revoke all on public.provas_tentativas    from anon, authenticated;
revoke all on public.provas_titulos       from anon, authenticated;
revoke all on public.provas_titulos_user  from anon, authenticated;

grant all on public.provas_progresso      to service_role;
grant all on public.provas_interacao      to service_role;
grant all on public.provas_tentativas     to service_role;
grant all on public.provas_titulos        to service_role;
grant all on public.provas_titulos_user   to service_role;

-- =========================================================
-- 7. Conferência
-- =========================================================
-- Depois de rodar, isto deve devolver cinco linhas:
--   select table_name from information_schema.tables
--   where table_schema = 'public' and table_name like 'provas_%';
