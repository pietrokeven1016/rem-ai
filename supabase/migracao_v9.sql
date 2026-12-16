-- Migração v9 — comandos de barra e interações divertidas
--
-- Aditiva e idempotente. Pode ser rodada mais de uma vez sem efeito colateral.
-- Rodar no SQL Editor do Supabase, no projeto do bot.

-- =========================================================
-- 1. Aniversário do membro
-- =========================================================
alter table if exists relationships
    add column if not exists birthday_month int,
    add column if not exists birthday_day int;

do $$
begin
    if not exists (
        select 1 from pg_constraint where conname = 'relationships_birthday_month_check'
    ) then
        alter table relationships
            add constraint relationships_birthday_month_check
            check (birthday_month is null or (birthday_month between 1 and 12));
    end if;
    if not exists (
        select 1 from pg_constraint where conname = 'relationships_birthday_day_check'
    ) then
        alter table relationships
            add constraint relationships_birthday_day_check
            check (birthday_day is null or (birthday_day between 1 and 31));
    end if;
end $$;

-- =========================================================
-- 2. Presentes (/presente)
-- =========================================================
create table if not exists gifts (
    id bigserial primary key,
    character text not null,
    user_id text not null,
    item text not null,
    note text default '',
    created_at timestamptz not null default now()
);

create index if not exists gifts_character_user_idx
    on gifts (character, user_id, created_at desc);

-- =========================================================
-- 3. Cooldown de comandos que gastam IA (/aposta, /carta)
-- =========================================================
create table if not exists command_cooldowns (
    user_id text not null,
    command text not null,
    character text not null default 'rem',
    last_used_at timestamptz not null default now(),
    primary key (user_id, command, character)
);

create index if not exists command_cooldowns_last_used_idx
    on command_cooldowns (last_used_at desc);

-- =========================================================
-- 4. Conferência
-- =========================================================
-- Rode depois para confirmar:
--
-- select column_name from information_schema.columns
-- where table_name = 'relationships' and column_name like 'birthday%';
--
-- select table_name from information_schema.tables
-- where table_schema = 'public'
--   and table_name in ('gifts', 'command_cooldowns')
-- order by table_name;
