# Auditoria completa do projeto Rem & Ram AI — v5

## Escopo

Revisão estática dos arquivos Python entregues, dos caminhos de geração direta e espontânea, dos módulos de memória e do esquema Supabase compartilhado anteriormente pelo usuário. A auditoria não inclui acesso autenticado ao Discord, Supabase real ou chaves de provedores.

## Matriz de funcionalidades

| Funcionalidade | Estado | Observações |
|---|---|---|
| Personalidade individual da Rem | Implementado | Definição central em `character_voice.py`, carregada pelas respostas e fluxos espontâneos. |
| Personalidade individual da Ram | Implementado | Voz própria: orgulho, perspicácia, ironia, devoção a Roswaal e vínculo protetor com Rem. |
| Linha do tempo AU pós-arco 3 | Implementado | Rem manteve memória; nenhuma conhece Retorno pela Morte; sem experiências posteriores. |
| Memória pessoal da Rem | Parcial | `user_memory` resume dados partilhados pelo usuário; até 1500 caracteres e consolidação periódica. Não é diário estruturado. |
| Memória pessoal da Ram | Parcial | Mesmo desenho, em tabela própria (`ram_user_memory`). |
| Histórico individual | Implementado | Tabelas separadas; até 60 registros no banco e até seis mensagens anteriores usadas como contexto. |
| Relacionamento Rem–usuário | Implementado | Confiança, afinidade, irritação e resumo, separados por ID do Discord. |
| Relacionamento Ram–usuário | Implementado | Tabela própria; leituras de valores nulos tratadas com padrões neutros. |
| Memória compartilhada das irmãs | Parcial | Usa `sisters_shared_memory`; eventos e recados são filtrados por procedência. Registros antigos sem autor não são promovidos a fatos. |
| Memória própria da Rem (`rem_shared_memory`) | Parcial | Somente chaves `verified:` e `canon:` entram como contexto confiável; registros legados ficam preservados, mas não viram fatos automaticamente. |
| Proteção contra lembranças inventadas | Parcial/fortalecida | Episódios concretos exigem chave `verified_episode:` e `created_by='admin_verified'`; manias não documentadas usam apenas traços gerais confirmados. Modelos ainda podem errar em assuntos não reconhecidos pelo classificador. |
| Memória social Rem | Parcial | Funções para registrar/consultar relatos não verificados; não é uma fonte factual direta na geração. |
| Memória social Ram | Parcial | Mesmo estado em `ram_social_memory`. |
| Conversa pública entre irmãs | Implementado com limites | Exige ambas online, começa após inatividade, cooldown e limite máximo de 20 mensagens; pode encerrar antes. |
| Conversa privada entre irmãs | Parcial | Roleplay interno guardado para evitar repetição; não constitui diário factual. |
| Intervenção ocasional da outra irmã | Implementado com limites | Chance baixa, cooldown e envio pela conta própria da irmã. |
| Recados para Ram via Rem | Implementado | Mensagens explicitamente direcionadas a Ram; até dois recados pendentes e consumo apenas dos incluídos na resposta. |
| Recados Ram→Rem | Não implementado | Não existe fluxo simétrico. |
| Menções espontâneas da Rem | Implementado com critérios | Consentimento, relacionamento, interação mínima, cooldown por pessoa e global. |
| Menções espontâneas da Ram | Implementado com critérios | Fluxo independente, mesmos requisitos gerais com janela própria. |
| Resposta seletiva da Ram | Implementado | Menção direta, resposta à mensagem dela, chamada pelo nome ou comando `!ram_`. |
| Resposta em reply da Ram | Implementado no código | Usa `message.reply`, `mention_author=True` e `AllowedMentions` restrito ao autor respondido. Requer teste no Discord real. |
| Figurinhas nativas | Implementado no código | IDs exclusivos, decisão JSON da IA, envio após texto e cooldown de 3 minutos por personagem com lock. Requer teste real de permissões e IDs. |
| Fallback de IA | Implementado no código | Gemini → Groq → Cloudflare → OpenRouter; cooldown por provedor. Disponibilidade/cotas exigem verificação ao vivo. |
| Inicialização dos dois bots | Implementado no código | Clientes independentes no mesmo processo e tratamento de falha de inicialização por cliente. |
| Comandos de histórico | Implementado | `!rem_resetar_conversa` e `!ram_resetar_conversa` preservam memória permanente. |
| Limpeza total individual | Implementado com limite documentado | Exige confirmação; remove histórico, memória, relação, relatos sociais e contribuições compartilhadas identificáveis. Entradas antigas sem autor são preservadas para não apagar outros membros. |
| Preferência de menções | Implementado | Comandos `!rem_sem_mencoes`, `!rem_aceitar_mencoes`, `!ram_sem_mencoes`, `!ram_aceitar_mencoes`. |
| Reações automáticas | Não implementado | Sem regra/handler próprio. |
| Aniversários | Não implementado | Não há calendário de datas pessoais. |
| Enquetes | Não implementado | Não há participação automática em polls. |
| Status personalizados | Não implementado | Presença estática/sem rotina de atividade contextual. |
| Envio contextual de imagens | Não implementado | Sem catálogo/fonte de imagens e sem decisão contextual. |
| Diário pessoal de cada irmã | Não implementado | Conversas privadas não equivalem a diário independente. |
| Pensamentos privados persistentes | Não implementado | Não há armazenamento separado por personagem para pensamentos que não foram compartilhados. |
| Promessas e acompanhamento futuro | Não implementado | Memória textual pode resumir projetos, mas não existe agenda estruturada ou scheduler de promessas. |
| Administração avançada de memórias | Não implementado | Não há painel/commands de leitura, verificação ou curadoria por administrador. |

## Problemas corrigidos nesta revisão

1. Respostas geradas não são aceitas como prova factual para episódios do passado.
2. Mensagens humanas no canal são tratadas como o que a pessoa disse, não como prova automática de que sua alegação é verdadeira.
3. IDs internos `[message:...]` e `[user:...]` são removidos antes do contexto chegar ao modelo.
4. Perguntas sobre manias/hábitos sem registro recebem fatos gerais sustentados pelo GDD, sem anedota inventada.
5. Recados são identificados como mensagem do membro encaminhada por Rem, não como fala dela.
6. A limpeza completa remove registros compartilhados explicitamente atribuídos ao ID do membro e contribuições marcadas em linhas; mantém legado sem atribuição.
7. Locks protegem escrita de eventos/recados compartilhados e envio concorrente de stickers.
8. Campos de resumo de relacionamento que podem conter NULL no esquema da Ram agora usam fallback neutro.
8. O consumo de recados marca apenas a cópia efetivamente incluída no prompt da Ram.

## Compatibilidade Supabase

A estrutura informada pelo usuário contém as chaves primárias necessárias para `upsert` em `user_memory(user_id)`, `ram_user_memory(user_id)`, `user_relationships(user_id)`, `ram_user_relationships(user_id)`, `rem_shared_memory(memory_key)` e `sisters_shared_memory(memory_key)`. As tabelas de histórico têm `id` identity/primary key e as colunas utilizadas pelo código. Nenhuma migração é necessária nesta entrega.

A view `user_relationships_visualizacao` apareceu anteriormente com RLS desativado e grants para `anon` e `authenticated`. Esta entrega não modifica a view nem suas permissões; a configuração deve ser revisada no painel Supabase.

## Desempenho e hospedagem

- Histórico limitado, contexto de modelo reduzido a seis turnos.
- Polling espontâneo de 10 em 10 minutos; cooldowns de várias horas.
- Um único lock global para evitar chamadas simultâneas excessivas aos provedores.
- Supabase síncrono em rotinas de eventos deve ser executado por `asyncio.to_thread`.
- Duas contas Discord compartilham o mesmo processo; conversa entre irmãs exige ambas conectadas, mas o loop de ping usa a conta que estiver online.
- Não foram adicionados serviços, workers externos ou dependências novas além do módulo local `character_voice.py`.

## Verificações realizadas

- `py_compile` em `main.py`, `memory.py`, `memory_ram.py` e `character_voice.py` sob Python 3.13.
- 14 testes unitários executados com sucesso.
- Smoke test de importação do `main.py` com SDKs externos simulados; nenhuma API/Discord/Supabase real foi chamada.
- ZIP validado após geração.

## Limitações da verificação

Não houve conexão real com Discord, provedores de IA, Supabase ou FadeHost. Portanto, envio de stickers, permissões, rate limits, autenticação, RLS, latência e disponibilidade dos modelos ainda devem ser testados na hospedagem. A aprovação sintática e dos testes unitários não equivale a teste end-to-end.
