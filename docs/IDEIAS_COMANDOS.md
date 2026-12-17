# Ideias de comandos divertidos

Rascunho de comandos que funcionariam bem no bot, pensados para o que as
personagens já sabem fazer. Nada aqui está implementado — é para escolher.

Cada ideia diz **o que faz**, **por que diverte** e **o que precisa** (dados que
já existem, ou algo novo).

---

## 1. Coisas que usam o que já existe

### `/diario [personagem]`
Mostra o diário privado de um dia — ou o de ontem, se o de hoje ainda não saiu.

> *"Tentei ajudar o Pietro com o código e acabei falando de chá por dez minutos."*

**Por que diverte:** o diário já é escrito toda noite, mas ninguém consegue ler.
É a personagem se traindo.
**Precisa:** nada. As tabelas `rem_private_diary` e `ram_private_diary` já
existem.

---

### `/humor`
Mostra o que a personagem está fazendo agora e em que pé está o humor dela.

> *"Rem está preparando o chá. Está mais tranquila depois das tarefas."*

**Por que diverte:** o humor por horário já existe e nunca é mostrado. Vira
status de perfil.
**Precisa:** nada. `presence_mood.character_ambient` já faz o trabalho.

---

### `/relacao [membro]`
Versão pública e leve do `/perfil`: mostra só a **faixa** da relação, não os
números.

> *"Rem e Ana: próximas."* · *"Ram e Lucas: desgastadas."*

**Por que diverte:** dá para ver a amizade crescendo sem expor pontuação.
**Precisa:** nada. `relationship_band()` já existe.
**Cuidado:** só a faixa, nunca os números — os números são do `/admin_relacoes`.

---

### `/consequencias`
Lista o que ficou marcado na relação, sem dizer de quem veio.

> *"Ainda lembro da vez em que fui tratada com desprezo, de fato."*

**Por que diverte:** é o sistema mais interessante do bot e ninguém nunca vê.
**Precisa:** nada. `get_lasting_consequences` já existe.

---

### `/assuntos`
Mostra os assuntos que ficaram em aberto entre você e ela.

> *"Você disse que ia me contar sobre a viagem. Ainda estou esperando."*

**Por que diverte:** dá um gancho para continuar a conversa.
**Precisa:** nada. `get_open_threads` já existe.

---

## 2. Coisas que precisam de dados novos (pequenos)

### `/ranking`
Placar de quem mais conversa com cada personagem, e com quem ela é mais próxima.

> *"Quem mais fala comigo: 1. Pietro, 2. Ana, 3. Lucas."*

**Por que diverte:** transforma o servidor em competição amistosa.
**Precisa:** uma consulta agregada em `relationships` (`interaction_count`).
Nenhuma tabela nova.

---

### `/quem_sou_eu`
A personagem tenta adivinhar quem você é, com base no que lembra — e erra de
propósito se souber pouco.

> *"Você é aquele que sempre pede desculpa depois de brigar, não é?"*

**Por que diverte:** é a personagem mostrando o que sabe, de forma engraçada.
**Precisa:** uma chamada de IA a mais. Cuidado com a cota.

---

### `/aposta`
As duas irmãs (e a Beatrice, se entrar) discutem uma pergunta sua, cada uma com
sua opinião, e você escolhe quem tinha razão.

> *"Pergunta: vale a pena acordar às 5h? Rem: sim. Ram: que pergunta idiota."*

**Por que diverte:** duas chamadas de IA, duas personalidades, uma discussão.
**Precisa:** duas chamadas de IA por uso. Precisa de freio.

---

### `/carta`
A personagem escreve uma carta curta para você, com a caligrafia dela.

> *"Prezado Pietro, escrevo para dizer que o chá esfriou enquanto você não
> aparecia..."*

**Por que diverte:** formato diferente do chat, mais "especial".
**Precisa:** uma chamada de IA. Poderia virar PDF com o `document`.

---

## 3. Coisas que precisam de estrutura nova

### `/memoria` — busca no que ela lembra
Você digita uma palavra e ela conta o que lembra daquilo.

> *"/memoria bolo" → "Lembro do dia em que você queimou o bolo e fingiu que não."*

**Por que diverte:** é a memória longa virando brinquedo.
**Precisa:** a busca semântica do item 12 da proposta v9 (ou, por enquanto, a
busca por palavra-chave que já existe).

---

### `/presente`
Você "dá" um presente à personagem. Ela reage — e lembra do presente para sempre.

> *"Um livro velho? Betty já tem uma biblioteca inteira, eu suponho."*

**Por que diverte:** cria um histórico de mimos que fica no perfil.
**Precisa:** tabela `gifts` (user_id, character, item, created_at) + uma marca
emocional.

---

### `/tarefa`
A personagem te dá uma tarefa do dia (trazer o livro, provar que estudou, contar
uma novidade). Se você cumprir, a relação melhora.

**Por que diverte:** vira um joguinho de engajamento diário.
**Precisa:** tabela `daily_quests` + verificação na próxima mensagem.

---

### `/aniversario`
Você registra seu aniversário e, no dia, as personagens lembram sozinhas.

**Por que diverte:** é a coisa que mais impressiona em bot de memória.
**Precisa:** uma coluna `birthday` em `relationships` + uma rotina diária.

---

### `/timeline`
A história de vocês dois em ordem: quando se conheceram, as brigas, as
reconciliações.

**Por que diverte:** é a memória longa contada como história.
**Precisa:** juntar `emotional_memories` + `lasting_consequences` +
`open_threads` numa linha do tempo. Nenhuma tabela nova.

---

## 4. Minha ordem de preferência

1. **`/diario`** — de graça, divertido, usa o que já existe e hoje ninguém vê.
2. **`/relacao`** — de graça, e resolve a parte boa do `/perfil` para todo mundo.
3. **`/timeline`** — de graça, e é o que mais impressiona quem vê o bot pela primeira vez.
4. **`/humor`** — de graça, e vira status de perfil.
5. **`/ranking`** — uma consulta só, e o servidor inteiro interage.
6. **`/aniversario`** — pequeno, mas o retorno emocional é enorme.
7. **`/aposta`** — o mais divertido da lista, mas gasta duas chamadas de IA.

Os que eu **não** faria agora: `/quem_sou_eu` e `/carta` (gastam cota sem
necessidade) e `/tarefa` (vira obrigação, não diversão).
