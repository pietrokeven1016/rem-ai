import importlib
import os
import sys
import types
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_SECRET_KEY", "unit-test-only")

if "supabase" not in sys.modules:
    fake = types.ModuleType("supabase")
    fake.create_client = lambda *_args, **_kwargs: None
    sys.modules["supabase"] = fake

promises = importlib.import_module("promises")


class PromiseDetectionTests(unittest.TestCase):
    def test_tomorrow_promise_is_detected(self):
        found = promises.detect_promise("Amanhã te conto como foi a prova.")
        self.assertIsNotNone(found)
        self.assertIn("prova", found["promise_text"])

    def test_no_deadline_is_not_saved_as_promise(self):
        self.assertIsNone(promises.detect_promise("Te conto uma piada muito engraçada."))

    def test_question_is_not_mistaken_for_user_promise(self):
        self.assertIsNone(promises.detect_promise("Você pode me contar amanhã como foi a prova?"))

    def test_sensitive_content_is_not_saved(self):
        self.assertIsNone(promises.detect_promise("Amanhã te conto meu diagnóstico médico."))

    def test_due_date_uses_next_local_day(self):
        now = datetime(2026, 12, 3, 18, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        due = datetime.fromisoformat(promises.parse_due_at("Amanhã te conto", now))
        self.assertEqual(due.astimezone(ZoneInfo("America/Sao_Paulo")).date().isoformat(), "2026-12-04")

    def test_followup_keeps_the_topic_without_quoting_entire_message(self):
        rem = promises.format_followup("rem", "Amanhã te conto como foi a prova.")
        ram = promises.format_followup("ram", "Amanhã te conto como foi a prova.")
        self.assertIn("como foi a prova", rem)
        self.assertIn("como foi a prova", ram)
        self.assertNotEqual(rem, ram)

    def test_multiple_promises_only_matching_subject_is_resolved(self):
        class Query:
            def __init__(self, client):
                self.client = client
                self.action = "select"
                self.rows = client.rows
            def select(self, *_args):
                self.action = "select"
                return self
            def eq(self, *_args): return self
            def in_(self, *_args): return self
            def order(self, *_args, **_kwargs): return self
            def limit(self, *_args): return self
            def update(self, payload):
                self.action = "update"
                self.payload = payload
                return self
            def execute(self):
                if self.action == "select":
                    return types.SimpleNamespace(data=self.rows)
                self.client.updated.append(self.payload)
                return types.SimpleNamespace(data=[{}])
        class Client:
            def __init__(self):
                self.rows = [
                    {"id": 1, "promise_text": "Amanhã te conto como foi a prova de matemática."},
                    {"id": 2, "promise_text": "Depois te conto como foi a partida de Rocket League."},
                ]
                self.updated = []
            def table(self, _name): return Query(self)

        client = Client()
        old = promises.supabase
        promises.supabase = client
        try:
            count = promises.resolve_promises_from_reply(
                "rem", "123", "Passei na prova de matemática, deu certo!"
            )
        finally:
            promises.supabase = old
        self.assertEqual(count, 1)
        self.assertEqual(len(client.updated), 1)
        self.assertEqual(client.updated[0]["status"], "resolved")

    def test_ambiguous_completion_does_not_resolve_multiple_promises(self):
        class Query:
            def __init__(self, client): self.client = client; self.action = "select"
            def select(self, *_args): return self
            def eq(self, *_args): return self
            def in_(self, *_args): return self
            def order(self, *_args, **_kwargs): return self
            def limit(self, *_args): return self
            def update(self, payload): self.action = "update"; self.payload = payload; return self
            def execute(self):
                if self.action == "update": self.client.updated.append(self.payload)
                return types.SimpleNamespace(data=self.client.rows if self.action == "select" else [{}])
        class Client:
            rows = [
                {"id": 1, "promise_text": "Amanhã te conto como foi a prova."},
                {"id": 2, "promise_text": "Depois te conto como foi o jogo."},
            ]
            updated = []
            def table(self, _name): return Query(self)
        client = Client()
        old = promises.supabase
        promises.supabase = client
        try:
            count = promises.resolve_promises_from_reply("rem", "123", "Consegui, deu certo!")
        finally:
            promises.supabase = old
        self.assertEqual(count, 0)
        self.assertEqual(client.updated, [])


if __name__ == "__main__":
    unittest.main()
