# Correção urgente — Rem & Ram AI V7

## Causa raiz confirmada

Os dispatchers de mensagens eram registrados com:

- `bot.event(_rem_message_dispatch)`
- `ram_bot.event(_ram_message_dispatch)`

O `discord.Client.event()` registra o evento usando o nome da função. Como os nomes eram `_rem_message_dispatch` e `_ram_message_dispatch`, não havia um handler registrado como `on_message` em nenhum dos clientes. Assim, os dois bots podiam autenticar, executar `on_ready` e aparecer online, mas o processamento de mensagens nunca era chamado.

## Correções implementadas

1. `main.py`
   - Registrado `on_message` corretamente e de forma independente para Rem e Ram.
   - Exceções não tratadas nos listeners agora geram log identificado por personagem.
   - Intents `guilds`, `messages` e `message_content` são definidos explicitamente em instâncias independentes.
   - `on_ready` imprime o estado dos intents de cada bot.
   - O gerenciador de tarefas fecha a coroutine duplicada quando uma tarefa de mesmo nome já está ativa.
   - Tarefas recebem nome e callback para registrar falhas/cancelamentos.
   - Logs de carregamento de contexto e geração de IA adicionados.

2. `bot_rem.py` e `bot_ram.py`
   - Logs para mensagem recebida, motivo de descarte, roteamento, preparação da memória, chamada de IA, envio e sucesso.
   - Erros do fluxo indicam a etapa em que ocorreram.
   - Mensagens sem conteúdo textual avisam para verificar o Message Content Intent no Developer Portal.
   - Regras de roteamento e participação seletiva da Ram foram preservadas.

3. `providers.py`
   - Logs mostram qual provedor está sendo tentado, quando é ignorado por cooldown e quando retorna resposta.
   - Erros de provedores têm credenciais conhecidas removidas antes de serem registrados.
   - Fallback e tempos de cooldown foram preservados.

4. `tests/test_discord_event_registration.py`
   - Novos testes verificam o registro real de `on_message` para os dois clientes.
   - Novo teste impede regressão do registro incorreto dos dispatchers.
   - Novo teste verifica que coroutines duplicadas são fechadas e que a tarefa ativa é reutilizada.

## Arquivos modificados/adicionados

- Modificado: `main.py`
- Modificado: `bot_rem.py`
- Modificado: `bot_ram.py`
- Modificado: `providers.py`
- Adicionado: `tests/test_discord_event_registration.py`
- Adicionado: `CORRECAO_URGENTE_V7.md`

## Testes executados

- `python -m compileall -q .` — aprovado.
- `python -m pytest -q` — 69 testes aprovados e 9 subtestes aprovados.
- `python -m unittest discover -s tests -v` — 69 testes aprovados.

Os testes de provedores existentes incluem fallback simulado de Gemini para Groq. Os novos testes cobrem registro dos eventos e gerenciamento de coroutines.

## Limites e passos externos

- Não foi possível conectar às contas reais do Discord: o ambiente de auditoria não tem `discord.py` instalado nem tokens das aplicações. Não foram solicitados nem alterados tokens.
- No Discord Developer Portal, habilite **Message Content Intent** nas duas aplicações (Rem e Ram).
- Confirme que os dois bots têm `View Channels`, `Read Message History` e `Send Messages` no canal configurado em `CHANNEL_NAME`.
- Confirme que as variáveis privadas de cada provedor e do Supabase estão presentes no host. O log “configurado” apenas indica que a variável existe; não comprova que a credencial/API está válida.
- Após o deploy, envie uma mensagem no canal configurado e confirme os logs `[EVENTO]`, `[MENSAGEM RECEBIDA]`, `[ROTEAMENTO]`, `[MEMÓRIA]`, `[IA]`, `[DISCORD]` e `[SUCESSO]`.
- Se houver falha, os logs identificarão se ocorreu no Supabase/memória, nos provedores ou no envio Discord.

## Integridade dos dados e funcionalidades

Nenhum SQL ou migração foi executado. Nenhuma tabela, registro, memória ou histórico foi apagado ou alterado pela auditoria. Personalidades, comandos, stickers, promessas, diários, relacionamentos, memória social, comunicação entre irmãs, status, fallback e variáveis de ambiente foram mantidos.

## Correção complementar após teste no Discord (03/12/2026)

Após a primeira versão corrigida entrar em execução, os logs confirmaram que os eventos `on_message` estavam funcionando. O erro seguinte foi:

`KeyError: 'capture_social_claims'`

Causa: `main.py` importa a função com o nome `capture_mentioned_social_claims`, e os handlers recebem `globals()` como contexto. Porém, `bot_rem.py` e `bot_ram.py` tentavam acessar a chave `capture_social_claims`, que não existia nesse contexto.

Correção aplicada: os dois handlers agora acessam `ctx["capture_mentioned_social_claims"]`, alinhado ao nome efetivamente importado em `main.py`. Foi acrescentado um teste de regressão para impedir divergência futura entre o nome importado e a chave consultada pelos dois bots.

Validação após a correção complementar:
- `python -m compileall -q .`: aprovado.
- `python -m pytest -q`: **70 testes aprovados + 9 subtestes**.
- `python -m unittest discover -s tests -q`: **70 testes aprovados**.

Nenhuma migração SQL ou alteração nos dados do Supabase foi necessária para corrigir este `KeyError`.
