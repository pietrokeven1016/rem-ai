-- =====================================================================
-- Rem & Ram AI — endurecimento opcional de segurança
-- =====================================================================
-- Opcional. Não é necessário para o bot funcionar.
--
-- Já está tudo aplicado em `schema.sql` e `migracao_v7.sql`. Use este
-- arquivo apenas se o seu banco é antigo e você quer garantir, de forma
-- isolada, que nenhuma chave pública (`anon` / `authenticated`) consiga
-- ler os dados privados dos membros.
--
-- ATENÇÃO: se algum site, painel ou aplicativo seu usa a chave `anon`
-- para ler `user_relationships` ou a view `user_relationships_visualizacao`,
-- ele PARA de funcionar depois deste script. Confirme antes.
--
-- Seguro executar mais de uma vez.
-- =====================================================================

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
        if exists (
            select 1 from information_schema.tables
            where table_schema = 'public' and table_name = t
        ) then
            execute format('alter table public.%I enable row level security;', t);
            execute format('revoke all on public.%I from anon, authenticated;', t);
            execute format('grant all on public.%I to service_role;', t);
            raise notice 'Tabela %: RLS ligada, anon/authenticated revogados.', t;
        else
            raise notice 'Tabela %: não existe neste banco, ignorada.', t;
        end if;
    end loop;
end;
$$;

grant usage, select on all sequences in schema public to service_role;

-- A view de relacionamentos: respeita as permissões de quem consulta e
-- não expõe mais os dados por um caminho lateral à RLS das tabelas.
alter view public.user_relationships_visualizacao set (security_invoker = true);
revoke all on public.user_relationships_visualizacao from anon, authenticated;
grant select on public.user_relationships_visualizacao to service_role;

-- Fim do endurecimento opcional.
