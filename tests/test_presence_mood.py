import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from presence_mood import character_ambient, mood_prompt_line


class PresenceMoodTests(unittest.TestCase):
    def at(self, hour, weekday=3):
        # 2026-12-03 is Thursday (weekday 3).
        return datetime(2026, 12, 3 + ((weekday - 3) % 7), hour, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))

    def test_ram_is_grumpier_in_the_morning(self):
        data = character_ambient("ram", self.at(7))
        self.assertIn("ranzinza", data["mood_instruction"])
        self.assertEqual(data["presence"], "Acordando de mau humor")

    def test_rem_is_tired_late_at_night(self):
        data = character_ambient("rem", self.at(23))
        self.assertIn("cansada", data["mood_instruction"])
        self.assertEqual(data["presence"], "Descansando")
        self.assertEqual(data["status"], "idle")

    def test_ram_rest_status_in_afternoon(self):
        data = character_ambient("ram", self.at(15))
        self.assertEqual(data["presence"], "Descansando no sofá")

    def test_mood_prompt_is_local_instruction(self):
        text = mood_prompt_line("rem", self.at(20))
        self.assertIn("Horário local", text)
        self.assertIn("Preparando o chá", text)
        self.assertIn("não invente", text.casefold())


if __name__ == "__main__":
    unittest.main()
