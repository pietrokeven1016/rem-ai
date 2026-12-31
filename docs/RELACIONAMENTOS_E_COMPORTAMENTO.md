# Relacionamentos individuais — v6

## Princípio

Cada personagem mantém uma relação própria com cada membro. A relação de Rem com alguém não altera a relação de Ram com essa pessoa. Não há painel de pontos para o membro: confiança, afinidade e irritação são dados internos usados para modular a voz.

## Perfis comportamentais

| Estado interno | Rem | Ram |
|---|---|---|
| Neutro | Educada, reservada e observadora | Direta, reservada, com ironia leve quando cabe |
| Amigável | Mais calorosa, curiosa e espontânea | Mais à vontade, aceita brincadeiras e reconhece mérito |
| Próximo | Demonstra preocupação, carinho fraterno e humor leve, sem bajular | Provoca com humor seco, demonstra confiança e pode elogiar raramente |
| Desgastado | Formal, fria, menos disponível e firme | Curta, seca, menos paciente; sarcasmo mais evidente |
| Hostil | Polida, distante e claramente contrariada; estabelece limites | Visivelmente impaciente, respostas curtas e incisivas; encerra abuso sem humilhar |

Os estados são derivados dos campos atuais:

- `trust_score`
- `affinity_score`
- `irritation_score`

O código não expõe as pontuações ao membro. As transições não são degraus de amizade anunciados; são apenas instruções internas para o modelo.

## Eventos reconhecidos sem chamada de IA

- Gentileza e agradecimentos comuns.
- Pedidos de desculpas com sinais de responsabilidade ou quando há irritação anterior.
- Insultos diretos à personagem.
- Rejeição explícita dirigida à personagem.
- Provocações leves com sinais de brincadeira ou dentro de relações próximas.
- Ofensas dirigidas à irmã, que podem ativar uma reação protetora.

O classificador ignora quando consegue reconhecer uma frase citada, negada ou claramente dirigida a terceiros. Mensagens ambíguas não devem produzir mudanças fortes. O objetivo é preferir não alterar a relação a punir uma brincadeira inocente.

## Ajustes graduais

| Evento | Confiança | Afinidade | Irritação |
|---|---:|---:|---:|
| Ofensa leve | -2 | -1 | +5 |
| Ofensa moderada | -5 | -3 | +12 |
| Ofensa grave | -10 | -7 | +22 |
| Gentileza | +1 | +2 | -2 |
| Pedido de desculpas sincero | +4 | +2 | -12 |

Os valores são limitados ao intervalo 0–100. A irritação decai gradualmente com o tempo. Uma irritação de 12 ou confiança até 42 já produz um estado desgastado (reserva perceptível). O estado hostil exige irritação de 45 ou confiança até 25. Um marcador claro de brincadeira protege uma provocação leve/moderada isolada, desde que não haja repetição hostil. Esses estados não são exibidos aos membros.

## Privacidade e armazenamento

- Não há tabela nova nem migração.
- Rem continua escrevendo em `user_relationships`; Ram em `ram_user_relationships`.
- O resumo guarda descrições gerais, não o texto literal do insulto.
- Memórias pessoais e sociais não são apagadas pela atualização.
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
