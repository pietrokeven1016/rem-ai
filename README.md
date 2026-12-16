# Rem & Ram AI — v7

Projeto de fã com duas contas independentes de Discord (Rem e Ram), executadas no mesmo processo Python. A v7 acrescenta humor/status por horário, memória social atribuída, acompanhamento de promessas, diários privados por personagem e recados bidirecionais.

## Arquivos principais

- `main.py` — composição e inicialização dos dois bots.
- `bot_rem.py` / `bot_ram.py` — handlers separados por conta.
- `providers.py` — Gemini, Groq, Cloudflare e OpenRouter com fallback.
- `memory.py` / `memory_ram.py` — fachadas das memórias individuais.
- `memory_store.py` — implementação comum parametrizada.
- `character_voice.py` — identidade e personalidade.
- `relationship_engine.py` — classificação local de relacionamentos.
- `social_memory.py` — relatos sociais atribuídos.
- `promises.py` — promessas e follow-ups.
- `diary.py` — diários privados.
- `presence_mood.py` — humor e status por horário, sem chamada extra de IA.
- `stickers.py` — envio nativo de stickers e cooldowns independentes.
- `spontaneous.py` — conversas, pings e follow-ups agendados.
- `commands.py` / `admin_memory_panel.py` — comandos administrativos e painel interativo de memórias.
- `routing.py` — roteamento de chamadas à Ram.
- `tests/` — 91 testes locais (pytest ou unittest).
- `supabase/` — esquema e migrações do banco, versionados.

## Variáveis obrigatórias

- `DISCORD_TOKEN`
- `RAM_DISCORD_TOKEN`
- `SUPABASE_URL`
- `SUPABASE_SECRET_KEY`
- Pelo menos um provedor: `GEMINI_API_KEY`, `GROQ_API_KEY`, `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`, ou `OPENROUTER_API_KEY`.

## Variáveis opcionais

- `CHANNEL_NAME` — padrão `sala-da-rem`.
- `TIMEZONE` — padrão `America/Sao_Paulo`.
- `DIARY_HOUR` — padrão `23` (hora local para gerar diário).
- `ADMIN_USER_IDS` — IDs Discord com acesso aos comandos administrativos, separados por vírgula. Se vazio, vale o proprietário padrão do código.
- `GEMINI_MODEL` — padrão `gemini-3.1-flash-lite`.
- `GROQ_MODEL` — padrão `openai/gpt-oss-20b`.
- `CLOUDFLARE_MODEL` — padrão `@cf/meta/llama-3.1-8b-instruct-fast`.
- `OPENROUTER_MODEL` — padrão `openrouter/free`.

Nunca coloque valores secretos no GitHub.

## Supabase — obrigatório antes do deploy

O esquema agora está versionado na pasta `supabase/`:

| Arquivo | Quando usar |
|---|---|
| `supabase/schema.sql` | Projeto novo, do zero: cria as 12 tabelas, a view, os triggers e a segurança. |
| `supabase/migracao_v7.sql` | Projeto já existente: aditivo, cria promessas e diários, garante colunas e restrições 0–100. Não apaga nada. |
| `supabase/seguranca_opcional.sql` | Opcional, para bancos antigos: revoga `anon`/`authenticated` de tudo. |

Execute o arquivo indicado no **SQL Editor** do Supabase. Todos são idempotentes. Detalhes em `supabase/README.md`.

## Modelos e fallback

Ordem: Gemini → Groq → Cloudflare Workers AI → OpenRouter. Cooldowns locais: 15 min para rate limit/quota; 60 min para falha de autenticação; 3 min para outras falhas. Cooldowns reiniciam quando o processo é reiniciado.

## Recursos principais

- Memória e histórico separados por personagem.
- Relacionamentos individuais por usuário.
- Memória social com origem e status não verificado.
- Promessas com lembrete e resolução por assunto.
- Diário privado diário por personagem.
- Humor por horário e status dinâmico.
- Figurinhas nativas, cooldown de 3 minutos por personagem.
- Menções espontâneas, conversas entre as irmãs e intervenções ocasionais.
- Recados Rem → Ram e Ram → Rem.
- `!admin_relacoes` restrito à administração (consulta e ajuste); relatório enviado por DM.

## Comandos

Rem:
- `!rem_resetar_conversa`
- `!limpar_memoria` → `!confirmar_limpeza` / `!cancelar_limpeza`
- `!rem_sem_mencoes` / `!rem_aceitar_mencoes`
- `!minhas_promessas`

Ram:
- `!ram_resetar_conversa`
- `!ram_limpar_memoria` → `!ram_confirmar_limpeza` / `!ram_cancelar_limpeza`
- `!ram_sem_mencoes` / `!ram_aceitar_mencoes`
- `!ram_minhas_promessas`

Admin (somente os IDs de `ADMIN_USER_IDS`):
- `/painel` — comando slash da conta Rem que abre o painel privado de memórias. Também aceita a mensagem de texto `/painel` como alternativa. Na primeira inicialização, a publicação do comando global pode levar alguns minutos para aparecer no Discord.
  - Selecione Rem ou Ram, defina o ID do usuário-alvo, adicione lembranças e liste/edite/exclua os registros.
  - Cada registro é salvo no Supabase separado por personagem e usuário. A personagem correspondente recebe esses fatos como acontecimentos já vividos na continuidade do roleplay.
  - O padrão do usuário-alvo é você mesmo (`928304614594449459`). Para outra pessoa, informe o ID Discord dela.
- `!admin_relacoes [@membro ou ID]` — consulta por DM. Restrita à administração, porque expõe dados privados de outra pessoa.
- `!admin_relacoes ajustar @membro rem confianca +20` — ajuste manual, também só para a administração.
- Atributos: `confianca`, `afinidade`, `irritacao`; valores com sinal, como `+15` ou `-10`.
- Personagem: `rem` ou `ram`. Use `eu` no lugar do membro para ajustar seu próprio relacionamento.
- Os valores são limitados a 0–100 e salvos na tabela individual de cada personagem no Supabase.
- As lembranças do `/painel` usam a tabela `sisters_shared_memory`.

O reset de conversa remove apenas o histórico curto da personagem com o autor. A limpeza completa remove os dados pessoais e o relacionamento daquele membro com aquela personagem, além de registros atribuídos que possam ser identificados com segurança.

## Testes

Com Python 3.13 e dependências instaladas (`pip install -r requirements.txt`):

```bash
python -m compileall -q .
python -m pytest -q
python -m unittest discover -s tests -v
```

Estado atual: **91 testes aprovados** (4 warnings de depreciação do discord.py). Isso não substitui teste com Discord, Supabase e provedores reais.

Os testes rodam sem tokens e sem banco: os módulos de memória são simulados. O pacote `tzdata` é obrigatório no Windows e em contêineres mínimos, senão `ZoneInfo("America/Sao_Paulo")` falha.

## Documentação complementar

- `DOCUMENTACAO_COMPLETA_V7.md` — visão técnica extensa de arquitetura, variáveis, modelos, memória, Supabase e funcionalidades.
- `supabase/README.md` — esquema do banco, tabelas e como executar cada script.
- `MIGRACAO_SUPABASE_V7.md` — como executar e entender a migração.
- `CHANGELOG.md` — resumo das alterações.
- `docs/` — auditorias, diagnósticos e notas de correção (histórico).
- `docs/ANALISE_CODIGO_2026-12.md` — análise externa do código com os problemas encontrados.

## Linha do tempo

Realidade alternativa depois do arco 3 de Re:Zero. Rem manteve suas memórias; nenhuma das irmãs conhece o Retorno pela Morte; o membro do Discord não é Subaru.

Este é um projeto de fã, não oficial.
