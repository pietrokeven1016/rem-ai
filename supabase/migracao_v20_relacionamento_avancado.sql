-- Migração v20 — evolução do vínculo por personagem.
-- ADITIVA e idempotente: não apaga tabelas nem dados existentes.
-- Execute no SQL Editor do Supabase antes do redeploy do bot.

-- 1) Seis eixos independentes em cada relacionamento individual.
do $$
declare
    tabela text;
begin
    foreach tabela in array array[
        'user_relationships',
        'ram_user_relationships',
        'echidna_user_relationships',
        'shaula_user_relationships'
    ] loop
        if to_regclass('public.' || tabela) is not null then
            execute format('alter table public.%I add column if not exists respect_score integer not null default 50', tabela);
            execute format('alter table public.%I add column if not exists intimacy_score integer not null default 20', tabela);
            execute format('alter table public.%I add column if not exists admiration_score integer not null default 0', tabela);

            execute format('alter table public.%I drop constraint if exists %I', tabela, tabela || '_respect_range');
            execute format('alter table public.%I add constraint %I check (respect_score between 0 and 100) not valid', tabela, tabela || '_respect_range');
            execute format('alter table public.%I drop constraint if exists %I', tabela, tabela || '_intimacy_range');
            execute format('alter table public.%I add constraint %I check (intimacy_score between 0 and 100) not valid', tabela, tabela || '_intimacy_range');
            execute format('alter table public.%I drop constraint if exists %I', tabela, tabela || '_admiration_range');
            execute format('alter table public.%I add constraint %I check (admiration_score between 0 and 100) not valid', tabela, tabela || '_admiration_range');
        end if;
    end loop;
end $$;

-- 2) Permite registrar memórias emocionais de ajuda, promessas cumpridas,
-- atenção a preferências e conversas marcantes para as quatro personagens.
do $$
begin
    if to_regclass('public.emotional_memories') is not null then
        alter table public.emotional_memories
            drop constraint if exists emotional_memories_character_check,
            drop constraint if exists emotional_memories_kind_check;
        alter table public.emotional_memories
            add constraint emotional_memories_character_check
                check (character in ('rem', 'ram', 'echidna', 'shaula')) not valid,
            add constraint emotional_memories_kind_check
                check (kind in ('afeto', 'ofensa', 'desculpa', 'vulnerabilidade',
                                'orgulho', 'decepcao', 'brincadeira', 'ajuda',
                                'promessa_cumprida', 'interesse', 'conversa_marcante')) not valid;
    end if;
end $$;

-- 3) Garante que as tabelas de consequências e assuntos aceitam as quatro
-- personagens, mesmo em instalações que ainda não executaram a v18.
do $$
declare
    tabela text;
    restricao record;
begin
    foreach tabela in array array['lasting_consequences', 'open_threads'] loop
        if to_regclass('public.' || tabela) is not null then
            for restricao in
                select conname from pg_constraint
                where conrelid = to_regclass('public.' || tabela)
                  and contype = 'c'
                  and pg_get_constraintdef(oid) ilike '%character%'
            loop
                execute format('alter table public.%I drop constraint %I', tabela, restricao.conname);
            end loop;
            execute format(
                'alter table public.%I add constraint %I check (character in (''rem'', ''ram'', ''echidna'', ''shaula'')) not valid',
                tabela, tabela || '_character_check'
            );
        end if;
    end loop;
end $$;

do $$
declare
    tabela text;
begin
    foreach tabela in array array[
        'user_relationships',
        'ram_user_relationships',
        'echidna_user_relationships',
        'shaula_user_relationships'
    ] loop
        if to_regclass('public.' || tabela) is not null then
            execute format(
                'comment on column public.%I.intimacy_score is %L',
                tabela,
                'Conforto e abertura para conversas pessoais; não representa intimidade física.'
            );
        end if;
    end loop;
end $$;

-- Conferência rápida após executar:
-- select column_name from information_schema.columns
-- where table_schema='public' and table_name='user_relationships'
--   and column_name in ('respect_score','intimacy_score','admiration_score');
