# Relacionamento avançado por personagem

## O que foi adicionado

Cada personagem mantém um vínculo separado com cada usuário, composto por seis eixos independentes:

- **Confiança**: quanto a personagem confia na pessoa.
- **Afinidade**: quanto gosta da convivência.
- **Respeito**: quanto valoriza opiniões e atitudes.
- **Intimidade**: somente conforto e abertura para conversas pessoais; não significa intimidade física nem obrigação de compartilhar informações.
- **Irritação**: incômodo recente, que pode diminuir gradualmente com o tempo.
- **Admiração**: quanto valoriza qualidades e conquistas.

Mensagens neutras continuam contando como interação, mas não elevam automaticamente afinidade ou os demais atributos. Os eixos mudam apenas quando o classificador identifica um sinal relacional claro. Conquistas, ajuda, promessas cumpridas, atenção a preferências, conversas marcantes, vulnerabilidade compartilhada, gentileza, desculpas e conflitos têm efeitos diferentes.

## Memórias e reações

Memórias emocionais continuam sendo armazenadas por personagem e ajudam a construir o contexto das conversas. Novos tipos incluem ajuda, promessa cumprida, interesse e conversa marcante. Conteúdo identificado como vulnerabilidade é resumido de forma genérica e o texto original não é persistido como `source_text`.

A reação a uma ausência de sete dias ou mais é específica para cada personagem: Rem pode demonstrar preocupação discreta; Ram pode fazer uma provocação curta quando há proximidade; Echidna demonstra curiosidade; Shaula pode reagir com entusiasmo proporcional ao vínculo. Nenhuma delas deve cobrar, culpar ou exigir explicações.

## Estágios

O estágio é calculado a partir dos atributos e de memórias positivas relevantes, não apenas do contador de mensagens: **Desconhecido**, **Conhecido**, **Convivência**, **Confiança** e **Vínculo especial**. Uma sequência longa de mensagens neutras não aumenta automaticamente os atributos nem promove a pessoa a um estágio de proximidade.

## Comando `/relacionamento`

Cada bot de personagem oferece `/relacionamento` a todos os membros do servidor: o comando aparece no menu slash de Rem, Ram, Echidna e Shaula sem exigir permissão administrativa. A resposta é privada/efêmera e mostra somente o vínculo de quem executou o comando: estágio, seis atributos em escala visual e algumas memórias marcantes/consequências. O comando público antigo `/relacao` foi removido. O proprietário também pode usar `/admin_relacionamento <membro>` em cada bot para abrir o mesmo painel visual daquele membro, em resposta privada.

## Migração obrigatória no Supabase

Antes de atualizar o bot, abra o SQL Editor do Supabase e execute uma única vez o arquivo `supabase/migracao_v20_relacionamento_avancado.sql`. A migração é aditiva e idempotente: acrescenta as três colunas novas (respeito, intimidade e admiração) às quatro tabelas de relacionamento e atualiza os tipos de memória aceitos, sem apagar linhas existentes.

Depois da migração, faça o deploy normal. Em uma instalação nova, execute `schema.sql` e as migrações necessárias para habilitar as personagens (incluindo v10 para Echidna e v18 para Shaula) e, ao final, execute também a v20 para acrescentar os três eixos às tabelas de relacionamento criadas por essas migrações. O `schema.sql` já inclui os novos campos de Rem e Ram.
