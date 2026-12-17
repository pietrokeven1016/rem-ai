-- Migração v9 — comandos de barra e interações divertidas
--
-- Aditiva e idempotente. Pode ser rodada mais de uma vez sem efeito colateral.
-- Rodar no SQL Editor do Supabase, no projeto do bot.
--
-- CORREÇÃO: as tabelas de relação têm nomes próprios por personagem:
--   user_relationships      (Rem)
--   ram_user_relationships  (Ram)
-- Não existe uma tabela chamada "relationships".

-- =========================================================
-- 1. Aniversário do membro (nas duas tabelas de relação)
-- =========================================================
alter table if exists public.user_relationships
    add column if not exists birthday_month int,
    add column if not exists birthday_day int;

alter table if exists public.ram_user_relationships
    add column if not exists birthday_month int,
    add column if not exists birthday_day int;

-- As constraints são criadas só se a tabela existir, para o script nunca falhar.
do $$
begin
    if to_regclass('public.user_relationships') is not null then
        if not exists (select 1 from pg_constraint
                       where conname = 'user_relationships_birthday_month_check') then
            alter table public.user_relationships
                add constraint user_relationships_birthday_month_check
                check (birthday_month is null or birthday_month between 1 and 12);
        end if;
        if not exists (select 1 from pg_constraint
                       where conname = 'user_relationships_birthday_day_check') then
            alter table public.user_relationships
                add constraint user_relationships_birthday_day_check
                check (birthday_day is null or birthday_day between 1 and 31);
        end if;
    end if;

    if to_regclass('public.ram_user_relationships') is not null then
        if not exists (select 1 from pg_constraint
                       where conname = 'ram_user_relationships_birthday_month_check') then
            alter table public.ram_user_relationships
                add constraint ram_user_relationships_birthday_month_check
                check (birthday_month is null or birthday_month between 1 and 12);
        end if;
        if not exists (select 1 from pg_constraint
                       where conname = 'ram_user_relationships_birthday_day_check') then
            alter table public.ram_user_relationships
                add constraint ram_user_relationships_birthday_day_check
                check (birthday_day is null or birthday_day between 1 and 31);
        end if;
    end if;
end $$;

-- =========================================================
-- 2. Presentes (/presente)
-- =========================================================
create table if not exists public.gifts (
    id bigserial primary key,
    character text not null,
    user_id text not null,
    item text not null,
    note text default '',
    created_at timestamptz not null default now()
);

create index if not exists gifts_character_user_idx
    on public.gifts (character, user_id, created_at desc);

-- =========================================================
-- 3. Cooldown de comandos que gastam IA (/aposta, /carta)
-- =========================================================
create table if not exists public.command_cooldowns (
    user_id text not null,
    command text not null,
    character text not null default 'rem',
    last_used_at timestamptz not null default now(),
    primary key (user_id, command, character)
);

create index if not exists command_cooldowns_last_used_idx
    on public.command_cooldowns (last_used_at desc);

-- =========================================================
-- 4. Conferência (rode depois, deve devolver 4 linhas + 2 tabelas)
-- =========================================================
-- select table_name, column_name from information_schema.columns
-- where table_schema = 'public'
--   and column_name in ('birthday_month', 'birthday_day')
-- order by table_name, column_name;
--
-- select table_name from information_schema.tables
-- where table_schema = 'public'
--   and table_name in ('gifts', 'command_cooldowns')
-- order by table_name;
