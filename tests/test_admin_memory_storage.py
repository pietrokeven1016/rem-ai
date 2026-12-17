import importlib
import sys
import types
import unittest


class FakeResponse:
    def __init__(self, data=None):
        self.data = data or []


class FakeQuery:
    def __init__(self, client, table):
        self.client = client
        self.table_name = table
        self.filters = []
        self.operation = "select"
        self.payload = None
        self.columns = None
        self.sort_key = None
        self.descending = False
        self.row_limit = None

    def select(self, columns):
        self.columns = columns
        return self

    def like(self, key, pattern):
        self.filters.append((key, "like", pattern))
        return self

    def eq(self, key, value):
        self.filters.append((key, "eq", value))
        return self

    def order(self, key, desc=False):
        self.sort_key, self.descending = key, desc
        return self

    def limit(self, count):
        self.row_limit = count
        return self

    def upsert(self, payload, on_conflict=None):
        self.operation, self.payload = "upsert", payload
        return self

    def update(self, payload):
        self.operation, self.payload = "update", payload
        return self

    def delete(self):
        self.operation = "delete"
        return self

    def _matches(self, row):
        for key, operation, expected in self.filters:
            actual = str(row.get(key) or "")
            if operation == "eq" and actual != str(expected):
                return False
            if operation == "like":
                prefix = expected[:-1] if expected.endswith("%") else expected
                if not actual.startswith(prefix):
                    return False
        return True

    def execute(self):
        rows = self.client.rows.setdefault(self.table_name, [])
        if self.operation == "upsert":
            key = self.payload.get("memory_key")
            existing = next((row for row in rows if row.get("memory_key") == key), None)
            if existing:
                existing.update(self.payload)
            else:
                rows.append(dict(self.payload))
            return FakeResponse([])
        matches = [row for row in rows if self._matches(row)]
        if self.operation == "update":
            for row in matches:
                row.update(self.payload)
            matches = [dict(row) for row in matches]
        elif self.operation == "delete":
            self.client.rows[self.table_name] = [row for row in rows if not self._matches(row)]
            return FakeResponse([])
        if self.sort_key:
            matches.sort(key=lambda row: str(row.get(self.sort_key) or ""), reverse=self.descending)
        if self.row_limit is not None:
            matches = matches[:self.row_limit]
        return FakeResponse(matches)


class FakeSupabase:
    def __init__(self):
        self.rows = {}

    def table(self, name):
        return FakeQuery(self, name)


class AdminMemoryStorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake_client = FakeSupabase()
        stub = types.ModuleType("supabase")
        stub.create_client = lambda *args, **kwargs: cls.fake_client
        cls.previous_supabase_module = sys.modules.get("supabase")
        sys.modules["supabase"] = stub
        sys.modules.pop("memory_ram", None)
        cls.memory_ram = importlib.import_module("memory_ram")
        cls.memory_ram.supabase = cls.fake_client

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("memory_ram", None)
        if cls.previous_supabase_module is None:
            sys.modules.pop("supabase", None)
        else:
            sys.modules["supabase"] = cls.previous_supabase_module

    def setUp(self):
        self.fake_client.rows.clear()

    def test_memories_are_scoped_by_character_and_user(self):
        target = "123456789012345"
        self.memory_ram.add_admin_user_memory("rem", target, "Rem e eu fomos ao parque.")
        self.assertEqual(len(self.memory_ram.get_admin_user_memories("rem", target)), 1)
        self.assertEqual(self.memory_ram.get_admin_user_memories("ram", target), [])
        self.assertEqual(self.memory_ram.get_admin_user_memories("rem", "223456789012345"), [])

    def test_memory_can_be_updated_and_deleted(self):
        target = "123456789012345"
        row = self.memory_ram.add_admin_user_memory("ram", target, "Ram me entregou uma fita.")
        updated = self.memory_ram.update_admin_user_memory(
            "ram", target, row["memory_key"], "Ram me entregou uma fita azul."
        )
        self.assertEqual(updated["memory_value"], "Ram me entregou uma fita azul.")
        self.memory_ram.delete_admin_user_memory("ram", target, row["memory_key"])
        self.assertEqual(self.memory_ram.get_admin_user_memories("ram", target), [])

    def test_wrong_scope_cannot_edit_or_delete_another_memory(self):
        target = "123456789012345"
        row = self.memory_ram.add_admin_user_memory("rem", target, "Fato confirmado.")
        with self.assertRaises(ValueError):
            self.memory_ram.update_admin_user_memory("ram", target, row["memory_key"], "Alterado")
        with self.assertRaises(ValueError):
            self.memory_ram.delete_admin_user_memory("rem", "223456789012345", row["memory_key"])

    def test_invalid_user_id_and_empty_text_are_rejected(self):
        with self.assertRaises(ValueError):
            self.memory_ram.add_admin_user_memory("rem", "abc", "Memória")
        with self.assertRaises(ValueError):
            self.memory_ram.add_admin_user_memory("rem", "123456789012345", "   ")


if __name__ == "__main__":
    unittest.main()
