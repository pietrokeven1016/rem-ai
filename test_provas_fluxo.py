"""Testes do fluxo integrado das Provações (mapa F2, guarda de sequência e Echidna)."""
from __future__ import annotations

import os
import struct
import sys
import types
import unittest
from unittest.mock import patch

os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_SECRET_KEY", "test-secret")

# Permite importar sem supabase-py / discord.py instalados.
if "supabase" not in sys.modules or not hasattr(sys.modules["supabase"], "create_client"):
    sys.modules["supabase"] = types.SimpleNamespace(create_client=lambda *_a, **_k: None)

if "discord" not in sys.modules:
    fake_discord = types.SimpleNamespace(
        AllowedMentions=types.SimpleNamespace(none=lambda: None),
        HTTPException=Exception,
        TextChannel=object,
    )
    sys.modules["discord"] = fake_discord

import bot_echidna
import provas_acesso
import provas_engine
import provas_mapa
import provas_memoria


class FakeMemoryStore:
    STATUS_JOGANDO = "jogando"
    STATUS_CONCLUIDO = "concluido"

    def __init__(self, owner_id: str):
        self.owner_id = owner_id
        self.progress = {}
        self.interactions = {}
        self.attempts = []

    def has_progress(self, user_id):
        return str(user_id) in self.progress

    def get_progress(self, user_id):
        return self.progress.get(
            str(user_id),
            {
                "user_id": str(user_id),
                "current_stage": "P1",
                "status": "jogando",
                "completed": [],
                "hints": {},
                "equipped_title": None,
                "access": "owner",
            },
        )

    def save_progress(self, user_id, **fields):
        row = dict(self.get_progress(user_id))
        row.update(fields)
        self.progress[str(user_id)] = row
        return row

    def get_interaction(self, user_id, stage_id):
        return self.interactions.get(
            str(user_id),
            {
                "stage_id": stage_id,
                "sequence": "",
                "pending": "",
                "attempts": 0,
                "modal_done": False,
                "unlocked": False,
            },
        )

    def save_interaction(self, user_id, stage_id, **fields):
        row = dict(self.get_interaction(user_id, stage_id))
        row["stage_id"] = stage_id
        row.update(fields)
        self.interactions[str(user_id)] = row
        return row

    def clear_interaction(self, user_id):
        self.interactions.pop(str(user_id), None)

    def record_attempt(self, user_id, stage_id, answer, correct, kind="text"):
        self.attempts.append((str(user_id), stage_id, answer, correct, kind))

    def count_attempts(self, user_id, stage_id=None):
        return sum(
            1
            for uid, st, *_ in self.attempts
            if uid == str(user_id) and (stage_id is None or st == stage_id)
        )

    def complete_stage(self, user_id, stage_id):
        row = self.get_progress(user_id)
        completed = list(row.get("completed") or [])
        if stage_id not in completed:
            completed.append(stage_id)
        order = ["P1", "P2", "P3", "PR1", "PR2", "PR3", "F1", "F2", "F3"]
        idx = order.index(stage_id)
        finished = idx + 1 >= len(order)
        nxt = "" if finished else order[idx + 1]
        self.save_progress(
            user_id,
            completed=completed,
            current_stage=nxt or stage_id,
            status="concluido" if finished else "jogando",
        )
        return completed, nxt, finished

    def get_hints(self, user_id, stage_id):
        return list((self.get_progress(user_id).get("hints") or {}).get(stage_id, []))

    def get_equipped_title(self, user_id):
        return None


class ProvasMapaTests(unittest.TestCase):
    def test_render_constellation_png_is_valid_png(self):
        data = provas_mapa.render_constellation_png()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(data), 1000)
        # Primeiro chunk deve ser IHDR com largura 720 e altura 420.
        ihdr_len, ihdr_tag, width, height = struct.unpack("!I4sII", data[8:24])
        self.assertEqual(ihdr_tag, b"IHDR")
        self.assertEqual(ihdr_len, 13)
        self.assertEqual((width, height), (provas_mapa.WIDTH, provas_mapa.HEIGHT))

    def test_constellation_buffer_rewound(self):
        buf = provas_mapa.constellation_buffer()
        self.assertEqual(buf.tell(), 0)
        self.assertTrue(buf.read(8) == b"\x89PNG\r\n\x1a\n")


class ProvasFluxoTests(unittest.TestCase):
    def setUp(self):
        self.owner_id = provas_acesso.owner_id() or "928304614594449459"
        self.store = FakeMemoryStore(self.owner_id)

    def test_f2_rejects_text_submission_without_recording_error(self):
        self.store.save_progress(self.owner_id, current_stage="F2", status="jogando")
        with patch.object(provas_engine, "memoria", self.store):
            res = provas_engine.submit_answer(self.owner_id, "CHAVE")
        self.assertEqual(res["kind"], "sequencia")
        self.assertEqual(self.store.count_attempts(self.owner_id, "F2"), 0)

    def test_public_user_can_play_and_owner_only_admin(self):
        other_id = "111111111111111"
        previous_mode = provas_acesso.access_mode()
        provas_acesso.set_access("public")
        try:
            self.assertTrue(provas_acesso.is_allowed(other_id))
            self.assertFalse(provas_acesso.is_owner(other_id))
            self.assertTrue(provas_acesso.is_owner(self.owner_id))

            self.store.save_progress(other_id, current_stage="P1", status="jogando")
            with (
                patch.object(provas_memoria, "has_progress", self.store.has_progress),
                patch.object(provas_engine, "memoria", self.store),
            ):
                res = bot_echidna._check_trial_answer(other_id, "ESPELHO")
            self.assertEqual(res["kind"], "avancou")
            self.assertEqual(res["next"], "P2")
        finally:
            provas_acesso.set_access(previous_mode)

    def test_bot_echidna_evaluates_p1_answer_for_owner(self):
        self.store.save_progress(self.owner_id, current_stage="P1", status="jogando")
        with (
            patch.object(provas_memoria, "has_progress", self.store.has_progress),
            patch.object(provas_engine, "memoria", self.store),
        ):
            wrong = bot_echidna._check_trial_answer(self.owner_id, "JANELA")
            self.assertEqual(wrong["kind"], "errado")

            right = bot_echidna._check_trial_answer(self.owner_id, "espelho")
            self.assertEqual(right["kind"], "avancou")
            self.assertEqual(right["next"], "P2")

    def test_bot_echidna_ignores_text_when_on_f2(self):
        self.store.save_progress(self.owner_id, current_stage="F2", status="jogando")
        with (
            patch.object(provas_memoria, "has_progress", self.store.has_progress),
            patch.object(provas_engine, "memoria", self.store),
        ):
            res = bot_echidna._check_trial_answer(self.owner_id, "oi echidna")
        self.assertIsNone(res)


if __name__ == "__main__":
    unittest.main()
