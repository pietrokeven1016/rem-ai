-- OPCIONAL e sem rollback.
--
-- Só serve para quem rodou a "v14" da versão alternativa, que criava as tabelas
-- character_world_events e character_world_state. O bot atual usa world_events
-- e world_state e não lê as antigas. Confira o conteúdo antes de apagar:
--
--   select * from public.character_world_events order by created_at desc;
--   select * from public.character_world_state;
--
-- Se houver algo que você queira manter, cadastre no painel (/painel >
-- Continuidade global) antes de apagar.

drop table if exists public.character_world_events;
drop table if exists public.character_world_state;
