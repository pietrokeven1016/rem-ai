# Rem & Ram AI — atualização de voz v3

## Atualização
1. Substitua os arquivos no repositório.
2. Faça commit e push.
3. Execute o redeploy na FadeHost.

Não é necessário apagar memórias, executar SQL ou alterar variáveis de ambiente.

## O que mudou
A v3 reforça respostas diretas a perguntas de opinião, alternativas e provocações amistosas. Ram explicita sua devoção a Roswaal sem tratar isso como simples vínculo de patrono; Rem e Ram podem falar uma da outra com naturalidade de irmãs, sem uma barreira de confidencialidade artificial. A função de orientação contextual não faz chamadas extras de IA nem consultas ao Supabase.

O cooldown independente das figurinhas permanece em 3 minutos. O sistema de menção de resposta da Ram e os quatro provedores permanecem preservados.

## Verificação
A compilação estática do Python deve ser feita com Python 3.13. Testes reais dependem das APIs, das permissões no Discord e da configuração externa do Supabase.


## Atualização v4 — contexto seguro

Não apaga memórias persistentes. Para limpar apenas o histórico recente de cada personagem para um membro, use `!rem_resetar_conversa` e `!ram_resetar_conversa`. Não execute comandos de limpeza total.
