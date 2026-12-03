# Rem & Ram AI — v6 (relacionamentos individuais)

Projeto de fã com duas contas independentes de Discord (Rem e Ram), executadas no mesmo processo Python.

## Arquivos obrigatórios para a FadeHost/GitHub

Envie para a raiz do repositório:

- `main.py`
- `memory.py`
- `memory_ram.py`
- `character_voice.py`
- `relationship_engine.py` **(novo e obrigatório)**
- `requirements.txt`

O diretório `tests/` é recomendado para manter os testes automatizados no GitHub. Os arquivos Markdown são documentação opcional.

## O que mudou na v6

- Sistema de relacionamento por personagem e por usuário, usando as duas tabelas existentes (`user_relationships` e `ram_user_relationships`).
- Perfil relacional é incluído nas respostas diretas, menções espontâneas e intervenções da irmã que entra na conversa; cada uma usa sua própria relação com o membro.
- Avaliação local de sinais claros de gentileza, pedido de desculpas, provocação amistosa, insulto direto e desrespeito à irmã, com reconhecimento de mensagens por menção e variações comuns de português.
- Mensagens citadas, negadas ou dirigidas a terceiros são ignoradas pelo classificador local quando reconhecíveis.
- Relações positivas recebem mais calor e familiaridade; relações desgastadas recebem reserva; hostilidade repetida produz respostas mais frias/curtas e limites claros.
- Pedidos de desculpas melhoram a relação gradualmente, sem apagar o histórico emocional.
- Rem e Ram nunca compartilham pontuações ou atitudes automaticamente: cada uma usa sua própria tabela.
- A classificação relacional não faz uma segunda chamada de IA, reduzindo consumo de tokens e dependência de provedores.
- Tratamento de campos `NULL` antigos nas duas tabelas de relacionamento.
- Mantidos fallback de quatro provedores, memórias permanentes, histórico, comandos existentes, recados, conversas espontâneas, menção da Ram e figurinhas com cooldown de três minutos.

## Como o relacionamento muda

| Sinal reconhecido | Efeito gradual |
|---|---|
| Gentileza/agradecimento | Aumenta um pouco a afinidade e reduz irritação |
| Pedido de desculpas sincero | Recupera parte da confiança e reduz irritação |
| Provocação leve em amizade ou com sinais de brincadeira | Não penaliza automaticamente |
| Ofensa direta | Reduz confiança/afinidade e aumenta irritação conforme a gravidade |
| Ofensa repetida à irmã | A personagem pode ficar mais protetora e a relação com o membro piora |

Os valores são internos. As personagens não devem mencionar números, níveis ou pontuação.

## Banco de dados

**Não é necessária migração SQL na v6.** O código usa as tabelas e colunas já existentes:

- Rem: `user_relationships`, `conversation_history`, `user_memory`, `social_memory`, `rem_shared_memory`.
- Ram: `ram_user_relationships`, `ram_conversation_history`, `ram_user_memory`, `ram_social_memory`.
- Memória compartilhada: `sisters_shared_memory`.

Nenhuma tabela ou coluna nova foi criada.

## Variáveis de ambiente

Mantenha as variáveis já configuradas na hospedagem:

`DISCORD_TOKEN`, `RAM_DISCORD_TOKEN`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `OPENROUTER_API_KEY`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`.

Nunca coloque tokens/chaves no GitHub.

## Atualização

1. Faça backup do repositório atual.
2. Substitua os seis arquivos obrigatórios pelos desta versão.
3. Confira que `relationship_engine.py` foi enviado para a raiz do repositório ao lado de `main.py`.
4. Faça commit/push.
5. Execute o redeploy na FadeHost.
6. Confira os logs `[RELAÇÃO]`, `[STICKER]`, `[IRMÃS]` e as mensagens de inicialização.

Não use os comandos de limpeza de memória para instalar a v6. Os registros existentes devem ser preservados.

## Testes locais

Com Python 3.13 e as dependências instaladas:

```bash
python -m py_compile main.py memory.py memory_ram.py character_voice.py relationship_engine.py
python -m unittest discover -s tests -v
```

Os testes não substituem um teste online no Discord, Supabase e APIs reais. A v6 foi verificada estaticamente e com testes locais/simulados, não com as credenciais de produção.

## Contexto narrativo

O servidor usa uma realidade alternativa depois do arco 3 de Re:Zero: a Baleia Branca e Petelgeuse foram derrotados, Rem manteve suas memórias e nenhuma das irmãs conhece o Retorno pela Morte. O membro do Discord não é Subaru.

Este é um projeto de fã, não oficial.
