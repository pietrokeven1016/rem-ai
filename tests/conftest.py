"""Configuração comum dos testes.

Coloca a raiz do projeto no `sys.path` para que os testes possam importar
os módulos do bot (`commands`, `character_voice`, `relationship_engine`, ...)
sem precisar de instalação nem de variáveis de ambiente.

Os módulos de memória (`memory`, `memory_ram`) não são importados aqui de
propósito: eles exigem `SUPABASE_URL`/`SUPABASE_SECRET_KEY` e são simulados
em cada teste que precisa deles.
"""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# backup_lib mora em scripts/.
sys.path.append(str(PROJECT_ROOT / "scripts"))
