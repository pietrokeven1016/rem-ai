# Changelog — versão 3

- Reforçada a motivação pessoal de Ram para servir Roswaal, sem reduzir sua lealdade a relação de patrono.
- Incluída orientação explícita para responder perguntas sobre Rem com intimidade natural de irmã.
- Incluída função `build_turn_voice_guidance()` para detectar perguntas de opinião, alternativas/motivos, provocações amistosas e perguntas sobre a irmã.
- A orientação contextual é adicionada às respostas diretas de Rem e Ram sem novas chamadas de IA ou consultas ao Supabase.
- Preservados cooldown de sticker de 3 minutos, menção de resposta da Ram, provedores, fallback, tabelas e memórias.
- Nenhuma migração SQL é necessária.
