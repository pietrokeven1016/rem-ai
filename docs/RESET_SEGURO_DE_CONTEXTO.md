# Reset seguro de contexto — Rem & Ram

Esta atualização **não apaga memórias persistentes**. Ela impede que respostas antigas geradas pelos bots sejam tratadas como fatos.

## Preservado
- `user_memory` e `ram_user_memory`
- `user_relationships` e `ram_user_relationships`
- `social_memory` e `ram_social_memory`
- `rem_shared_memory`
- Todas as linhas de `sisters_shared_memory`, inclusive recados pendentes

## O que os comandos de conversa limpam
- `!rem_resetar_conversa`: somente `conversation_history` do membro que executou
- `!ram_resetar_conversa`: somente `ram_conversation_history` desse membro

## Correção desta versão
O histórico compartilhado antigo continha mensagens humanas junto com respostas geradas por Rem/Ram. Como respostas de modelos podem inventar detalhes, o código agora remove o trecho `| Rem: ...` / `| Ram: ...` ao ler eventos antigos e não grava respostas de bot como fatos novos. Transcrições privadas/públicas geradas também deixam de ser inseridas no prompt de conversas diretas com membros.

Não é necessário executar SQL. Para iniciar uma conversa recente limpa sem perder lembranças, execute no Discord os dois comandos de reset de conversa, um de cada vez.
