"""Restaura um backup gerado por scripts/backup_supabase.py.

    python scripts/restore_supabase.py backups/rem-ai-backup-XXXX.json --dry-run
    python scripts/restore_supabase.py backups/rem-ai-backup-XXXX.json

Por padrão NÃO grava nada: só mostra o que seria restaurado. Sem --dry-run,
faz upsert nas tabelas com chave e insert nas tabelas com id próprio.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backup_lib import format_report, restore_backup  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Restauração de backup do Rem & Ram AI.")
    parser.add_argument("path", help="arquivo JSON gerado pelo backup")
    parser.add_argument("--dry-run", action="store_true",
                        help="mostra o que seria feito sem gravar nada")
    parser.add_argument("--yes", action="store_true",
                        help="confirma a gravação sem perguntar")
    args = parser.parse_args()

    if not os.path.exists(args.path):
        raise SystemExit(f"Arquivo não encontrado: {args.path}")

    dry_run = args.dry_run or not args.yes
    if not args.dry_run and not args.yes:
        print("Modo seguro: nada será gravado. Rode com --dry-run para ver o plano "
              "ou com --yes para restaurar de verdade.\n")

    report = restore_backup(args.path, dry_run=dry_run)
    print(("PLANO (nada gravado):\n" if dry_run else "RESTAURAÇÃO:\n") + format_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
