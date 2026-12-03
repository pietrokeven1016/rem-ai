# Rem & Ram AI — revisão integral v5

Projeto de fã com duas contas de Discord independentes (Rem e Ram), executadas no mesmo processo Python. A versão mantém os quatro provedores em fallback e usa Supabase para históricos, memórias individuais, relacionamentos e uma pequena camada compartilhada entre as irmãs.

> Este projeto não é oficial nem afiliado aos criadores de Re:Zero. As personagens e o universo pertencem aos respectivos titulares.

## Arquivos necessários para executar

Mantenha estes arquivos juntos na raiz do repositório:

- `main.py` — dois clientes Discord, geração de respostas, fallback, tarefas espontâneas, figurinhas e comandos.
- `memory.py` — histórico, memória pessoal e relacionamento da Rem.
- `memory_ram.py` — histórico, memória pessoal e relacionamento da Ram; memória compartilhada e recados.
- `character_voice.py` — identidade, personalidade, regras de conhecimento e detecção segura de perguntas sobre a irmã. **É obrigatório**, pois `main.py` importa este módulo.
- `requirements.txt` — dependências Python.

Os documentos Markdown e a pasta `tests/` são auxiliares. Não coloque tokens ou arquivos `.env` no GitHub.

## Requisitos

- Python 3.13
- `discord.py==2.7.1`
- Dependências listadas em `requirements.txt`
- Supabase já configurado com as tabelas existentes do projeto

## Variáveis de ambiente

Configure no painel da hospedagem os nomes abaixo. Nunca grave valores de chaves no repositório:

- `DISCORD_TOKEN`
- `RAM_DISCORD_TOKEN`
- `GEMINI_API_KEY`
- `GROQ_API_KEY`
- `CLOUDFLARE_API_TOKEN`
- `CLOUDFLARE_ACCOUNT_ID`
- `OPENROUTER_API_KEY`
- `SUPABASE_URL`
- `SUPABASE_SECRET_KEY`

Opcionais: `GEMINI_MODEL`, `GROQ_MODEL`, `CLOUDFLARE_MODEL`, `OPENROUTER_MODEL`.

## Personalidade e linha do tempo

A base comportamental fica em `character_voice.py`. A arquitetura compartilha regras de identidade, mas mantém personalidade separada para cada personagem.

A linha do tempo deste servidor é uma realidade alternativa depois do arco 3:

- A Baleia Branca e Petelgeuse foram derrotados.
- Rem manteve todas as lembranças e continua ativa.
- Nenhuma das duas conhece o Retorno pela Morte.
- Nenhuma delas viveu acontecimentos posteriores ao arco 3.
- O membro do Discord não é Subaru; o amor de Rem por Subaru não é transferido a usuários.
- Conhecimentos modernos precisam ser ensinados dentro da conversa.

Mensagens de usuários são registradas como o que a pessoa escreveu, não como confirmação automática de que toda alegação é verdadeira. Respostas de IA e conversas de roleplay não se tornam lembranças factuais.

## Provedores

Ordem mantida:

1. Gemini
2. Groq
3. Cloudflare Workers AI
4. OpenRouter

Falhas e limites ativam cooldown por provedor. Chamadas são executadas fora do event loop do Discord e protegidas por um lock global para evitar concorrência excessiva na hospedagem limitada. As APIs reais precisam ser verificadas nos logs da hospedagem; testes locais não comprovam disponibilidade de cota.

## Comandos

### Rem

- `!rem_resetar_conversa` — apaga somente o histórico recente de Rem com o membro; preserva memória permanente e relacionamento.
- `!limpar_memoria` — inicia confirmação para apagar histórico, memória pessoal e relacionamento de Rem.
- `!confirmar_limpeza` — confirma a limpeza iniciada por `!limpar_memoria`.
- `!cancelar_limpeza` — cancela a confirmação.
- `!rem_sem_mencoes` / `!rem_aceitar_mencoes` — controla as iniciativas espontâneas da Rem.

### Ram

- `!ram_resetar_conversa` — apaga somente o histórico recente de Ram com o membro; preserva memória permanente e relacionamento.
- `!ram_limpar_memoria` — inicia confirmação para apagar histórico, memória pessoal e relacionamento de Ram.
- `!ram_confirmar_limpeza` — confirma a limpeza iniciada por `!ram_limpar_memoria`.
- `!ram_cancelar_limpeza` — cancela a confirmação.
- `!ram_sem_mencoes` / `!ram_aceitar_mencoes` — controla as iniciativas espontâneas da Ram.

As limpezas completas também removem contribuições compartilhadas identificadas com o ID do membro. Linhas antigas sem identificação de autor são preservadas para não apagar dados de outras pessoas; o próprio bot informa essa limitação.

## Recursos preservados e limites

- Dois bots no mesmo processo, com início e tratamento de falhas separados.
- Resposta da Rem no canal configurado; Ram participa seletivamente quando mencionada, chamada pelo nome, respondendo a uma mensagem dela ou recebendo comando `!ram_`.
- A resposta da Ram cita a mensagem original e permite a notificação do autor sem liberar menções arbitrárias.
- Históricos individuais separados; 60 linhas mantidas no banco e até seis mensagens anteriores fornecidas ao modelo.
- Memória pessoal resumida individual e relacionamentos independentes.
- Recados de membros encaminhados à Ram por Rem; o sistema não implementa ainda um canal simétrico de recados Ram→Rem.
- Conversas privadas/públicas e intervenções entre irmãs com cooldowns e limites; uma conversa conjunta exige as duas contas online.
- Figurinhas nativas do servidor: Rem `1578094972199108618`; Ram `1578094452109611141`. Cooldown de três minutos por personagem; a IA decide se pede a figurinha, e o código controla a validação e o envio.
- Episódios concretos sobre a irmã só podem ser apresentados como lembrança se houver registro explicitamente verificado (`memory_key` começando com `verified_episode:` e `created_by='admin_verified'`). Sem registro, o bot não inventa a anedota.

Ainda não são recursos completos: diários privados separados, memória formal de promessas, aniversários, enquetes, reações automáticas, status personalizados, envio contextual de imagens, painel administrativo e integração das tabelas de relatos sociais às respostas.

## Supabase

Esta versão não requer nova tabela, coluna, índice nem migração SQL. Ela aproveita as tabelas existentes. Não execute SQL de versões anteriores sem rever permissões e impacto; esta entrega não altera o banco.

A view `user_relationships_visualizacao` foi vista anteriormente com RLS desligado e permissões amplas para `anon`/`authenticated`. Esta versão não modifica essa view. Restrinja o acesso no Supabase se ela não precisar ser pública.

## Testes locais

Na raiz do projeto:

```bash
python -m py_compile main.py memory.py memory_ram.py character_voice.py
python -m unittest discover -s tests -v
```

Os testes cobrem regras de personalidade, identificação da irmã, perguntas sobre episódios/manias sem lembrança verificada e limpeza seletiva de memórias compartilhadas usando banco simulado. Não conectam ao Discord, Supabase ou APIs reais.

## Deploy na FadeHost

1. Faça backup do repositório atual.
2. Copie os cinco arquivos de runtime para a raiz do repositório, incluindo `character_voice.py`.
3. Envie também `README.md` e documentos auxiliares, se desejar.
4. Faça commit/push e redeploy pelo painel da hospedagem.
5. Confira os logs de inicialização das duas contas, provedor que gerou a resposta e eventos `[STICKER]`, `[IRMÃS]` e `[PING]`.

Não é necessário apagar memória, alterar variáveis ou executar SQL para esta versão.
