-- v22: marcador persistente para as quatro mensagens de Ano Novo 2027.
-- A migração é aditiva: não altera romance_state nem tabelas de memória.
create table if not exists public.scheduled_event_deliveries (
    event_key text not null,
    character text not null check (character in ('rem', 'ram', 'echidna', 'shaula')),
    status text not null default 'pending'
        check (status in ('pending', 'sending', 'sent', 'failed')),
    user_id text,
    discord_message_id text,
    claimed_at timestamptz,
    sent_at timestamptz,
    last_error text not null default '',
    updated_at timestamptz not null default now(),
    primary key (event_key, character)
);

alter table public.scheduled_event_deliveries enable row level security;
revoke all on public.scheduled_event_deliveries from anon, authenticated;
grant all on public.scheduled_event_deliveries to service_role;

create index if not exists idx_scheduled_event_deliveries_status
    on public.scheduled_event_deliveries (event_key, status);
