import unittest
from types import SimpleNamespace

from social_memory import capture_mentioned_social_claims, build_social_context


class FakeMemory:
    def __init__(self, claims=None):
        self.saved = []
        self.claims = claims or []

    def save_social_claim(self, *args):
        self.saved.append(args)
        return True

    def get_relationship(self, _user_id):
        return {"interaction_count": 2}

    def get_social_memory_about_user(self, _user_id, limit=4):
        return self.claims[:limit]


class SocialMemoryTests(unittest.TestCase):
    def test_mentioned_claim_is_saved_with_source_and_subject(self):
        store = FakeMemory()
        target = SimpleNamespace(id=222, display_name="Yann", name="Yann", bot=False)
        saved = capture_mentioned_social_claims(
            "rem", 111, "Pietro", "Acho que @Yann é muito engraçado.", [target], store
        )
        self.assertEqual(saved, 1)
        self.assertEqual(store.saved[0][0], "222")
        self.assertEqual(store.saved[0][1], "111")
        self.assertEqual(store.saved[0][3], "Pietro")
        self.assertEqual(store.saved[0][5], "opiniao")

    def test_sensitive_or_question_content_is_not_saved(self):
        store = FakeMemory()
        target = SimpleNamespace(id=222, display_name="Yann", bot=False)
        self.assertEqual(capture_mentioned_social_claims("rem", 111, "P", "O que você acha de @Yann?", [target], store), 0)
        self.assertEqual(capture_mentioned_social_claims("rem", 111, "P", "Acho que @Yann tem um diagnóstico", [target], store), 0)
        self.assertEqual(store.saved, [])

    def test_social_context_attributes_claim_and_marks_it_unverified(self):
        store = FakeMemory([{
            "source_name": "Pietro", "claim_type": "opiniao",
            "claim_text": "Yann é engraçado", "verification_status": "nao_verificado"
        }])
        context = build_social_context("rem", [{"id": "222", "name": "Yann"}], store)
        self.assertIn("Pietro comentou", context)
        self.assertIn("não verificado", context)
        self.assertIn("não é verdade comprovada", context)

    def test_no_social_record_does_not_force_a_refusal(self):
        context = build_social_context("ram", [{"id": "222", "name": "Yann"}], FakeMemory())
        self.assertIn("Não recuse automaticamente", context)
        self.assertIn("suas próprias interações", context)


if __name__ == "__main__":
    unittest.main()
