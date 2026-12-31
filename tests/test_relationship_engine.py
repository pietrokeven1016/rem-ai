import unittest

from relationship_engine import (
    classify_relationship_event,
    describe_relationship,
    relationship_deltas,
    relationship_event_worth_checking,
    relationship_attribute_deltas,
    relationship_attribute_context,
    relationship_stage,
)


class RelationshipEngineTests(unittest.TestCase):
    def test_clear_direct_insult_is_classified(self):
        event = classify_relationship_event(
            "ram", "Ram, você é uma idiota.", relationship={}
        )
        self.assertEqual(event["event"], "insult")
        self.assertEqual(event["target"], "character")
        self.assertEqual(event["severity"], 2)

    def test_sister_insult_activates_protective_relationship(self):
        event = classify_relationship_event(
            "rem", "Rem, a Ram é inútil.", relationship={}
        )
        self.assertEqual(event["event"], "insult")
        self.assertEqual(event["target"], "sister")

    def test_mild_banter_with_laughter_does_not_damage_relationship(self):
        event = classify_relationship_event(
            "ram",
            "Ram, sua convencida kkkkk, estou brincando.",
            relationship={"trust_score": 70, "affinity_score": 75, "irritation_score": 0},
        )
        self.assertEqual(event["event"], "playful_tease")

    def test_mild_teasing_in_close_relationship_is_not_over_penalized(self):
        event = classify_relationship_event(
            "ram",
            "Ram, você é muito chata.",
            relationship={"trust_score": 70, "affinity_score": 72, "irritation_score": 5},
        )
        self.assertEqual(event["event"], "playful_tease")

    def test_repeated_mild_insults_stop_being_treated_as_banter(self):
        history = [
            {"role": "user", "content": "Ram, você é chata."},
            {"role": "user", "content": "Ram, você é muito convencida."},
            {"role": "user", "content": "Ram, você é irritante."},
        ]
        event = classify_relationship_event(
            "ram",
            "Ram, você é chata de novo.",
            history=history,
            relationship={"trust_score": 70, "affinity_score": 72, "irritation_score": 5},
        )
        self.assertEqual(event["event"], "insult")
        self.assertEqual(event["severity"], 1)

    def test_third_party_insults_in_history_do_not_turn_banter_into_repeated_abuse(self):
        history = [
            {"role": "user", "content": "Meu amigo é um idiota."},
            {"role": "user", "content": "Aquele cara é um babaca."},
            {"role": "user", "content": "Ela me chamou de burro."},
        ]
        event = classify_relationship_event(
            "rem", "Rem, você é chata kkkkk.", history=history,
            relationship={"trust_score": 50, "affinity_score": 50, "irritation_score": 0},
        )
        self.assertEqual(event["event"], "playful_tease")

    def test_quote_about_third_party_does_not_damage_relationship(self):
        event = classify_relationship_event(
            "rem", "Meu amigo me chamou de idiota ontem.", relationship={}
        )
        self.assertEqual(event["event"], "neutral")

    def test_negated_insult_does_not_damage_relationship(self):
        event = classify_relationship_event(
            "rem", "Rem, você não é burra.", relationship={}
        )
        self.assertEqual(event["event"], "neutral")

    def test_kindness_increases_affinity_gradually(self):
        event = classify_relationship_event(
            "rem", "Obrigado pela ajuda, gosto de conversar com você.", relationship={}
        )
        self.assertEqual(event["event"], "kindness")
        self.assertEqual(relationship_deltas("kindness"), (1, 2, -2))

    def test_dislike_is_not_misclassified_as_kindness(self):
        event = classify_relationship_event(
            "ram", "Ram, não gosto de você.", relationship={}
        )
        self.assertEqual(event["event"], "insult")

    def test_apology_only_changes_relationship_when_relevant(self):
        no_history = classify_relationship_event(
            "rem", "Desculpa pela demora.", relationship={"irritation_score": 0}
        )
        sincere = classify_relationship_event(
            "rem", "Me desculpa por ter te tratado mal.", relationship={"irritation_score": 30}
        )
        self.assertEqual(no_history["event"], "neutral")
        self.assertEqual(sincere["event"], "apology")
        self.assertEqual(relationship_deltas("apology"), (4, 2, -12))

    def test_short_apology_is_accepted_when_relationship_is_irritated(self):
        event = classify_relationship_event(
            "ram", "Desculpa.", relationship={"irritation_score": 18}
        )
        self.assertEqual(event["event"], "apology")

    def test_short_apology_does_not_change_neutral_relationship(self):
        event = classify_relationship_event(
            "ram", "Desculpa.", relationship={"irritation_score": 0}
        )
        self.assertEqual(event["event"], "neutral")

    def test_relationship_profiles_are_character_specific(self):
        hostile = {"trust_score": 15, "affinity_score": 20, "irritation_score": 70}
        rem_text = describe_relationship("rem", hostile).casefold()
        ram_text = describe_relationship("ram", hostile).casefold()
        self.assertIn("formal, fria e breve", rem_text)
        self.assertIn("seca e visivelmente impaciente", ram_text)
        self.assertNotEqual(rem_text, ram_text)

    def test_relationship_profiles_distinguish_friend_and_stranger(self):
        close = {"trust_score": 85, "affinity_score": 90, "irritation_score": 0}
        neutral = {"trust_score": 50, "affinity_score": 50, "irritation_score": 0}
        self.assertIn("confia nesta pessoa", describe_relationship("rem", close))
        self.assertIn("ainda está conhecendo", describe_relationship("rem", neutral))
        self.assertIn("confortável com esta pessoa", describe_relationship("ram", close))

    def test_relationship_event_precheck_is_lightweight(self):
        self.assertTrue(relationship_event_worth_checking("Ram, você é convencida."))
        self.assertTrue(relationship_event_worth_checking("Obrigado pela ajuda."))
        self.assertFalse(relationship_event_worth_checking("O céu está bonito hoje."))

    def test_severe_direct_insult_moves_relationship_to_strained(self):
        event = classify_relationship_event(
            "ram", "Ram, você é uma imbecil.", relationship={}
        )
        self.assertEqual(event["event"], "insult")
        updated = {"trust_score": 45, "affinity_score": 47, "irritation_score": 12}
        profile = describe_relationship("ram", updated)
        self.assertIn("incomodada", profile)
        self.assertIn("mais seca", profile)

    def test_explicit_playful_marker_protects_new_relationship_from_mild_tease(self):
        event = classify_relationship_event(
            "rem", "Rem, você é chata kkkkk, estou brincando.", relationship={}
        )
        self.assertEqual(event["event"], "playful_tease")

    def test_hostile_profile_requires_persistent_pattern(self):
        strained = describe_relationship(
            "rem", {"trust_score": 45, "affinity_score": 45, "irritation_score": 12}
        )
        hostile = describe_relationship(
            "rem", {"trust_score": 20, "affinity_score": 25, "irritation_score": 50}
        )
        self.assertIn("desconfortável", strained)
        self.assertIn("muito irritada", hostile)

    def test_third_party_quote_with_direct_pronoun_is_not_attributed_to_character(self):
        event = classify_relationship_event(
            "ram", "Ram, meu amigo disse que você é idiota.", relationship={}
        )
        self.assertEqual(event["event"], "neutral")

    def test_direct_insult_updates_only_the_addressed_characters_relationship(self):
        rem_event = classify_relationship_event(
            "rem", "Rem, você é uma idiota.", relationship={}
        )
        ram_event = classify_relationship_event(
            "ram", "Ram, você é uma idiota.", relationship={}
        )
        self.assertEqual(rem_event["event"], "insult")
        self.assertEqual(ram_event["event"], "insult")
        self.assertEqual(rem_event["target"], "character")
        self.assertEqual(ram_event["target"], "character")

    def test_insult_to_sister_activates_protective_relationship(self):
        event = classify_relationship_event(
            "ram", "Ram, Rem é uma idiota.", relationship={}
        )
        self.assertEqual(event["event"], "insult")
        self.assertEqual(event["target"], "sister")

    def test_third_party_insult_does_not_cancel_a_thank_you(self):
        event = classify_relationship_event(
            "rem",
            "Obrigado pela ajuda. Meu amigo disse que você é idiota, mas eu não concordo.",
            relationship={},
        )
        self.assertEqual(event["event"], "kindness")

    def test_insult_using_character_name_in_third_person_is_detected(self):
        event = classify_relationship_event(
            "rem", "A Rem é uma idiota.", relationship={}
        )
        self.assertEqual(event["event"], "insult")
        self.assertEqual(event["target"], "character")

    def test_bare_insult_is_treated_as_direct_when_message_is_known_to_be_targeted(self):
        event = classify_relationship_event(
            "ram", "Idiota.", relationship={}, assume_directed=True
        )
        self.assertEqual(event["event"], "insult")
        self.assertEqual(event["target"], "character")

    def test_bare_insult_is_ambiguous_without_direct_target(self):
        event = classify_relationship_event(
            "rem", "Idiota.", relationship={}, assume_directed=False
        )
        self.assertEqual(event["event"], "neutral")

    def test_direct_compliment_variants_are_recognized(self):
        event = classify_relationship_event(
            "ram", "Ram, você é muito inteligente e legal.", relationship={}
        )
        self.assertEqual(event["event"], "kindness")

    def test_sister_trait_insult_is_detected_as_protective_target(self):
        event = classify_relationship_event(
            "rem", "Rem, sua irmã é preguiçosa.", relationship={}
        )
        self.assertEqual(event["event"], "insult")
        self.assertEqual(event["target"], "sister")


if __name__ == "__main__":
    unittest.main()


class AdvancedRelationshipTests(unittest.TestCase):
    def test_relationship_stages_are_not_based_only_on_message_count(self):
        self.assertEqual(relationship_stage({"interaction_count": 0}), "Desconhecido")
        self.assertEqual(relationship_stage({"interaction_count": 1}), "Conhecido")
        # Interações sem qualquer sinal significativo não criam proximidade automática.
        self.assertEqual(relationship_stage({"interaction_count": 40}), "Conhecido")
        self.assertEqual(relationship_stage({"interaction_count": 5, "trust_score": 56}), "Convivência")

    def test_special_bond_requires_attributes_and_memories(self):
        strong = {
            "interaction_count": 50, "trust_score": 85, "affinity_score": 82,
            "respect_score": 78, "intimacy_score": 70, "admiration_score": 55,
            "irritation_score": 0,
        }
        self.assertEqual(relationship_stage(strong, memory_count=0), "Confiança")
        self.assertEqual(relationship_stage(strong, memory_count=2), "Vínculo especial")

    def test_axes_evolve_independently(self):
        achievement = relationship_attribute_deltas("achievement")
        self.assertEqual(achievement["admiration_delta"], 3)
        self.assertEqual(achievement["affinity_delta"], 0)
        kept = relationship_attribute_deltas("promise_kept")
        self.assertGreater(kept["trust_delta"], kept["affinity_delta"])
        self.assertIn("intimidade", relationship_attribute_context("echidna", {
            "trust_score": 80, "affinity_score": 20, "respect_score": 90,
            "intimacy_score": 15, "irritation_score": 0, "admiration_score": 70,
        }).casefold())

    def test_specific_events_are_recognized_without_generic_affinity_gain(self):
        cases = [
            ("rem", "Rem, cumpri a promessa que te fiz.", "promise_kept"),
            ("ram", "Ram, quero te ajudar.", "help"),
            ("echidna", "Echidna, vi isso e lembrei de você.", "interest"),
            ("shaula", "Shaula, essa conversa significou muito.", "memorable_conversation"),
        ]
        for character, message, expected in cases:
            with self.subTest(character=character):
                self.assertEqual(classify_relationship_event(character, message)["event"], expected)

