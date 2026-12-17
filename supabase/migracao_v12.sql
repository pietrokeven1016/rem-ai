-- Migração v12 — o /questionar: perguntas de Re:Zero por dificuldade
--
-- Aditiva e idempotente. Rodar no SQL Editor do Supabase, no projeto do bot,
-- depois da v11.
--
-- Uma linha por pessoa: quantas acertou, quantas errou, qual a dificuldade
-- atual e qual pergunta está aberta esperando resposta.

create table if not exists public.echidna_quiz (
    user_id       text        primary key,
    difficulty    text        not null default 'facil',   -- facil | media | dificil
    correct       integer     not null default 0,
    wrong         integer     not null default 0,
    streak        integer     not null default 0,          -- acertos seguidos
    best_streak   integer     not null default 0,
    asked_question text,                                   -- a pergunta aberta
    asked_at      timestamptz,
    updated_at    timestamptz not null default now()
);

-- A mesma pergunta não volta para a mesma pessoa enquanto ela não esgotar a
-- lista: o histórico fica em json (ids das perguntas já feitas).
alter table public.echidna_quiz
    add column if not exists seen jsonb not null default '[]'::jsonb;

create index if not exists idx_echidna_quiz_difficulty
    on public.echidna_quiz (difficulty);
