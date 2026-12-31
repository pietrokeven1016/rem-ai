import unittest

from routing import (
    clear_active_characters,
    get_active_character,
    is_calling_ram_by_name,
    is_calling_rem_by_name,
    set_active_character,
)


class RamNameRoutingTests(unittest.TestCase):
    def test_common_greetings_route_to_ram(self):
        for message in (
            "boa noite ram",
            "boa noite, Ram",
            "bom dia Ram!",
            "boa tarde, ram",
            "fala, Ram",
            "ei Ram, está aí?",
            "Ram?",
            "Ram, boa noite",
            "olá Ram",
        ):
            with self.subTest(message=message):
                self.assertTrue(is_calling_ram_by_name(message))

    def test_computer_memory_is_not_a_vocative(self):
        self.assertFalse(is_calling_ram_by_name("quanto de memória RAM tem esse computador?"))
        self.assertFalse(is_calling_ram_by_name("preciso comprar uma memória RAM"))

    def test_mid_sentence_mention_is_not_enough(self):
        self.assertFalse(is_calling_ram_by_name("Rem, o que você pensa da Ram?"))
        self.assertFalse(is_calling_ram_by_name("A Ram trabalha na mansão."))

    def test_rem_vocative_and_active_character_switching(self):
        self.assertTrue(is_calling_rem_by_name("oi Rem"))
        self.assertTrue(is_calling_rem_by_name("Rem, tudo bem?"))
        self.assertFalse(is_calling_rem_by_name("a Rem gosta de cozinhar"))

        clear_active_characters()
        try:
            self.assertEqual(get_active_character("10", "20"), "rem")
            set_active_character("10", "20", "ram")
            self.assertEqual(get_active_character("10", "20"), "ram")
            # Outro usuário no mesmo canal continua na Rem
            self.assertEqual(get_active_character("10", "99"), "rem")
            set_active_character("10", "20", "rem")
            self.assertEqual(get_active_character("10", "20"), "rem")
            set_active_character("10", "20", "ambas")
            self.assertEqual(get_active_character("10", "20"), "ambas")
            set_active_character("10", "20", "nenhuma")
            self.assertEqual(get_active_character("10", "20"), "nenhuma")
        finally:
            clear_active_characters()


if __name__ == "__main__":
    unittest.main()
