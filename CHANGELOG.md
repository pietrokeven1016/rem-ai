# Changelog — v6: relações individuais e comportamento contextual

## Relacionamentos por membro

- Criado `relationship_engine.py`, módulo local sem chamadas de rede, para classificar sinais claros de relação.
- Rem e Ram continuam usando tabelas independentes e podem ter opiniões/níveis de proximidade diferentes sobre o mesmo membro.
- Incluídos perfis distintos: neutro, amigável, próximo, desgastado e hostil.
- O perfil relacional entra nos prompts de resposta direta e de menção espontânea.
- Rem responde a relações ruins com polidez fria, distância e firmeza; Ram fica mais curta, seca e impaciente, sem virar agressora gratuita.
- Membros com boa relação recebem mais calor, naturalidade, humor e curiosidade.
- A irritação diminui gradualmente com o tempo; desculpas sinceras recuperam confiança aos poucos.

## Classificação local

- Retirada a chamada adicional de IA usada somente para classificar insultos/elogios.
- Classificação local para gentileza, pedidos de desculpas, insultos diretos, rejeição, provocações amistosas e ofensas contra a irmã.
- Frases citadas, negadas e claramente dirigidas a terceiros são ignoradas quando reconhecidas.
- Provocações leves em relações próximas ou com marcadores de brincadeira não reduzem automaticamente a relação.
- Padrões repetidos de ofensas deixam de ser tratados como brincadeira.
- Limiares de relacionamento ajustados: ofensas moderadas já produzem reserva perceptível, enquanto hostilidade exige padrão mais persistente.
- Marcadores explícitos de brincadeira protegem provocações leves/moderadas isoladas, mesmo no início da relação, sem proteger agressões graves ou repetidas.
- Resumos relacionais armazenam descrições gerais; não salvam o insulto literal.

## Personalidade

- Reforçada a reserva inicial de Ram e o fato de ela abrir espaço para confiança gradualmente.
- Reforçada a polidez pública de Rem, que pode conter observações mordazes e limites claros.
- Terceira pessoa pelo próprio nome reforçada como marca de voz, sem exigir repetição em toda frase.
- Os perfis dinâmicos nunca alteram o cânone, a linha do tempo alternativa ou o amor de Rem por Subaru.

## Banco e compatibilidade

- Nenhuma migração SQL.
- Nenhuma tabela/coluna nova.
- Normalização em memória de campos numéricos nulos em registros antigos das tabelas de relacionamento.
- Preservados dados existentes, relacionamentos, memórias de longo prazo, recados, fallback, figurinhas e fluxos espontâneos.

## Testes

- Compilação Python 3.13.5.
- 44 testes unitários aprovados (voz/cânone, relacionamento, `NULL` legado, memória compartilhada).
- Nenhum teste real com Discord, Supabase ou endpoints de IA de produção foi executado.

## Revisão final da camada de relacionamento

- Intervenções espontâneas da irmã agora recebem o relacionamento individual dela com o membro, sem copiar o perfil da irmã que respondeu primeiro.
- Ampliada a leitura de insultos/elogios em variações comuns do português e em referências diretas ao nome da personagem.
- Ofensas citadas, negadas ou dirigidas a terceiros não contam como agressões contra a personagem.
- O histórico de ofensas repetidas considera somente mensagens plausivelmente dirigidas à personagem ou à irmã.
- Mensagens direcionadas à Ram podem classificar insultos curtos sem pronome, pois o handler só entra nesse fluxo quando a pessoa chamou/respondeu/menção a Ram.
- Limiares ajustados: uma ofensa moderada produz reserva perceptível; hostilidade continua dependendo de repetição ou quebra mais séria de confiança.
- Testes ampliados para 44 casos automatizados.
