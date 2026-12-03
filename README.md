# Rem & Ram AI — Discord bots

Projeto com dois clientes `discord.py` independentes no mesmo processo Python: Rem e Ram.

## Requisitos

- Python 3.13
- `requirements.txt`
- Aplicações Discord com Message Content Intent ativado no Developer Portal
- Bots com permissão para ler/enviar mensagens e ler o histórico do canal configurado
- Permissão para enviar stickers do servidor
- Projeto Supabase com as tabelas usadas por `memory.py` e `memory_ram.py`

## Configuração

Configure as variáveis no painel de hospedagem. Nunca coloque chaves no GitHub:

- `DISCORD_TOKEN`
- `RAM_DISCORD_TOKEN`
- `GEMINI_API_KEY`
- `GROQ_API_KEY`
- `CLOUDFLARE_API_TOKEN`
- `CLOUDFLARE_ACCOUNT_ID`
- `OPENROUTER_API_KEY`
- `SUPABASE_URL`
- `SUPABASE_SECRET_KEY`

Opcionalmente, os modelos podem ser escolhidos por `GEMINI_MODEL`, `GROQ_MODEL`, `CLOUDFLARE_MODEL` e `OPENROUTER_MODEL`.

`SUPABASE_SECRET_KEY` deve ser uma chave exclusivamente de backend. Nunca a coloque em código executado no navegador ou a compartilhe em canais públicos.

## Instalação e execução

```bash
python -m pip install -r requirements.txt
python main.py
```

Os dois bots são iniciados no mesmo processo. Uma falha ao iniciar um cliente é registrada sem cancelar o outro cliente.

## Canal

O nome de canal configurado atualmente é `sala-da-rem`. Ajuste `CHANNEL_NAME` em `main.py` caso o servidor use outro nome.

## Comandos existentes

Rem:

- `!limpar_memoria` — inicia a confirmação de limpeza dos dados individuais da Rem.
- `!confirmar_limpeza` — confirma a limpeza dentro de dois minutos.
- `!cancelar_limpeza` — cancela a operação.
- `!rem_sem_mencoes` — desativa menções espontâneas da Rem.
- `!rem_aceitar_mencoes` — permite menções espontâneas da Rem.

Ram:

- `!ram_limpar_memoria` — inicia a confirmação de limpeza dos dados individuais da Ram.
- `!ram_confirmar_limpeza` — confirma a limpeza dentro de dois minutos.
- `!ram_cancelar_limpeza` — cancela a operação.
- `!ram_sem_mencoes` — desativa menções espontâneas da Ram.
- `!ram_aceitar_mencoes` — permite menções espontâneas da Ram.

## Memória

O histórico recente fica limitado a 60 registros por usuário/personagem. A consolidação de longo prazo busca mensagens do usuário posteriores ao marcador `updated_at` da memória e ocorre a cada seis mensagens recebidas. Em caso de falha na consolidação, o código tenta novamente na próxima mensagem, sem avançar o marcador.

A memória é consolidada a partir das mensagens do próprio usuário, mantendo separados os dados de Rem e Ram. Memórias sociais e compartilhadas existentes foram preservadas.

## Stickers

A resposta do modelo inclui um objeto JSON com `message` e `use_sticker`. O código decide qual ID pode ser enviado para cada personagem, confirma que o sticker está disponível no cache do bot e envia o sticker nativo depois da mensagem. Há cooldown independente de dez minutos por personagem. Se o envio do sticker falhar, a resposta de texto permanece enviada.

Os IDs configurados são os stickers do servidor informados pelo administrador do projeto. Ambos os bots precisam estar no servidor e ter permissão de enviar mensagens.

## Migração Supabase

O arquivo `supabase_migration.sql` é uma migração aditiva de segurança e consistência. Ela revoga acesso de `anon` e `authenticated` às tabelas usadas somente pelo backend, protege a view de relacionamentos e adiciona restrições `CHECK` ausentes para Ram. Ela não cria nem apaga tabelas ou registros.

Revise o SQL antes de executar. Se o projeto também tiver um frontend que acessa diretamente essas tabelas com a chave anon/authenticated, esse acesso deixará de funcionar e deverá ser redesenhado com políticas RLS específicas.

## Logs importantes

Procure por mensagens com estes prefixos:

- `[INICIALIZAÇÃO]` — estado independente de cada cliente Discord.
- `[STICKER]` — cache, permissão ou falha ao enviar figurinha.
- `[PING]` — iniciativas espontâneas com cooldown e opt-out.
- `Memória da Rem/Ram atualizada` — consolidação da memória de longo prazo.
- `Erro no evento de mensagem` — falha na rotina de resposta.

## Limitações desta versão

Esta atualização não implementa ainda diários privados estruturados, promessas com vencimento, aniversários, enquetes, reações automáticas, imagens das personagens, comandos administrativos com lista de administradores, nem um painel de inspeção de memórias. Esses recursos exigem definição de permissões/dados e serão adicionados sem misturar memórias individuais.


### Modelo padrão do Cloudflare

O projeto usa `@cf/meta/llama-3.1-8b-instruct-fast` como padrão. O identificador antigo `@cf/meta/llama-3.1-8b-instruct` foi descontinuado pelo catálogo atual do Workers AI. É possível sobrescrever o modelo pela variável `CLOUDFLARE_MODEL`.


### Ajustes de fallback (3 de dezembro de 2026)

- Cloudflare usa `/ai/v1/chat/completions`, endpoint compatível com a API OpenAI documentado pela Cloudflare.
- OpenRouter recebe `reasoning_effort=none` e um piso de 512 tokens para reduzir respostas vazias causadas por orçamento consumido integralmente em raciocínio.
- Nenhuma variável de ambiente nova é necessária.


## Reset seletivo do histórico de conversa

Os comandos abaixo apagam somente o histórico recente entre o usuário que os executa e a personagem indicada:

- `!rem_resetar_conversa`: apaga as linhas desse usuário em `conversation_history`.
- `!ram_resetar_conversa`: apaga as linhas desse usuário em `ram_conversation_history`.

Esses comandos **não** apagam `user_memory`, `ram_user_memory`, relacionamentos, memórias sociais ou memória compartilhada entre as irmãs. Não exigem SQL nem confirmação adicional. Devem ser enviados no canal configurado em `CHANNEL_NAME`.

Para reiniciar a conversa com as duas personagens, execute os dois comandos separadamente.


## Revisão de personalidade e diagnóstico de figurinhas

A versão atual refina a caracterização de Rem e Ram com base nos perfis oficiais e nos acontecimentos até o arco 3. A premissa alternativa do projeto (Rem mantém consciência e memórias) foi preservada. Consulte `REVISAO_PERSONALIDADE.md`.

Os logs `[STICKER]` agora distinguem quando a IA escolheu não enviar, quando o provedor não produziu o JSON exigido e quando o Discord recusou o envio. Consulte `STICKER_DIAGNOSTICO.md`.
