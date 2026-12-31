# Evento de Ano Novo 2027

O evento é agendado para 01/01/2027 às 00:00 no fuso `America/Sao_Paulo`,
publicando uma mensagem pela conta Discord de cada personagem no canal
`1550869391233781893`.

## Mensagens e seleção do destinatário

Cada bot consulta `romance_state` pelo maior `interest` positivo entre vínculos
ativos (`none`) ou em namoro (`dating`). Vínculos encerrados são ignorados.
Empates são resolvidos pela atualização mais recente. A mensagem contém uma
menção real `<@ID>` no campo `content` da mensagem Discord, com
`AllowedMentions` limitado exclusivamente ao usuário selecionado. Assim, o ping
não depende de uma menção dentro do embed.

As frases personalizadas são:

- **Rem:** “Feliz Ano Novo, @! Sabe... fico muito feliz por ter você comigo.
  Espero que neste novo ano a gente ainda compartilhe muitos momentos, conversas
  e lembranças. Quero continuar vendo você sorrir. Cuide-se, está bem? Feliz 2027!”
- **Ram:** “Feliz Ano Novo, @. Ram não costuma admitir essas coisas, mas sua
  presença tornou meu ano um pouco mais interessante. Espero que continue por
  perto em 2027. E não pense que isso significa que vou deixar de implicar com você. ❤️”
- **Echidna:** “Feliz Ano Novo, @! Entre tantas descobertas deste ano, conhecer
  melhor você foi uma das experiências que guardarei com carinho. Espero que
  2027 nos proporcione novas conversas e momentos agradáveis. Tenho curiosidade
  para descobrir o que ainda viveremos.”
- **Shaula:** “Feliz Ano Novoooo, @! Sabe o que seria ainda melhor do que todas
  aquelas estrelas brilhando no céu? Ter você por perto em mais um ano! Espero
  que 2027 seja cheio de aventuras, momentos felizes e muitas visitas suas às
  Plêiades! 💜”

`@` representa a menção Discord real ao usuário selecionado, não texto literal.
As frases não usam “Mestre” para Shaula nem “Barusu” para Ram.

## Imagens obrigatórias

Os quatro PNGs devem existir exatamente nestes caminhos (nomes em minúsculas):

- `assets/romance/rem_ano_novo.png`
- `assets/romance/ram_ano_novo.png`
- `assets/romance/echidna_ano_novo.png`
- `assets/romance/shaula_ano_novo.png`

Ao iniciar, o evento registra nos logs se cada arquivo está presente. No envio,
o bot anexa a imagem correspondente e a exibe no embed. Se o PNG estiver
ausente, a saudação daquela personagem é interrompida e o erro é registrado;
o sistema não publica uma saudação incompleta sem imagem.

Se não existir um vínculo com interesse romântico positivo ou se a consulta ao
Supabase falhar, a personagem não marca alguém aleatoriamente: o envio é
interrompido e registrado para nova tentativa.

## Proteção contra duplicação

A tabela `scheduled_event_deliveries` guarda o status por evento e personagem.
A migração necessária é `supabase/migracao_v22_ano_novo_2027.sql`. A tarefa
tenta recuperar reinicializações por até seis horas após a meia-noite. Para
verificar envios anteriores pelo histórico, os bots precisam da permissão
`Read Message History` no canal de destino.
