# Evento de Ano Novo 2027

O evento está agendado para **01/01/2027 às 00:00**, no fuso `America/Sao_Paulo`.

O agendador é iniciado pelo `on_ready` da Rem e envia uma mensagem por conta de personagem para o canal `1550869391233781893`. Cada conta consulta o maior interesse romântico positivo e ativo daquela personagem (`romance_state`, status `none` ou `dating`) e menciona somente esse membro. Se não houver interesse positivo registrado, a personagem envia a saudação sem menção.

Imagens esperadas em `assets/romance/`:

- `rem_ano_novo.png`
- `ram_ano_novo.png`
- `echidna_ano_novo.png`
- `shaula_ano_novo.png`

Se uma imagem não estiver presente, a saudação em texto ainda é enviada e o log informa o arquivo ausente.

## Preparação do Supabase

Execute `supabase/migracao_v22_ano_novo_2027.sql` antes do evento. A tabela `scheduled_event_deliveries` guarda um marcador independente por personagem para evitar mensagens repetidas após reinicializações. A migração é aditiva e não altera tabelas de relacionamento nem memórias.

## Permissões no Discord

As quatro contas precisam ter acesso ao canal de destino e permissão para:

- Ver canal
- Enviar mensagens
- Anexar arquivos
- Incorporar links
- Ler histórico de mensagens (usado para recuperar um envio em caso de reinício durante o disparo)

O envio é tentado às 00:00. Se o processo iniciar depois da meia-noite, há uma janela de recuperação de até seis horas.

## Comando `/carta`

`/carta` volta a aparecer nos quatro bots. Aceita o campo opcional `tema`, respeita o cooldown individual de carta e gera o texto na personalidade da personagem.
