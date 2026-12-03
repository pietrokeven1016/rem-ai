# Diagnóstico das figurinhas

IDs fixos no código: Rem `1578094972199108618`; Ram `1578094452109611141`.

A nova versão registra a decisão da IA e a tentativa de envio sem registrar o conteúdo da conversa:

- `[STICKER] Rem/Ram: campo de decisão presente; valor='true/false'; resultado=SIM/NÃO` confirma se o modelo entregou a decisão JSON.
- `[STICKER] ... IA não solicitou figurinha` significa que o modelo escolheu `false`.
- `resposta sem envelope JSON` significa que o provedor não respeitou o formato e, por segurança, o Python não envia figurinha.
- `cooldown ativo` significa que a personagem já enviou uma figurinha nos últimos três minutos.
- `figurinha ausente do cache; buscando na guilda` indica consulta REST para recuperar a figurinha do servidor.
- `SUCESSO` confirma que o Discord aceitou o envio nativo.
- `Forbidden`, `NotFound` ou `HTTPException` indicam falha de permissão, ID/servidor ou API.

A mensagem textual é enviada antes da figurinha. Uma falha de sticker não apaga a resposta.


O cooldown é independente para Rem e Ram e só é atualizado quando o Discord confirma o envio. Uma decisão positiva pode ser bloqueada durante o cooldown sem indicar falha da figurinha.
