# Memória de continuidade global

## Objetivo

Dar às personagens uma história persistente no servidor, separada das memórias
pessoais que cada uma mantém sobre cada membro. Um evento vivido por uma
personagem pode ser lembrado depois por qualquer membro que converse com ela e,
conforme a audiência, também por sua irmã ou pela Echidna.

## Estrutura

- `world_state`: situações atuais (uma por personagem e nome). Ex.: Rem |
  Relacionamento | Namorando Pietro.
- `world_events`: histórico permanente. Mudar uma situação nunca apaga o evento
  que a originou.
- `world_continuity.py`: armazenamento, audiência, seleção do que entra no prompt
  e iniciativa própria.
- `world_capture.py`: captura automática pelas conversas.
- `admin_memory_panel.py`: painel do administrador.
- `main.py`: injeta o bloco em todas as personagens e dispara a captura depois
  que a resposta já foi enviada ao Discord.

## O que entra no prompt

1. Todas as situações atuais visíveis para aquela personagem.
2. Até 5 **marcos** fixados (sempre, por mais antigos que sejam).
3. Os 8 acontecimentos mais recentes.
4. Até 3 acontecimentos antigos ligados ao assunto da mensagem.
5. Até 3 acontecimentos antigos em que o membro que está falando participou.

O bloco tem teto de 3.800 caracteres; se passar, saem primeiro os acontecimentos
menos prioritários. Registros `pending` nunca entram.

## Captura automática

1. Depois da resposta, uma expressão regular decide se a conversa tem indícios de
   acontecimento duradouro (namoro, término, amizade, segredo, promessa...). Só
   então há uma chamada extra de IA, no máximo uma a cada 15 s por membro e
   personagem.
2. O extrator devolve JSON. O código descarta tudo que não tenha
   `confirmed: true`, um tipo válido, um resumo mínimo e uma **citação literal**
   presente na resposta que a personagem realmente enviou.
3. O id do membro nunca vem do modelo: só é associado quando o evento envolve o
   membro da conversa.
4. Namoro, noivado, casamento, término e amizade também atualizam a situação
   atual. Se o fato já é verdade, nada é criado; se a situação foi definida pelo
   administrador, a mudança fica pendente.
5. Namoro, término, noivado, casamento e grandes mudanças viram marcos 📌.

## Privacidade

Cada registro tem uma audiência: `self` (só a dona), `sisters` (Rem e Ram) ou
`all`. Na captura automática: DMs, canais invisíveis ao @everyone e segredos
declarados pela personagem ficam em `self`; o resto segue o padrão da personagem
ou `WORLD_AUTO_AUDIENCE`. No painel você pode mudar a audiência de qualquer item.

## Painel

`/painel` > **Continuidade global**: escolha a personagem e a audiência, cadastre
situações e acontecimentos, ou abra **Ver / editar** para: ver detalhes (inclusive
a evidência), editar o texto, mudar a audiência, fixar/soltar marco, aprovar um
pendente, remover ou rejeitar.

## Deploy

Rode `supabase/migracao_v15.sql` (depois da v13). Variáveis opcionais em
`.env.example`. Sem a migração o bot continua funcionando e a continuidade fica vazia.

## Limitações

- A extração usa IA e não é infalível. A confirmação, a citação literal e o modo
  de aprovação reduzem os falsos positivos, mas não os eliminam: confira o painel.
- Quem muda uma situação é a conversa, então um membro pode tentar influenciar a
  história. Use `WORLD_AUTO_APPROVAL=1` se quiser decidir tudo.
- O gatilho é por palavras; um acontecimento descrito sem nenhuma delas não é analisado.
- Há uma situação romântica por personagem; o histórico guarda os anteriores.
