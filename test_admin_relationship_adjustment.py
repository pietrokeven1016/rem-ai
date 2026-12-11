import unittest
import sys
from types import SimpleNamespace

try:
    import discord  # noqa: F401
except ModuleNotFoundError:
    class _AllowedMentions:
        @staticmethod
        def none():
            return None
    sys.modules["discord"] = SimpleNamespace(
        AllowedMentions=_AllowedMentions,
        utils=SimpleNamespace(escape_markdown=lambda value: value),
    )

from commands import handle_admin_relations_command, RELATIONSHIP_ADMIN_ID


class FakeMemory:
    def __init__(self):
        self.rows = {}
        self.calls = []

    def get_relationship(self, user_id):
        return self.rows.setdefault(str(user_id), {
            "trust_score": 50, "affinity_score": 50, "irritation_score": 0
        }).copy()

    def update_relationship(self, user_id, trust_delta=0, affinity_delta=0,
                            irritation_delta=0, summary=None):
        row = self.rows.setdefault(str(user_id), {
            "trust_score": 50, "affinity_score": 50, "irritation_score": 0
        })
        for field, delta in (
            ("trust_score", trust_delta),
            ("affinity_score", affinity_delta),
            ("irritation_score", irritation_delta),
        ):
            row[field] = max(0, min(100, row[field] + int(delta)))
        self.calls.append((str(user_id), trust_delta, affinity_delta, irritation_delta))
        return row.copy()


class FakeMessage:
    def __init__(self, author_id, content, mentions=None):
        self.author = SimpleNamespace(id=author_id, display_name="Pietro")
        self.content = content
        self.mentions = mentions or []
        self.replies = []

    async def reply(self, content, **kwargs):
        self.replies.append(content)


class AdminRelationshipCommandTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.rem = FakeMemory()
        self.ram = FakeMemory()

    async def test_only_configured_owner_can_adjust(self):
        msg = FakeMessage("123456789012345", "!admin_relacoes ajustar eu rem confianca +10")
        handled = await handle_admin_relations_command(msg, self.rem, self.ram)
        self.assertTrue(handled)
        self.assertIn("não tem permissão", msg.replies[0])
        self.assertEqual(self.rem.calls, [])

    async def test_owner_can_adjust_rem_for_another_member(self):
        target = SimpleNamespace(id=222222222222222, display_name="Membro")
        msg = FakeMessage(
            RELATIONSHIP_ADMIN_ID,
            "!admin_relacoes ajustar @Membro rem afinidade +20",
            [target],
        )
        # A menção real do Discord chega como token numérico; o fake usa o ID explícito.
        msg.content = f"!admin_relacoes ajustar {target.id} rem afinidade +20"
        handled = await handle_admin_relations_command(msg, self.rem, self.ram)
        self.assertTrue(handled)
        self.assertEqual(self.rem.get_relationship(str(target.id))["affinity_score"], 70)
        self.assertEqual(self.ram.calls, [])
        self.assertIn("70", msg.replies[0])

    async def test_owner_can_lower_ram_irritation_for_self(self):
        msg = FakeMessage(
            RELATIONSHIP_ADMIN_ID,
            "!admin_relacoes ajustar eu ram irritacao -10",
        )
        self.ram.rows[RELATIONSHIP_ADMIN_ID] = {
            "trust_score": 50, "affinity_score": 50, "irritation_score": 35
        }
        await handle_admin_relations_command(msg, self.rem, self.ram)
        self.assertEqual(
            self.ram.get_relationship(RELATIONSHIP_ADMIN_ID)["irritation_score"], 25
        )
        self.assertEqual(self.rem.calls, [])

    async def test_adjustments_are_clamped_by_storage(self):
        self.rem.rows["333333333333333"] = {
            "trust_score": 98, "affinity_score": 50, "irritation_score": 0
        }
        msg = FakeMessage(
            RELATIONSHIP_ADMIN_ID,
            "!admin_relacoes ajustar 333333333333333 rem confianca +20",
        )
        await handle_admin_relations_command(msg, self.rem, self.ram)
        self.assertEqual(
            self.rem.get_relationship("333333333333333")["trust_score"], 100
        )


if __name__ == "__main__":
    unittest.main()
