import importlib
import os
import sys
import types
import unittest


class FakeResult:
    def __init__(self, data=None):
        self.data = data or []


class FakeQuery:
    def __init__(self, db, table):
        self.db = db
        self.table_name = table
        self.operation = "select"
        self.payload = None
        self.filters = {}
        self.conflict = None

    def select(self, *_args, **_kwargs):
        self.operation = "select"
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, _value):
        return self

    def upsert(self, payload, on_conflict=None):
        self.operation = "upsert"
        self.payload = payload
        self.conflict = on_conflict
        return self

    def delete(self):
        self.operation = "delete"
        return self

    def execute(self):
        rows = self.db.setdefault(self.table_name, [])
        if self.operation == "select":
            found = [row.copy() for row in rows
                     if all(row.get(k) == v for k, v in self.filters.items())]
            return FakeResult(found)
        if self.operation == "upsert":
            key = self.conflict or "memory_key"
            existing = next((r for r in rows if r.get(key) == self.payload.get(key)), None)
            if existing:
                existing.update(self.payload)
            else:
                rows.append(self.payload.copy())
            return FakeResult([])
        if self.operation == "delete":
            self.db[self.table_name] = [
                row for row in rows
                if not all(row.get(k) == v for k, v in self.filters.items())
            ]
            return FakeResult([])
        raise AssertionError(f"Unsupported fake operation: {self.operation}")


class FakeSupabase:
    def __init__(self, rows):
        self.rows = rows

    def table(self, table_name):
        return FakeQuery(self.rows, table_name)


class SharedMemoryCleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
        os.environ.setdefault("SUPABASE_SECRET_KEY", "test-secret-not-real")
        fake_package = types.ModuleType("supabase")
        fake_package.create_client = lambda *_args, **_kwargs: None
        sys.modules["supabase"] = fake_package
        cls.memory_ram = importlib.import_module("memory_ram")

    def setUp(self):
        self.db = {
            "sisters_shared_memory": [
                {
                    "memory_key": "server_recent_events",
                    "memory_value": (
                        "[message:1] [user:111] Membro: evento do usuário 111\n"
                        "[message:2] [user:222] Membro: evento do usuário 222\n"
                        "Membro: evento legado sem autor identificável"
                    ),
                    "source_user_id": None,
                    "created_by": "shared",
                },
                {
                    "memory_key": "user_contributed_fact",
                    "memory_value": "fato verificado enviado pelo usuário 111",
                    "source_user_id": "111",
                    "created_by": "admin_verified",
                },
                {
                    "memory_key": "other_user_fact",
                    "memory_value": "fato de outro usuário",
                    "source_user_id": "222",
                    "created_by": "admin_verified",
                },
                {
                    "memory_key": "sisters_message_to_ram",
                    "memory_value": (
                        "RECADO PENDENTE PARA RAM\n"
                        "- [message:3] [user:111] De A: recado do usuário 111\n"
                        "- [message:4] [user:222] De B: recado do usuário 222\n"
                        "Status: ainda não confirmado como lido pela Ram."
                    ),
                    "source_user_id": None,
                    "created_by": "rem",
                },
            ]
        }
        self.memory_ram.supabase = FakeSupabase(self.db)

    def test_removes_only_target_users_tagged_events_and_notes(self):
        changed = self.memory_ram.remove_shared_user_contributions("111")
        rows = {r["memory_key"]: r["memory_value"] for r in self.db["sisters_shared_memory"]}

        self.assertEqual(set(changed), {"server_recent_events", "sisters_message_to_ram"})
        self.assertNotIn("[user:111]", rows["server_recent_events"])
        self.assertIn("[user:222]", rows["server_recent_events"])
        self.assertIn("evento legado sem autor", rows["server_recent_events"])
        self.assertNotIn("[user:111]", rows["sisters_message_to_ram"])
        self.assertIn("[user:222]", rows["sisters_message_to_ram"])
        self.assertNotIn("user_contributed_fact", rows)
        self.assertIn("other_user_fact", rows)

    def test_keeps_legacy_unattributed_rows_when_no_tag_matches(self):
        changed = self.memory_ram.remove_shared_user_contributions("999")
        self.assertEqual(changed, [])
        events = next(r for r in self.db["sisters_shared_memory"]
                      if r["memory_key"] == "server_recent_events")
        self.assertIn("evento legado sem autor", events["memory_value"])

    def test_clearing_last_pending_note_keeps_a_safe_status(self):
        note_row = next(r for r in self.db["sisters_shared_memory"]
                        if r["memory_key"] == "sisters_message_to_ram")
        note_row["memory_value"] = (
            "RECADO PENDENTE PARA RAM\n"
            "- [message:3] [user:111] De A: único recado\n"
            "Status: aguardando"
        )
        self.memory_ram.remove_shared_user_contributions("111")
        updated = next(r for r in self.db["sisters_shared_memory"]
                       if r["memory_key"] == "sisters_message_to_ram")
        self.assertEqual(updated["memory_value"], "Status: não há recados pendentes para Ram.")


if __name__ == "__main__":
    unittest.main()
