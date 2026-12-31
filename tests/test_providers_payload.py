import importlib
import os
import sys
import types as pytypes
import unittest
import threading
from concurrent.futures import ThreadPoolExecutor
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
        # Parte pode ser dict (stub local) ou objeto Part (SDK real já
        # importado por outro teste): ler dos dois jeitos.
        parte = content[1].parts[0]
        texto = parte["text"] if isinstance(parte, dict) else parte.text
        self.assertEqual(texto, "atual")

    def test_nvidia_uses_openai_compatible_chat_payload(self):
        p = self.providers
        old_client, old_model = p.nvidia_client, p.NVIDIA_MODEL

        class FakeCompletions:
            def __init__(self):
                self.kwargs = None

            def create(self, **kwargs):
                self.kwargs = kwargs
                return object()

        fake = FakeCompletions()
        p.nvidia_client = pytypes.SimpleNamespace(
            chat=pytypes.SimpleNamespace(completions=fake))
        p.NVIDIA_MODEL = "nvidia/test-model"
        old_extract = p.extract_openai_text
        p.extract_openai_text = lambda _response: "resposta NVIDIA"
        try:
            answer = p.call_nvidia(
                "identidade", "mensagem atual", 0.7, 123,
                conversation_history=[{"role": "user", "content": "anterior"}],
            )
            self.assertEqual(answer, "resposta NVIDIA")
            self.assertEqual(fake.kwargs["model"], "nvidia/test-model")
            self.assertEqual(
                [m["role"] for m in fake.kwargs["messages"]],
                ["system", "user", "user"],
            )
            self.assertEqual(fake.kwargs["max_tokens"], 123)
        finally:
            p.nvidia_client, p.NVIDIA_MODEL = old_client, old_model
            p.extract_openai_text = old_extract

    def test_two_character_requests_do_not_serialize_on_global_provider_lock(self):
        p = self.providers
        old = {
            name: getattr(p, name)
            for name in ("gemini_client", "groq_client", "openrouter_client", "call_gemini")
        }
        barrier = threading.Barrier(2)
        try:
            p.gemini_client = object()
            p.groq_client = None
            p.openrouter_client = None
            p.provider_cooldowns["Gemini"] = 0

            def concurrent_gemini(*_args, **_kwargs):
                barrier.wait(timeout=2)
                return "resposta simultânea"

            p.call_gemini = concurrent_gemini
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(p.call_ai, "system", "user") for _ in range(2)]
                self.assertEqual([future.result(timeout=3) for future in futures], [
                    "resposta simultânea", "resposta simultânea"
                ])
        finally:
            for name, value in old.items():
                setattr(p, name, value)
            p.provider_cooldowns["Gemini"] = 0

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
            result = p.call_ai("system", "user", difficulty="normal")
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
