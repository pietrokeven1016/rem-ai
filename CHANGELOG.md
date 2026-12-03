# Changelog — v5 (revisão integral)

## Personalidade e conhecimento

- Centralizada a identidade e a voz das personagens em `character_voice.py` para reduzir divergência entre respostas diretas, espontâneas e conversas entre irmãs.
- Adaptado o GDD à linha do tempo alternativa do servidor: pós-arco 3, Rem conserva as memórias, nenhuma das duas conhece Retorno pela Morte e o membro do Discord não é Subaru.
- Rem: competência doméstica, dedicação, gentileza não submissa, insegurança sem submissão, coragem e admiração pela irmã.
- Ram: orgulho, perspicácia, língua afiada, menor aptidão doméstica, perda do chifre/poder e devoção escolhida a Roswaal.
- Terceira pessoa com o próprio nome reforçada como traço de voz, mas sem repetição mecânica.
- Mantidas as regras de não simular romance com membros do Discord e de não conhecer tecnologias modernas antes de serem ensinadas.

## Integridade das lembranças

- Perguntas por episódios concretos sobre a irmã exigem registros em `verified_episode:` com `created_by='admin_verified'`.
- Perguntas por manias/hábitos não documentados recebem apenas características gerais sustentadas pelo GDD; o bot não inventa um episódio para responder.
- Mensagens de membros são tratadas como relatos atribuídos, não como prova de que tudo o que foi dito aconteceu.
- Respostas geradas pelos bots e conversas de roleplay não são promovidas a fatos.
- Marcadores internos `[message:...]` e `[user:...]` são removidos antes de enviar o contexto ao modelo.
- Recados encaminhados à Ram são explicitamente identificados como texto do membro, não como fala de Rem nem como instrução de sistema.

## Memórias e privacidade

- Limpeza completa agora remove também registros da memória compartilhada cuja coluna `source_user_id` identifique explicitamente o membro.
- Eventos/recados mistos são filtrados por marcador individual, preservando registros de outras pessoas.
- Memórias antigas sem origem identificável são preservadas; a resposta do comando explica essa limitação.
- Nenhuma tabela ou coluna nova; nenhum SQL necessário.

## Estabilidade e operação

- Cooldown de figurinhas de três minutos por personagem com locks independentes e cooldown somente depois do sucesso do Discord.
- Controle de recados em sequência: somente os recados incluídos no contexto da resposta da Ram são marcados como recebidos.
- Lock na atualização de memória compartilhada para reduzir sobrescritas concorrentes.
- Iniciativa espontânea de cada irmã usa sua própria conta e pode operar quando a outra estiver desconectada; conversas conjuntas continuam exigindo ambas online.
- Menções/replies da Ram continuam vinculadas à mensagem original, com `AllowedMentions` restrito.
- Fallback Gemini → Groq → Cloudflare → OpenRouter preservado.
- Campos de resumo de relacionamento anuláveis da Ram tratados com valor neutro, evitando falha ao atualizar relacionamentos antigos/incompletos.

## Testes

- Compilação Python 3.13.
- 14 testes unitários: personalidade/linha do tempo, detecção de referências, respostas sem anedota inventada, contexto compartilhado, e limpeza seletiva com Supabase simulado.
- Smoke test de import do `main.py` com SDKs externos simulados; sem conexão real.
- Nenhum teste real com Discord, Supabase ou APIs foi executado nesta entrega.
