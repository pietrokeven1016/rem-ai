# Auditoria funcional — Rem & Ram AI v7

| Área | Estado | Observação |
|---|---|---|
| Dois clientes Discord no mesmo processo | Implementado | Inicialização separada com wrappers de erro |
| Roteamento Rem/Ram | Implementado | Chamada pelo nome, menção e reply direto |
| Personalidade | Implementado | Base comum centralizada em `character_voice.py`, instruções por turno |
| Provedores | Implementado | Gemini, Groq, Cloudflare e OpenRouter com fallback |
| Memória de curto prazo | Implementado | Até 60 registros por usuário/personagem |
| Memória de longo prazo | Implementado | Resumo pessoal por personagem, atualização por lote |
| Relacionamentos | Implementado | Pontuações independentes, classificador local |
| Memória social | Integrada parcialmente | Relatos atribuídos e não verificados entram no contexto quando há menção explícita; veracidade não é confirmada automaticamente |
| Humor por horário | Implementado | Linha no prompt, sem chamada de IA adicional |
| Status dinâmico | Implementado | Discord presence atualizada a cada 30 min |
| Promessas | Implementado após SQL v7 | Detecção heurística, tabela própria, follow-up e resolução por assunto |
| Diários privados | Implementado após SQL v7 | Uma entrada diária por personagem, uma geração lógica por dia |
| Recados Rem → Ram | Implementado | Chave compartilhada `sisters_message_to_ram` |
| Recados Ram → Rem | Implementado | Chave compartilhada `sisters_message_to_rem` |
| Figurinhas | Implementado | Envio nativo, IDs próprios, cooldown 180s |
| Conversa pública das irmãs | Implementado | Aguarda idle, até 20 falas e pode encerrar naturalmente |
| Conversa privada/intervenções | Implementado com limites | Chance e cooldown globais |
| `!admin_relacoes` | Implementado | Disponível para todos; resultado enviado por DM |
| Exportação de memórias | Não implementado | Sem painel de exportação |
| Verificação automática de rumores | Não implementado | Relatos permanecem atribuídos e não verificados |
| Painel web de administração | Não implementado | Consulta é feita via comando DM |

## Problemas corrigidos nesta rodada

- Saudações como “boa noite Ram” e “bom dia Ram” são reconhecidas como chamadas à Ram, evitando resposta indevida da Rem.
- Recados para as irmãs possuem chaves separadas e são marcados como lidos somente quando incluídos no contexto da resposta.
- Diário e promessas ficam em tabelas próprias, sem reutilizar a memória pessoal.
- A resolução de promessas não marca vários assuntos como concluídos a partir de uma frase genérica; quando há múltiplas promessas, exige correspondência de assunto.
- `!minhas_promessas` e `!ram_minhas_promessas` são comandos separados.
- Memórias sociais preservam quem relatou e quem foi mencionado; o modelo é instruído a atribuir a origem e não tratar rumor como fato.

## Limitações relevantes

- A detecção de promessas usa expressões e datas conhecidas; não compreende toda formulação em português.
- A classificação de memória social é baseada em padrões e depende de menção de usuário do Discord.
- As observações diárias temporárias ficam na RAM do processo até a geração do diário e podem ser perdidas se o processo reiniciar antes.
- O conteúdo dos diários não é uma gravação objetiva do servidor: é uma impressão de personagem limitada ao contexto fornecido.
- Os testes locais não substituem teste com tokens, Discord e Supabase reais.
