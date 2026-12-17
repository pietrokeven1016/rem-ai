-- Migração v13 — a Provação: passado, presente e futuro
--
-- Aditiva e idempotente. Rodar no SQL Editor do Supabase, depois da v12.
--
-- Uma linha por pessoa. Guarda em que provação ela está, o que escolheu em
-- cada uma e o que ganhou ao terminar. A prova é uma vez só: depois de
-- passar, `completed_at` fica preenchido e ela não pode refazer para ganhar
-- a recompensa de novo.

create table if not exists public.echidna_provacao (
    user_id        text        primary key,
    current_trial  text,                                   -- passado | presente | futuro
    choices        jsonb       not null default '{}'::jsonb,  -- {"passado": "apagar", ...}
    started_at     timestamptz not null default now(),
    completed_at   timestamptz,
    -- A recompensa: uma pergunta que ela responde sem desviar.
    final_question_used boolean not null default false,
    final_question_asked_at timestamptz,
    updated_at     timestamptz not null default now()
);

create index if not exists idx_echidna_provacao_completed
    on public.echidna_provacao (completed_at);
