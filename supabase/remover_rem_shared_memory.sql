-- =====================================================================
-- Rem & Ram AI — remoção da tabela rem_shared_memory
-- =====================================================================
-- A tabela não era lida nem escrita por nenhum fluxo do bot: as funções
-- `get_shared_rem_memory` e `save_shared_rem_memory` de `memory.py` não
-- tinham chamador em lugar nenhum do código.
--
-- A memória compartilhada de verdade é `sisters_shared_memory`, usada para
-- recados entre as irmãs, episódios verificados e as lembranças do `/painel`.
--
-- ANTES DE EXECUTAR, confira o que existe na tabela:
--
--   select count(*) as total from public.rem_shared_memory;
--   select * from public.rem_shared_memory order by updated_at desc limit 20;
--
-- Se houver linhas e você quiser guardá-las, exporte antes pelo Table Editor
-- (Export as CSV). Depois rode este script.
--
-- Este script NÃO tem rollback: o drop apaga a tabela e o conteúdo.
-- =====================================================================

drop table if exists public.rem_shared_memory;

-- Fim.
