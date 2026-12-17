"""Backup e restauração das tabelas do Rem & Ram AI.

Uso:
    python scripts/backup_supabase.py                    # grava em backups/
    python scripts/backup_supabase.py --out pasta
    python scripts/restore_supabase.py backups/xxx.json --dry-run
    python scripts/restore_supabase.py backups/xxx.json

Os dois scripts compartilham o código deste módulo. Nada aqui apaga dados:
o backup só lê, e a restauração só faz upsert (insere ou atualiza) depois de
um --dry-run que mostra exatamente o que seria gravado.

Variáveis de ambiente necessárias:
    SUPABASE_URL
    SUPABASE_SECRET_KEY   (chave service_role)
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

# Tabelas exportadas, com a coluna que identifica cada linha.
# A chave é usada no upsert da restauração.
TABLES: dict[str, str | None] = {
    "conversation_history": None,        # identity: só insert
    "user_memory": "user_id",
    "user_relationships": "user_id",
    "social_memory": None,
    "rem_private_diary": "entry_date",
    "ram_conversation_history": None,
    "ram_user_memory": "user_id",
    "ram_user_relationships": "user_id",
    "ram_social_memory": None,
    "ram_private_diary": "entry_date",
    "sisters_shared_memory": "memory_key",
    "character_promises": None,
    "emotional_memories": None,
    "lasting_consequences": None,
    "open_threads": None,
}

# Tamanho de página ao ler; o Supabase limita quantas linhas devolve.
PAGE_SIZE = 1000


def _client():
    from supabase import create_client

    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SECRET_KEY")
    if not url or not key:
        raise SystemExit(
            "Defina SUPABASE_URL e SUPABASE_SECRET_KEY no ambiente antes de rodar."
        )
    return create_client(url, key)


def _fetch_table(client, table: str) -> list[dict]:
    rows: list[dict] = []
    start = 0
    while True:
        page = (
            client.table(table)
            .select("*")
            .range(start, start + PAGE_SIZE - 1)
            .execute()
        )
        chunk = page.data or []
        rows.extend(chunk)
        if len(chunk) < PAGE_SIZE:
            break
        start += PAGE_SIZE
    return rows


def create_backup(out_dir: str = "backups") -> str:
    """Exporta todas as tabelas para um JSON e devolve o caminho do arquivo."""
    client = _client()
    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(out_dir, f"rem-ai-backup-{stamp}.json")

    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "tables": {},
        "errors": {},
    }
    for table in TABLES:
        try:
            rows = _fetch_table(client, table)
            payload["tables"][table] = rows
            print(f"  {table}: {len(rows)} linha(s)")
        except Exception as error:  # tabela pode não existir no banco ainda
            payload["errors"][table] = f"{type(error).__name__}: {str(error)[:200]}"
            print(f"  {table}: FALHOU ({type(error).__name__})")

    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, default=str)

    total = sum(len(rows) for rows in payload["tables"].values())
    print(f"\nBackup gravado em {path} ({total} linha(s)).")
    if payload["errors"]:
        print("Tabelas com erro (não foram exportadas):")
        for table, message in payload["errors"].items():
            print(f"  - {table}: {message}")
    return path


def load_backup(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def restore_backup(path: str, dry_run: bool = True) -> dict:
    """Restaura um backup. Com dry_run=True apenas informa o que faria."""
    payload = load_backup(path)
    tables = payload.get("tables") or {}
    if not tables:
        raise SystemExit("O arquivo não contém tabelas para restaurar.")

    client = None if dry_run else _client()
    report: dict[str, dict] = {}

    for table, rows in tables.items():
        key = TABLES.get(table)
        entry = {"rows": len(rows), "written": 0, "mode": "upsert" if key else "insert"}
        if dry_run:
            report[table] = entry
            continue
        written = 0
        try:
            for row in rows:
                # `id` é identity: deixar o banco gerar de novo evita conflito
                # ao restaurar em um banco diferente.
                clean = {k: v for k, v in row.items() if k != "id"} if not key else dict(row)
                if key:
                    client.table(table).upsert(clean, on_conflict=key).execute()
                else:
                    client.table(table).insert(clean).execute()
                written += 1
        except Exception as error:
            entry["error"] = f"{type(error).__name__}: {str(error)[:200]}"
        entry["written"] = written
        report[table] = entry

    return report


def format_report(report: dict) -> str:
    lines = []
    for table, info in report.items():
        base = f"{table}: {info['rows']} linha(s) — modo {info['mode']}"
        if "error" in info:
            base += f" — ERRO: {info['error']}"
        elif info.get("written"):
            base += f", {info['written']} gravada(s)"
        lines.append(base)
    return "\n".join(lines)
