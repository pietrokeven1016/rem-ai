import importlib
import os
import sys
import types
import unittest


class Result:
    def __init__(self, data=None):
        self.data = data or []


class Query:
    def __init__(self, store, table):
        self.store = store
        self.table = table
        self.filters = {}
        self.operation = "select"
        self.payload = None

    def select(self, *_args, **_kwargs):
        self.operation = "select"
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, _value):
        return self

    def update(self, payload):
        self.operation = "update"
        self.payload = payload
        return self

    def upsert(self, payload, **_kwargs):
        self.operation = "upsert"
        self.payload = payload
        return self

    def insert(self, payload):
        self.operation = "insert"
        self.payload = payload
        return self

    def execute(self):
        rows = self.store.setdefault(self.table, [])
        matches = [r for r in rows if all(r.get(k) == v for k, v in self.filters.items())]
        if self.operation == "select":
            return Result([r.copy() for r in matches])
        if self.operation == "update":
            for row in matches:
                row.update(self.payload)
            return Result([])
        if self.operation in {"insert", "upsert"}:
            row = next((r for r in rows if r.get("user_id") == self.payload.get("user_id")), None)
            if row is None:
                rows.append(self.payload.copy())
            else:
                row.update(self.payload)
            return Result([])
        raise AssertionError(self.operation)


class FakeSupabase:
    def __init__(self, store):
        self.store = store

    def table(self, name):
        return Query(self.store, name)


class RelationshipNullTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
        os.environ.setdefault("SUPABASE_SECRET_KEY", "unit-test-only")
        fake = types.ModuleType("supabase")
        fake.create_client = lambda *_args, **_kwargs: None
        sys.modules["supabase"] = fake
        cls.rem_memory = importlib.import_module("memory")
        cls.ram_memory = importlib.import_module("memory_ram")

    def test_rem_legacy_null_fields_are_normalized_and_updatable(self):
        store = {"user_relationships": [{
            "user_id": "11", "trust_score": None, "affinity_score": None,
            "irritation_score": None, "relationship_summary": None,
            "interaction_count": None, "updated_at": None,
        }]}
        self.rem_memory.supabase = FakeSupabase(store)
        row = self.rem_memory.get_relationship("11")
        self.assertEqual(row["trust_score"], 50)
        self.assertEqual(row["affinity_score"], 50)
        self.assertEqual(row["irritation_score"], 0)
        updated = self.rem_memory.update_relationship("11", trust_delta=-2, irritation_delta=5)
        self.assertEqual(updated["trust_score"], 48)
        self.assertEqual(updated["irritation_score"], 5)

    def test_ram_legacy_null_fields_are_normalized_and_updatable(self):
        store = {"ram_user_relationships": [{
            "user_id": "22", "trust_score": None, "affinity_score": None,
            "irritation_score": None, "relationship_summary": None,
            "interaction_count": None, "updated_at": None,
        }]}
        self.ram_memory.supabase = FakeSupabase(store)
        row = self.ram_memory.get_relationship("22")
        self.assertEqual(row["trust_score"], 50)
        self.assertEqual(row["affinity_score"], 50)
        self.assertEqual(row["irritation_score"], 0)
        updated = self.ram_memory.update_relationship("22", affinity_delta=3, irritation_delta=4)
        self.assertEqual(updated["affinity_score"], 53)
        self.assertEqual(updated["irritation_score"], 4)


if __name__ == "__main__":
    unittest.main()
