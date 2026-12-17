import unittest

from routing import is_calling_ram_by_name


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


if __name__ == "__main__":
    unittest.main()
