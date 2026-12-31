# Estrutura do projeto

- `*.py` na raiz: módulos de execução importados diretamente pelo bot.
- `tests/`: todos os testes automatizados e sua configuração do pytest.
- `docs/`: documentação, auditorias, changelog e notas técnicas.
- `assets/`: imagens e recursos usados pelo bot, separados por finalidade.
- `scripts/`: utilitários de backup e restauração executados manualmente.
- `supabase/`: schema, migrações e verificações SQL do banco.
- `.env.example`: modelo das variáveis de ambiente; nunca coloque segredos nele.

O `README.md`, `requirements.txt`, `.gitignore` e `.env.example` permanecem na raiz por serem arquivos de entrada/configuração do repositório.
