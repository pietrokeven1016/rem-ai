# Auditoria técnica e escopo — Rem & Ram AI v6

## Arquitetura preservada

- Um processo Python com duas instâncias `discord.Client` independentes.
- Dois módulos de memória: `memory.py` (Rem) e `memory_ram.py` (Ram).
- Módulo de personalidade compartilhado `character_voice.py`.
- Novo módulo puro `relationship_engine.py` (sem Supabase, Discord ou provedores).
- Fallback Gemini → Groq → Cloudflare → OpenRouter preservado.
- Históricos separados por personagem e usuário.
- Memórias individuais separadas e relações individuais separadas.

## Auditoria por área

| Área | Situação na v6 | Observação |
|---|---|---|
| Personalidade Rem/Ram | Implementada | Base comum e perfis separados; GDD adaptado à realidade alternativa pós-arco 3 |
| Voz conforme relação | Implementada | Contexto relacional específico anexado nas respostas diretas e menções espontâneas |
| Memória individual Rem | Preservada | `user_memory` e histórico existente |
| Memória individual Ram | Preservada | `ram_user_memory` e histórico existente |
| Relação individual Rem | Aprimorada | `user_relationships` |
| Relação individual Ram | Aprimorada | `ram_user_relationships` |
| Classificação emocional | Substituída | Regras locais, sem chamada de IA extra; conserva contexto e é conservadora com brincadeiras |
| Memória social | Preservada | Não é automaticamente promovida a fato |
| Memória compartilhada | Preservada | Episódios específicos continuam exigindo chave/autor verificado |
| Recados Rem → Ram | Preservados | Marcados como recebidos somente quando inseridos no prompt |
| Conversas entre irmãs | Preservadas | Continua com limites e proteção contra ciclos |
| Menções espontâneas | Preservadas | Cooldowns e opt-out existentes |
| Menção/resposta da Ram | Preservada | Reply nativo ao Discord e menção controlada |
| Figurinhas nativas | Preservadas | Cooldown separado de três minutos; decisão e envio isolados |
| Fallback de provedores | Preservado | Nenhum provedor removido |
| Inicialização dupla | Preservada | Exceções de cada cliente são isoladas |
| Supabase | Sem migração | Nenhuma tabela ou coluna nova |

## Problema encontrado e corrigido

Na v5, os indicadores de confiança/afinidade/irritação já existiam, mas a atualização dependia de uma lista curta de palavras-chave e de uma segunda chamada de IA para classificar o contexto. Variações como `vc é muito chata`, agradecimentos e provocações podiam passar sem efeito, e a classificação consumia cotas de provedores.

Na v6:

- A classificação fica em `relationship_engine.py` e é determinística para casos claros.
- Brincadeiras leves em relações próximas são tratadas com cuidado.
- Insultos repetidos deixam de ser considerados apenas brincadeira.
- Desculpas sinceras reduzem irritação e recuperam confiança gradualmente.
- Perfis de comportamento são diferentes por personagem e por usuário.
- Não se apaga nenhum dado de relacionamento ou memória existente.

## Compatibilidade com o esquema fornecido

As tabelas e colunas usadas já existem no Supabase do projeto. Foram conferidos os campos:

- `user_relationships`: `user_id`, `trust_score`, `affinity_score`, `irritation_score`, `relationship_summary`, `updated_at`, `display_name`, `interaction_count`, entre outros.
- `ram_user_relationships`: os mesmos campos relacionais, com possibilidade de `NULL` em scores antigos.

A leitura agora normaliza `NULL` numéricos para valores neutros em memória antes de calcular o perfil. Nenhuma atualização DDL é necessária.

## Verificação executada

- `py_compile` em `main.py`, `memory.py`, `memory_ram.py`, `character_voice.py` e `relationship_engine.py`.
- 44 testes unitários passaram em Python 3.13.5.
- Testes do mecanismo de relacionamento cobrem insulto direto, ofensa à irmã, menção direta, brincadeira, repetição, elogios, pedidos de desculpas, citações, negações, perfis distintos e limiares de desgaste/hostilidade.
- Teste de importação de `main.py` com SDKs externos simulados e verificação manual da estrutura dos históricos por papel para os formatos Chat Completions e Gemini.
- Testes simulados verificam tratamento de `NULL` nas duas tabelas de relacionamento.
- Testes de memória compartilhada preexistentes continuam passando.

## O que não foi validado em produção

Não foram executados testes autenticados com Discord real, Supabase real, Gemini, Groq, Cloudflare ou OpenRouter. A compilação e os testes unitários não garantem que permissões externas, cotas de API, disponibilidade do sticker ou comportamento do modelo hospedado funcionem em produção.

## Limitações e próximos aprimoramentos

- A classificação local não entende toda ironia ou gíria. Em casos ambíguos, prefere manter a relação inalterada.
- Diários privados, promessas formais, aniversários, reações automáticas e recados Ram → Rem continuam fora do escopo implementado.
- A view `user_relationships_visualizacao` com privilégios `anon`/`authenticated` observados na auditoria anterior merece revisão de segurança separada; esta atualização não altera permissões do banco.
