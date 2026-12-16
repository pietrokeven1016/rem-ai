# Changelog — Rem & Ram AI

## v7 — convivência e continuidade

- Adicionado humor por horário/dia por meio de `presence_mood.py`, sem chamada extra de IA.
- Adicionado status dinâmico independente para Rem e Ram.
- Ativada a captura/consulta de memória social com atribuição de fonte e status de não verificado.
- Adicionado rastreamento de promessas por personagem e membro.
- Adicionados follow-ups determinísticos de promessas e comando de consulta por personagem.
- Adicionados diários privados separados por personagem, uma entrada diária cada.
- Adicionados recados bidirecionais Rem → Ram e Ram → Rem.
- Adicionado comando administrativo `!admin_relacoes`, com entrega de dados por DM.
- Adicionada variável `CHANNEL_NAME`, padrão `sala-da-rem`.
- Adicionadas variáveis `TIMEZONE`, `DIARY_HOUR` e `ADMIN_USER_IDS`.
- Separados handlers de cada conta, provedores, stickers, comandos, espontaneidade e memória comum em módulos próprios.
- Corrigido roteamento de saudações e vocativos dirigidos à Ram.
- Melhorada a resolução de promessas para evitar concluir assuntos diferentes por engano.
- Adicionada migração SQL aditiva para promessas e diários; nenhum dado antigo é apagado.

## v6 — relacionamento individual

- Perfis individuais de Rem e Ram por usuário.
- Classificação local de gentileza, provocação, insulto e desculpas.
- Reações diferentes para relações próximas, neutras, desgastadas e hostis.
- Fallback de quatro provedores preservado.
- Cooldowns de figurinhas independentes.

## v5 e anteriores

- Histórico e memórias individuais.
- Conversas entre irmãs.
- Sistema de recados.
- Menções espontâneas.
- Figurinhas nativas.
- Organização inicial das personalidades.

## Ajuste de permissões
- `!admin_relacoes` agora pode ser utilizado por qualquer membro do servidor, sem exigir permissão de administrador ou `ADMIN_USER_IDS`.
- O relatório continua sendo enviado por mensagem direta ao solicitante, sem publicar pontuações no canal.


## Atualização — Controle privado de relacionamentos

- Adicionado `!admin_relacoes ajustar` para modificar confiança, afinidade e irritação de Rem ou Ram.
- Alterações autorizadas exclusivamente para o ID Discord `928304614594449459`.
- Suporte a qualquer membro por menção/ID e ao próprio administrador usando `eu`.
- Ajustes incrementais positivos/negativos; persistência usa as funções existentes do Supabase e respeita o intervalo 0–100.
- A personalidade de cada personagem continua lendo seu próprio relacionamento, então Rem e Ram podem reagir de formas diferentes à mesma pessoa.
- Adicionados testes automatizados para autorização, ajuste individual, ajuste próprio e limites.

## Painel administrativo de memórias

- Adicionado o comando slash `/painel` na conta Discord da Rem, com autorização exclusiva para `928304614594449459`.
- Criado painel privado com seleção de personagem (Rem/Ram), seleção do usuário-alvo, cadastro, consulta, edição e exclusão de lembranças.
- Memórias administrativas persistidas em `sisters_shared_memory`, com chaves isoladas por personagem e usuário, sem nova migração.
- O contexto de cada personagem carrega somente as lembranças administrativas vinculadas ao usuário com quem ela está falando e as trata como acontecimentos já vividos na continuidade do roleplay.
- Mantida também a forma de texto `/painel` como alternativa ao slash command oficial.
