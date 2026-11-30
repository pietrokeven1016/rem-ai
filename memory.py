
import os
import sqlite3
from datetime import datetime, timezone

# Banco de dados persistente da Rem
DB_PATH = os.getenv("REM_DB_PATH", "/data/rem_memory.db")

MAX_HISTORY = 12


def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    return connection


def init_db():
    """Cria as tabelas caso ainda não existam."""

    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS conversation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS user_memory (
                user_id TEXT PRIMARY KEY,
                memory_text TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE INDEX IF NOT EXISTS idx_history_user
            ON conversation_history(user_id, id)
        """)


def save_message(user_id, role, content):
    """Salva uma mensagem no histórico individual."""

    now = datetime.now(timezone.utc).isoformat()

    with connect() as db:
        db.execute("""
            INSERT INTO conversation_history
            (user_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
        """, (str(user_id), role, content, now))

        # Mantém somente as mensagens mais recentes.
        db.execute("""
            DELETE FROM conversation_history
            WHERE user_id = ?
            AND id NOT IN (
                SELECT id
                FROM conversation_history
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
            )
        """, (str(user_id), str(user_id), MAX_HISTORY))


def get_history(user_id):
    """Recupera o histórico de uma pessoa."""

    with connect() as db:
        rows = db.execute("""
            SELECT role, content
            FROM conversation_history
            WHERE user_id = ?
            ORDER BY id ASC
        """, (str(user_id),)).fetchall()

    return [
        {"role": row["role"], "content": row["content"]}
        for row in rows
    ]


def get_user_memory(user_id):
    """Recupera as lembranças permanentes de uma pessoa."""

    with connect() as db:
        row = db.execute("""
            SELECT memory_text
            FROM user_memory
            WHERE user_id = ?
        """, (str(user_id),)).fetchone()

    return row["memory_text"] if row else ""


def save_user_memory(user_id, memory_text):
    """Cria ou atualiza a memória permanente de uma pessoa."""

    now = datetime.now(timezone.utc).isoformat()

    with connect() as db:
        db.execute("""
            INSERT INTO user_memory
            (user_id, memory_text, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id)
            DO UPDATE SET
                memory_text = excluded.memory_text,
                updated_at = excluded.updated_at
        """, (str(user_id), memory_text, now))


# Inicializa o banco quando o módulo é carregado.
init_db()
