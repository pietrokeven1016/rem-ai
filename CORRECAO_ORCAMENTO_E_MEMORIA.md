# Correção de orçamento de IA e fachadas de memória

## Alterações

- Removido o bloqueio por limite diário interno de chamadas de IA. `feature_budget.py` mantém apenas contadores informativos por funcionalidade.
- Variáveis antigas `BUDGET_*_DAILY` são ignoradas e não precisam ser apagadas do painel do host.
- `providers.py` continua usando o contador, mas ele nunca bloqueia uma chamada por volume diário. O fallback e os cooldowns temporários dos provedores foram preservados.
- Adicionadas as delegações `close_open_threads` e `expire_old_threads` em `memory.py` e `memory_ram.py`. A fachada da Echidna já tinha essas funções.
- Nenhuma migração SQL é necessária; nenhuma tabela ou dado do Supabase foi alterado.

## Limites externos

A ausência de limite diário interno não elimina as cotas e políticas dos serviços externos. Gemini, Groq, Cloudflare e OpenRouter ainda podem responder com rate limit, quota esgotada, crédito insuficiente ou falhas temporárias. O bot tentará os outros provedores conforme a ordem e os cooldowns já configurados.

## Redeploy

1. Substitua o código no repositório/host pelo conteúdo desta versão.
2. Preserve os tokens do Discord, as chaves dos provedores e as credenciais do Supabase já configuradas. Não publique esses segredos no repositório.
3. Mantenha o comando de inicialização que já estava configurado para o projeto (o ponto de entrada do código é `main.py`).
4. Faça o redeploy/reinício do serviço. Não execute migrações SQL para esta correção.
5. Após iniciar, teste uma mensagem nos canais configurados para Rem e Ram e confira os logs. O esperado é aparecer `[IA] Tentando provedor ...` e `[IA] Resposta recebida do provedor ...`, sem `[ORÇAMENTO] Limite diário atingido`.
6. Se houver falha, verifique mensagens de cota/rate limit dos provedores e confirme que pelo menos uma chave de API válida está configurada.

## Validação local desta alteração

- `python -m compileall -q .` concluído sem erros de sintaxe.
- Teste isolado de 1.000 chamadas: todas liberadas mesmo com variáveis antigas `BUDGET_*_DAILY` definidas.
- Verificada a existência e a delegação das funções de encerrar/expirar assuntos nas fachadas Rem, Ram e Echidna, usando cliente Supabase simulado.
- A suíte pytest não pôde ser coletada neste ambiente porque a dependência `discord.py` não está instalada.
