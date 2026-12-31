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
            "trust_score": 50, "affinity_score": 50, "respect_score": 50,
            "intimacy_score": 20, "irritation_score": 0, "admiration_score": 0,
        }).copy()

    def update_relationship(self, user_id, trust_delta=0, affinity_delta=0,
                            irritation_delta=0, respect_delta=0,
                            intimacy_delta=0, admiration_delta=0, summary=None):
        row = self.rows.setdefault(str(user_id), {
            "trust_score": 50, "affinity_score": 50, "respect_score": 50,
            "intimacy_score": 20, "irritation_score": 0, "admiration_score": 0,
        })
        defaults = {
            "trust_score": 50, "affinity_score": 50, "respect_score": 50,
            "intimacy_score": 20, "irritation_score": 0, "admiration_score": 0,
        }
        for field, default in defaults.items():
            row.setdefault(field, default)
        for field, delta in (
            ("trust_score", trust_delta),
            ("affinity_score", affinity_delta),
            ("respect_score", respect_delta),
            ("intimacy_score", intimacy_delta),
            ("irritation_score", irritation_delta),
            ("admiration_score", admiration_delta),
        ):
            row[field] = max(0, min(100, row[field] + int(delta)))
        self.calls.append((str(user_id), trust_delta, affinity_delta, irritation_delta,
                           respect_delta, intimacy_delta, admiration_delta))
        return row.copy()


class FakeMessage:
    def __init__(self, author_id, content, mentions=None):
        self.dms = []
        self.author = SimpleNamespace(
            id=author_id, display_name="Pietro", send=self._send_dm
        )
        self.content = content
        self.mentions = mentions or []
        self.replies = []

    async def _send_dm(self, content, **kwargs):
        self.dms.append(content)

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

    async def test_owner_can_adjust_new_attributes_for_rem_and_ram(self):
        target = SimpleNamespace(id=444444444444444, display_name="Membro")
        cases = (
            ("rem", "respeito", "respect_score", "respect_delta"),
            ("rem", "intimidade", "intimacy_score", "intimacy_delta"),
            ("rem", "admiracao", "admiration_score", "admiration_delta"),
            ("ram", "respeito", "respect_score", "respect_delta"),
            ("ram", "intimidade", "intimacy_score", "intimacy_delta"),
            ("ram", "admiracao", "admiration_score", "admiration_delta"),
        )
        for character, attribute, score_field, _delta_field in cases:
            msg = FakeMessage(
                RELATIONSHIP_ADMIN_ID,
                f"!admin_relacoes ajustar {target.id} {character} {attribute} +7",
                [target],
            )
            handled = await handle_admin_relations_command(msg, self.rem, self.ram)
            self.assertTrue(handled)
            memory = self.rem if character == "rem" else self.ram
            defaults = {
                "respect_score": 50,
                "intimacy_score": 20,
                "admiration_score": 0,
            }
            expected = defaults[score_field] + 7
            self.assertEqual(memory.get_relationship(str(target.id))[score_field], expected)
            # Reset only the test fixture before the next independent case.
            memory.rows[str(target.id)][score_field] = defaults[score_field]



if __name__ == "__main__":
    unittest.main()


class AdminConsultationPermissionTests(unittest.IsolatedAsyncioTestCase):
    """A consulta de relacionamentos expõe dados privados de outra pessoa."""

    async def asyncSetUp(self):
        self.rem = FakeMemory()
        self.ram = FakeMemory()

    async def test_common_member_cannot_read_someone_elses_relationship(self):
        msg = FakeMessage("123456789012345", "!admin_relacoes 111111111111111")
        handled = await handle_admin_relations_command(msg, self.rem, self.ram)
        self.assertTrue(handled)
        self.assertIn("não tem permissão", msg.replies[0])
        # Nenhuma leitura foi feita no banco.
        self.assertEqual(self.rem.rows, {})
        self.assertEqual(self.ram.rows, {})

    async def test_admin_can_read_relationship(self):
        msg = FakeMessage(RELATIONSHIP_ADMIN_ID, "!admin_relacoes 111111111111111")
        handled = await handle_admin_relations_command(msg, self.rem, self.ram)
        self.assertTrue(handled)
        # O relatório vai por DM; no canal fica só o aviso.
        self.assertEqual(len(msg.dms), 1)
        self.assertIn("Relacionamentos", msg.dms[0])
        self.assertIn("Enviei os relacionamentos por mensagem direta", msg.replies[0])


class AdminIdsConfigurationTests(unittest.TestCase):
    """ADMIN_USER_IDS aceita vários IDs e ignora entradas inválidas."""

    def test_parse_accepts_comma_and_semicolon(self):
        from commands import _parse_admin_ids

        self.assertEqual(
            _parse_admin_ids("111111111111111, 222222222222222;abc"),
            frozenset({"111111111111111", "222222222222222"}),
        )

    def test_parse_of_empty_falls_back_to_owner(self):
        from commands import _parse_admin_ids

        self.assertEqual(_parse_admin_ids(""), frozenset())
        self.assertEqual(_parse_admin_ids(None), frozenset())
