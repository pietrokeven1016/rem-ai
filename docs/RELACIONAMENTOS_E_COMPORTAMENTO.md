# Relacionamentos individuais — v7

## Princípio

Cada personagem mantém uma relação própria com cada membro. A relação de Rem com alguém não altera a relação de Ram com essa pessoa. Cada vínculo tem seis atributos independentes: confiança, afinidade, respeito, intimidade (conforto para conversas pessoais), irritação e admiração. O painel `/relacionamento` mostra o próprio vínculo do membro; os comandos administrativos permanecem restritos ao proprietário.

## Perfis comportamentais

| Estado interno | Rem | Ram |
|---|---|---|
| Neutro | Educada, reservada e observadora | Direta, reservada, com ironia leve quando cabe |
| Amigável | Mais calorosa, curiosa e espontânea | Mais à vontade, aceita brincadeiras e reconhece mérito |
| Próximo | Demonstra preocupação, carinho fraterno e humor leve, sem bajular | Provoca com humor seco, demonstra confiança e pode elogiar raramente |
| Desgastado | Formal, fria, menos disponível e firme | Curta, seca, menos paciente; sarcasmo mais evidente |
| Hostil | Polida, distante e claramente contrariada; estabelece limites | Visivelmente impaciente, respostas curtas e incisivas; encerra abuso sem humilhar |

Os estados são derivados dos seis campos:

- `trust_score`
- `affinity_score`
- `respect_score`
- `intimacy_score`
- `irritation_score`
- `admiration_score`

O `/relacionamento` mostra publicamente ao próprio membro que executou o comando os seis atributos do vínculo dele com aquela personagem. O membro não consegue consultar o vínculo de outras pessoas; o painel administrativo continua restrito ao proprietário. As transições não são degraus de amizade anunciados; são instruções internas para o modelo.

## Eventos reconhecidos sem chamada de IA

- Gentileza e agradecimentos comuns.
- Pedidos de desculpas com sinais de responsabilidade ou quando há irritação anterior.
- Insultos diretos à personagem.
- Rejeição explícita dirigida à personagem.
- Provocações leves com sinais de brincadeira ou dentro de relações próximas.
- Ofensas dirigidas à irmã, que podem ativar uma reação protetora.

O classificador ignora quando consegue reconhecer uma frase citada, negada ou claramente dirigida a terceiros. Mensagens ambíguas não devem produzir mudanças fortes. O objetivo é preferir não alterar a relação a punir uma brincadeira inocente.

## Ajustes graduais

| Evento | Confiança | Afinidade | Respeito | Intimidade | Irritação | Admiração |
|---|---:|---:|---:|---:|---:|---:|
| Ofensa leve | -2 | -1 | 0 | 0 | +5 | 0 |
| Ofensa moderada | -5 | -3 | -2 | 0 | +12 | 0 |
| Ofensa grave | -10 | -7 | -5 | -2 | +22 | 0 |
| Gentileza | +1 | +2 | +2 | +1 | -2 | 0 |
| Pedido de desculpas sincero | +4 | +2 | +1 | +1 | -12 | 0 |

Outros sinais como ajuda, promessa cumprida, atenção a preferências, conquista, conversa marcante e vulnerabilidade podem alterar os eixos de forma independente. O sistema não aumenta os valores por mensagens neutras.

Os valores são limitados ao intervalo 0–100. A irritação decai gradualmente com o tempo. Uma irritação de 12 ou confiança até 42 já produz um estado desgastado (reserva perceptível). O estado hostil exige irritação de 45 ou confiança até 25. Um marcador claro de brincadeira protege uma provocação leve/moderada isolada, desde que não haja repetição hostil. Esses estados não são exibidos aos membros.

## Ajuste administrativo

O comando proprietário `/admin_ajustar_relacao` permite selecionar qualquer uma das quatro personagens, um membro, um dos seis atributos e um delta com sinal. O armazenamento limita todos os valores a 0–100. O comando retorna o valor anterior, o novo valor e a diferença. O comando de texto legado `!admin_relacoes ajustar` também reconhece os seis atributos para Rem e Ram.

## Privacidade e armazenamento

- Rem continua escrevendo em `user_relationships`; Ram em `ram_user_relationships`; Echidna e Shaula usam suas tabelas próprias.
- O resumo guarda descrições gerais, não o texto literal do insulto.
- Memórias pessoais e sociais existentes não são apagadas pela atualização.
- Conversas públicas observadas pela Rem são armazenadas separadamente em `observed_conversations`, com autoria, IDs dos participantes e horário. Não são misturadas ao histórico de conversa direta e não são tratadas como fatos verificados.
- A tabela passiva é criada pela migração v21. Ela não altera nem elimina tabelas de memória anteriores.
- A intervenção pontual da irmã utiliza o relacionamento próprio dela com o membro, sem herdar o julgamento da irmã que respondeu primeiro.
- Nenhuma pontuação ou mecanismo interno deve ser mencionado ao membro.

## Limitações conhecidas

O classificador local usa padrões de português e contexto recente, não entendimento humano perfeito. Ironia, gírias novas ou frases ambíguas podem passar sem atualização. Isso é intencional: o sistema é conservador para evitar interpretar brincadeiras como agressões. Se uma classificação não for clara, a relação fica como está.

## Pedido espontâneo de namoro

O comando `/namorar` continua aceitando ou recusando com os limites normais de
interesse: 30 para Rem, Ram e Echidna; 35 para Shaula. Para a personagem tomar
a iniciativa, o interesse precisa chegar a 5 pontos acima desse limite (35 ou
40, respectivamente), além de cumprir os mesmos requisitos de confiança,
afinidade, irritação, disponibilidade e cooldowns. Não há mais sorteio de 50%:
a iniciativa é determinística e continua limitada a uma oferta por pessoa e
personagem. Registros antigos do sorteio aleatório são atualizados uma vez para
permitir a nova regra; isso pode conceder uma nova oportunidade a quem já tinha
um sorteio antigo registrado, mesmo que ele não tenha resultado em proposta.
