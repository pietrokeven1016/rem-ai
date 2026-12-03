import importlib
import os
import sys
import types as pytypes
import unittest
from unittest.mock import Mock


class FakePart:
    @staticmethod
    def from_text(text):
        return {"text": text}


class FakeContent:
    def __init__(self, role, parts):
        self.role = role
        self.parts = parts


class ProviderPayloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("GEMINI_API_KEY", "unit-test")
        os.environ.setdefault("GROQ_API_KEY", "unit-test")
        if "groq" not in sys.modules:
            groq = pytypes.ModuleType("groq")
            groq.Groq = lambda **_kwargs: object()
            sys.modules["groq"] = groq
        if "google" not in sys.modules:
            google = pytypes.ModuleType("google")
            google.__path__ = []
            genai = pytypes.ModuleType("google.genai")
            genai.__path__ = []
            genai.Client = lambda **_kwargs: object()
            genai_types = pytypes.ModuleType("google.genai.types")
            genai_types.Content = FakeContent
            genai_types.Part = FakePart
            genai_types.GenerateContentConfig = lambda **kwargs: kwargs
            google.genai = genai
            sys.modules["google"] = google
            sys.modules["google.genai"] = genai
            sys.modules["google.genai.types"] = genai_types
        if "openai" not in sys.modules:
            openai = pytypes.ModuleType("openai")
            openai.OpenAI = lambda **_kwargs: object()
            sys.modules["openai"] = openai
        cls.providers = importlib.import_module("providers")

    def test_openai_payload_keeps_real_roles(self):
        messages = self.providers._build_chat_messages(
            "identidade", "mensagem atual",
            [
                {"role": "user", "content": "pergunta anterior"},
                {"role": "assistant", "content": "resposta anterior"},
            ],
        )
        self.assertEqual([m["role"] for m in messages], ["system", "user", "assistant", "user"])
        self.assertEqual(messages[-1]["content"], "mensagem atual")

    def test_gemini_payload_maps_assistant_to_model(self):
        content = self.providers._build_gemini_contents(
            "atual", [{"role": "assistant", "content": "anterior"}]
        )
        self.assertEqual(content[0].role, "model")
        self.assertEqual(content[1].role, "user")
        self.assertEqual(content[1].parts[0]["text"], "atual")

    def test_fallback_moves_to_next_configured_provider(self):
        p = self.providers
        old = {name: getattr(p, name) for name in ("gemini_client", "groq_client", "call_gemini", "call_groq")}
        try:
            p.gemini_client = object()
            p.groq_client = object()
            p.provider_cooldowns["Gemini"] = 0
            p.provider_cooldowns["Groq"] = 0
            p.call_gemini = Mock(side_effect=RuntimeError("temporary"))
            p.call_groq = Mock(return_value="resposta Groq")
            result = p.call_ai("system", "user")
            self.assertEqual(result, "resposta Groq")
            p.call_gemini.assert_called_once()
            p.call_groq.assert_called_once()
        finally:
            for name, value in old.items():
                setattr(p, name, value)
            p.provider_cooldowns["Gemini"] = 0
            p.provider_cooldowns["Groq"] = 0


if __name__ == "__main__":
    unittest.main()
