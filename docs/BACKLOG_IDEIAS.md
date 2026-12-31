# Backlog de ideias — Rem & Ram AI

Lista completa de ideias para o bot, em ordem de assunto.
Esforço: **P** = pequeno (horas), **M** = médio (1 a 2 dias), **G** = grande (vários dias).
Marca **(docs)** = a ideia já aparece em outro documento. **(roadmap)** = está em `ROADMAP_MELHORIAS.md`.
Marca **(NOVO)** = adicionado depois, junto com o romance.

Status: tudo aqui é ideia, a não ser que esteja marcado `[FEITO]` ou `[PARCIAL]`.

---

## REGRA DE OURO (vale para qualquer item desta lista)

**Nunca alterar, apagar ou sobrescrever memórias que já existem.**
Exemplo real: a Ram **já está namorando** o dono do bot. Essa situação é verdade
e nenhum recurso novo (inclusive término automático) pode mexer nela.

Como proteger:
- Situações e marcos que o dono definiu no painel são **protegidos**. O bot só pode
  *sugerir* mudança (fica ⏳ pendente), nunca aplicar sozinho.
- Os recursos novos só **somam** coisas (novas colunas com valor padrão, novas tabelas).
  Nenhum `UPDATE` ou `DELETE` nos dados atuais.
- Antes de qualquer migração: rodar o backup (`scripts/backup_supabase.py`).

---

## 1. Vida e continuidade das personagens

- /novidades: o que aconteceu recentemente na vida de cada uma [P]
- A irmã reage quando algo acontece com a outra (ciúme, proteção, provocação) [P]
- Aniversário de acontecimentos ("faz 1 mês que...") [P]
- Retrospectiva mensal e anual com os marcos [M]
- Diário privado alimentado pelos marcos [P]
- Arcos de história abertos pelo painel (ex.: "festival da mansão") [M]
- Linha do tempo visual da personagem, /timeline (docs) [M]
- Hobbies e metas próprios que evoluem com o tempo (Rem aprendendo uma receita, Ram treinando) [M]
- Anúncio opcional no canal quando você aprova um marco [P]
- Irmãs competindo por atenção (docs) [M]
- Elas discutem sobre um membro (docs) [M]
- Reconhecer quem voltou depois de sumir (roadmap) [P]
- Relação entre membros, não só com a personagem (roadmap) [M]

## 2. Eventos e datas

- Natal e Ano Novo com falas e figurinhas especiais [P]
- Aniversário do servidor, de Re:Zero e de entrada de cada membro [P]
- Acontecimentos pequenos e aleatórios do dia a dia ("a Rem derrubou a sopa"), que viram contexto passageiro [P]
- /cena: cena curta e temporária com a personagem (mercado, tempestade, jantar), que pode virar acontecimento [M]
- Humor ligado à estação do ano ou ao clima da cidade [P]

## 3. Jogos e diversão

- Duelo das irmãs, com votação por reação [M]
- Missão do dia coletiva, sem economia de pontos [M]
- Verdade ou desafio em personagem [P]
- Pergunta do dia (docs) [P]
- Quiz de Re:Zero para Rem e Ram, com ranking semanal opcional (a Echidna já tem quiz) [M]
- Vinte perguntas (docs) [M]
- Aposta (docs) [M]
- /quem_sou_eu (docs) [P]
- Historinha colaborativa: cada membro escreve uma frase e elas continuam [M]
- Enigma diário da Echidna, ampliando as provações [M]
- Aventura de RPG em texto cooperativa [G]

## 4. Utilidade

- /lembrete em personagem, usando o sistema de promessas [M]
- /tarefa (docs) [M]
- /resumo: o que aconteceu no canal enquanto eu estava fora [M]
- Companhia de estudo: a Rem acompanha uma sessão com check-ins [M]
- Enquetes em personagem [P]
- /ajuda em personagem [P]
- /sonho da Echidna: interpreta o sonho do membro [P]

## 5. Personalização do membro

- Apelidos e reação a eles (docs) [P]
- Presente que ela realmente usa (docs) [M]
- "Ela lembrou de você" (docs) [P]
- /carta, com opção de entrega em data futura (docs) [M]
- /preferencias: frequência de menções espontâneas, horário de silêncio e modo "não perturbe" [M]
- Memória de foto de perfil (docs) [M]
- Opinião de cada personagem sobre o membro, em uma linha (docs) [P]
- "Hoje ela não está a fim de conversar" (docs) [P]

## 6. Mídia e expressão

- Cartão de imagem para cada marco, para compartilhar [M]
- Reação a imagens que os membros postam, como fanarts (a Echidna já lê imagens) [M]
- Reações automáticas com emoji [P]
- Respostas em voz (TTS) em canal de voz [G]

## 7. Ferramentas do administrador

- Aviso por DM quando algo ficar pendente ou importante [P]
- /admin_prompt: quais blocos entraram na última resposta [M]
- Painel de custo e uso (chamadas de IA, capturas, pendentes) (roadmap) [M]
- Backup agendado com aviso do resultado [P]
- Exportar e importar a continuidade em JSON [P]
- Registro de auditoria: quem editou o quê no painel [P]
- Silenciar o bot por canal e modo manutenção [P]
- Teste de regressão de personalidade: perguntas fixas para comparar respostas antes e depois de mudar prompts [M]

## 8. Qualidade e robustez

- Consequências duradouras automáticas e encerrar assuntos em andamento (roadmap) [P]
- Decaimento de irritação com o tempo (roadmap) [P]
- Memória de grupo por canal (roadmap) [M]
- Evitar repetição de bordões (roadmap) [P]
- Orçamento de tokens no prompt (roadmap) [P]
- Fila por canal, não por usuário (roadmap) [M]
- Quebrar o `main.py`, que tem mais de 2.700 linhas (roadmap) [G]
- Testes de integração com Discord falso (roadmap) [M]

## 9. Segurança e cuidado

- Limite de mensagens por membro, contra spam e custo [P]
- Proteção contra prompt injection em nomes e mensagens [M]
- Quando um membro mostrar sofrimento sério, a personagem sai do roleplay e responde com cuidado, indicando ajuda [M]
- Limites de conteúdo configuráveis pelo administrador, principalmente em cenas românticas [M]
- Evitar mecânicas de culpa por ausência (docs)

---

## 10. Romance entre personagens e membros (NOVO)

Pedido do dono: as personagens podem desenvolver sentimentos românticos pelos
membros, e podem terminar se não estiverem felizes. Também um comando para namorar,
em que a personagem aceita ou recusa.

### 10.1 Sentimentos românticos que crescem aos poucos [M] [FEITO v16]
- Um número novo por personagem e membro: **interesse romântico** (0 a 100). Começa em 0.
- Sobe com convivência boa (afinidade e confiança altas, conversa carinhosa, presentes,
  voltar sempre). Desce com irritação, sumiço e grosseria.
- A personagem só demonstra o que combina com o nível: indireta, ciúme leve, declaração.
- Nunca "do nada": sem base na relação, ela não se declara.
- Cada personagem reage do jeito dela (Rem mais dedicada e tímida, Ram mais provocadora).

### 10.2 /namorar [M] [FEITO v16]
- `/namorar personagem:Rem|Ram|Beatrice` (e a Echidna, se o dono quiser).
- A personagem **aceita ou recusa**. Decisão por regras locais (sem IA), e a fala
  em personagem pela IA:
  - interesse romântico, afinidade e confiança altos, irritação baixa -> aceita;
  - baixo -> recusa com jeito, sem humilhar, e explica que ainda não é a hora;
  - já está namorando alguém -> recusa (ver exclusividade);
  - recusou há pouco -> espera alguns dias para poder pedir de novo (cooldown).
- Se aceitar, grava a situação "Relacionamento" e um marco fixado na Continuidade Global.
- **Nunca sobrescreve** um relacionamento que já existe (regra de ouro).
- Pedido por mensagem comum ("quer namorar comigo?") também deve cair na mesma lógica.

### 10.3 Felicidade no relacionamento e término [M] [FEITO v16]
- Número novo: **felicidade do namoro** (0 a 100), separado do interesse.
- Sobe com atenção, carinho, lembrar de datas e promessas cumpridas.
- Desce com sumiço, promessa quebrada, grosseria, ignorar. Sem mecânica de culpa
  por ausência curta (ver item 9).
- Fluxo gradual, nunca de repente:
  1. felicidade baixa: ela demonstra tristeza e avisa que algo a incomoda;
  2. continua baixa por vários dias: "precisamos conversar";
  3. só depois disso o término, em personagem, com marco fixado.
- Chance de reconciliação se o membro se esforçar.
- **Aviso ao dono por DM** antes do término, com a opção de aprovar ou impedir.

### 10.4 Proteção dos relacionamentos existentes [P] [FEITO v16]
- Marcar relacionamentos atuais como **protegidos**. O término automático ignora os protegidos.
- Exemplo: Ram namorando o dono continua assim, não importa o número.
- O dono pode tirar a proteção pelo painel, se quiser.

### 10.5 Outras regras do romance
- **Exclusividade** [P] [FEITO v16]: por padrão, cada personagem só namora uma pessoa por vez.
  Configurável pelo dono.
- **Ciúme entre irmãs** [M]: uma reage ao namoro da outra (provoca, protege, ciúme).
- **Ciúme leve de outros membros** [P]: só provocação, nunca ameaça. Sem mecânica de culpa.
- **Limite de idade e de conteúdo** [M] [PARCIAL v16: regra fixa de conteúdo leve no prompt e chave `ROMANCE_ENABLED`; falta ligar por servidor]: romance só liga se o dono ativar por servidor.
  O conteúdo romântico fica leve, sem cena sexual. O dono pode desligar a qualquer hora.
- **Aniversário de namoro** [P]: "faz 1 mês que...", usando os marcos.
- **Painel** [P] [FEITO v16, via `/admin_romance`]: o dono vê interesse e felicidade de cada par e pode ajustar à mão.
- **/status_namoro** [P] [FEITO v16]: o membro vê (em personagem, sem números) como ela se sente.
- **/terminar** [P] [FEITO v16]: o membro termina o namoro, e ela reage em personagem.

### O que ainda falta do romance
- Ciúme entre irmãs e aniversário de namoro (10.5)
- Pedido de namoro por mensagem comum ("quer namorar comigo?"), não só pelo comando
- Ligar/desligar o romance por servidor (hoje é geral, pela variável `ROMANCE_ENABLED`)

---

## 11. Mais ideias de romance (NOVO)

- **/pedir_desculpas** [P]: pedir desculpas de verdade devolve felicidade ao namoro e ajuda a reconciliar.
- **/voltar** [M]: depois de um término, pedir para voltar. Ela decide pelo tempo que passou e pelo jeito que terminou.
- **Pedir um tempo** [M]: antes do término, ela pode propor "um tempo" em vez de acabar.
- **/sem_romance** [P]: o membro desliga o romance só para ele. A personagem nunca flerta nem se interessa.
- **/encontro** [M]: cena curta a dois (passeio, jantar), que aumenta a felicidade e vira acontecimento.
- **Presente romântico** [P]: presentes no namoro pesam mais na felicidade.
- **Carta de amor** [M]: ela escreve uma carta curta em datas especiais, usando o que sabe do casal.
- **Data de namoro** [P]: "faz 1 mês que...", usando os marcos.
- **Promessa quebrada pesa** [M]: ligar o sistema de promessas à felicidade.
- **Resumo do casal** [P]: `/nosso_resumo` com marcos e momentos, em personagem.
- **Ciúme leve de outro membro** [P]: só provocação, nunca ameaça.
- **Término com final feliz** [P]: terminar em paz, ficando amigos, quando a relação era boa.
- **Ex-namoro na memória** [P]: depois de terminar, ela lembra com o tom certo (saudade, mágoa, amizade).
- **Triângulo entre irmãs** [G]: as duas gostam da mesma pessoa. Só se o dono quiser.
- **Aviso por DM mais completo ao dono** [P]: resumo semanal dos pares, sem números dos membros.
