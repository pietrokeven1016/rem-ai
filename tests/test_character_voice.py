import unittest

from character_voice import (
    COMMON_IDENTITY_RULES,
    ECHIDNA_PERSONALITY,
    ECHIDNA_VOICE_GUIDE,
    RAM_PERSONALITY,
    REM_PERSONALITY,
    build_turn_voice_guidance,
    clean_shared_event_evidence,
    is_specific_sister_episode_request,
    is_specific_sister_habit_request,
    mentions_counterpart,
    roswaal_facts_for_context,
    safe_unverified_episode_reply,
    safe_known_sister_habit_reply,
    should_include_shared_sister_context,
    sister_facts_for_context,
    strip_own_vocative,
)


class CharacterVoiceTests(unittest.TestCase):
    def test_au_timeline_is_explicit(self):
        self.assertIn("manteve todas as lembranças", COMMON_IDENTITY_RULES)
        self.assertIn("Não use acontecimentos posteriores ao arco 3", COMMON_IDENTITY_RULES)
        self.assertIn("Retorno pela Morte", COMMON_IDENTITY_RULES)

    def test_personalities_are_distinct(self):
        self.assertIn("competente", REM_PERSONALITY.casefold())
        self.assertIn("insegurança", REM_PERSONALITY.casefold())
        self.assertIn("devotada", RAM_PERSONALITY.casefold())
        self.assertIn("língua afiada", RAM_PERSONALITY.casefold())
        self.assertNotEqual(REM_PERSONALITY, RAM_PERSONALITY)

    def test_echidna_can_chat_casually_and_use_intellectual_topics_occasionally(self):
        combined = (ECHIDNA_PERSONALITY + "\n" + ECHIDNA_VOICE_GUIDE).casefold()
        self.assertIn("conversas cotidianas", combined)
        self.assertIn("profundidade intelectual — ocasional", combined)
        self.assertIn("não transforme um comentário simples em análise", combined)
        self.assertNotIn("uma conversa com echidna tem mais perguntas dela do que respostas", combined)

    def test_own_vocative_is_stripped_for_intent_only(self):
        self.assertEqual(
            strip_own_vocative("Rem, você está aí?", "rem"),
            "você está aí?",
        )
        self.assertEqual(
            strip_own_vocative("Ram, fale comigo.", "ram"),
            "fale comigo.",
        )

    def test_counterpart_detection(self):
        self.assertTrue(mentions_counterpart("rem", "Rem, o que acha da Ram?"))
        self.assertTrue(mentions_counterpart("ram", "Ram, fale da Rem."))
        self.assertFalse(mentions_counterpart("rem", "Rem, você está aí?"))
        self.assertFalse(mentions_counterpart("ram", "Ram, você está aí?"))

    def test_specific_habit_requests_use_only_grounded_general_traits(self):
        self.assertTrue(is_specific_sister_habit_request(
            "rem", "Rem, qual mania da Ram costuma te irritar?"
        ))
        self.assertTrue(is_specific_sister_habit_request(
            "ram", "Ram, que hábito da Rem mais te irrita?"
        ))
        self.assertFalse(is_specific_sister_habit_request(
            "ram", "Ram, você gosta de trabalhar na mansão?"
        ))
        rem_reply = safe_known_sister_habit_reply("rem")
        ram_reply = safe_known_sister_habit_reply("ram")
        self.assertIn("tarefas da mansão", rem_reply)
        self.assertIn("assumir mais tarefas", ram_reply)
        for answer in (rem_reply, ram_reply):
            self.assertNotIn("despensa", answer.casefold())
            self.assertNotIn("pão", answer.casefold())

    def test_shared_event_evidence_strips_ids_and_generated_bot_tail(self):
        raw = (
            "[message:123] [user:987] Membro: disse que houve uma festa | Rem: resposta inventada\n"
            "[message:456] [user:654] Membro: outra mensagem"
        )
        cleaned = clean_shared_event_evidence(raw)
        self.assertIn("Membro: disse que houve uma festa", cleaned)
        self.assertNotIn("987", cleaned)
        self.assertNotIn("123", cleaned)
        self.assertNotIn("resposta inventada", cleaned)

    def test_specific_episode_requests_are_detected(self):
        self.assertTrue(is_specific_sister_episode_request(
            "ram", "Ram, você se lembra de alguma situação engraçada entre você e Rem?"
        ))
        self.assertFalse(is_specific_sister_episode_request(
            "ram", "Ram, você acha a Rem dedicada?"
        ))

    def test_unverified_episode_reply_does_not_invent_anecdotes(self):
        for character in ("rem", "ram"):
            answer = safe_unverified_episode_reply(character, chooser=lambda items: items[0])
            self.assertNotIn("despensa", answer.casefold())
            self.assertNotIn("pão", answer.casefold())
            self.assertTrue(answer.strip())

    def test_sister_and_roswaal_facts_are_general_not_episodes(self):
        rem_facts = sister_facts_for_context("rem")
        ram_facts = sister_facts_for_context("ram")
        roswaal_facts = roswaal_facts_for_context()
        self.assertIn("prodígio", rem_facts.casefold())
        self.assertIn("tarefas domésticas", ram_facts.casefold())
        self.assertIn("escolha", roswaal_facts.casefold())
        self.assertNotIn("ficou presa", rem_facts.casefold())

    def test_turn_guidance_targets_current_question(self):
        rem_guidance = build_turn_voice_guidance(
            "rem", "Rem, você acha que gentileza tem limite?"
        )
        ram_guidance = build_turn_voice_guidance(
            "ram", "Ram, você realmente seguiria Roswaal?"
        )
        self.assertIn("opinião", rem_guidance.casefold())
        self.assertIn("roswaal-sama", ram_guidance.casefold())
        self.assertIn("diretamente", rem_guidance.casefold())

    def test_shared_context_only_when_relevant(self):
        self.assertTrue(should_include_shared_sister_context("O que acha da Ram?", "rem"))
        self.assertTrue(should_include_shared_sister_context("Roswaal-sama", "ram"))
        self.assertFalse(should_include_shared_sister_context("Qual a capital?", "rem"))


if __name__ == "__main__":
    unittest.main()
