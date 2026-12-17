"""Exporta todas as tabelas do Rem & Ram AI para um arquivo JSON.

    python scripts/backup_supabase.py
    python scripts/backup_supabase.py --out meus-backups

Só lê o banco: nada é alterado. O arquivo gerado pode ser restaurado com
`scripts/restore_supabase.py`.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backup_lib import create_backup  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Backup das tabelas do Rem & Ram AI.")
    parser.add_argument("--out", default="backups", help="pasta de destino (padrão: backups)")
    args = parser.parse_args()

    print("Lendo as tabelas do Supabase...")
    path = create_backup(args.out)
    print(f"\nPronto. Guarde este arquivo em local seguro: ele contém dados "
          f"privados dos membros do servidor.\n{path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
