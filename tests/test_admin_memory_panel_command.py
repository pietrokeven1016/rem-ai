import asyncio
import sys
import types
import unittest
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

from commands import handle_admin_memory_panel, RELATIONSHIP_ADMIN_ID


class FakeMessage:
    def __init__(self, author_id, content):
        self.author = SimpleNamespace(id=author_id)
        self.content = content
        self.replies = []

    async def reply(self, content, **kwargs):
        self.replies.append(content)


class AdminMemoryPanelCommandTests(unittest.IsolatedAsyncioTestCase):
    async def test_non_owner_cannot_open_panel(self):
        message = FakeMessage("123456789012345", "/painel")
        handled = await handle_admin_memory_panel(message, object())
        self.assertTrue(handled)
        self.assertIn("não tem permissão", message.replies[0])

    async def test_command_requires_exact_name(self):
        message = FakeMessage(RELATIONSHIP_ADMIN_ID, "/painel qualquer-coisa")
        handled = await handle_admin_memory_panel(message, object())
        self.assertFalse(handled)

    async def test_owner_opens_panel_through_text_fallback(self):
        calls = []
        module = types.ModuleType("admin_memory_panel")

        async def send_panel(message, memory_module):
            calls.append((message, memory_module))

        module.send_admin_memory_panel = send_panel
        old_module = sys.modules.get("admin_memory_panel")
        sys.modules["admin_memory_panel"] = module
        try:
            message = FakeMessage(RELATIONSHIP_ADMIN_ID, "/painel")
            memory_module = object()
            handled = await handle_admin_memory_panel(message, memory_module)
            self.assertTrue(handled)
            self.assertEqual(calls, [(message, memory_module)])
        finally:
            if old_module is None:
                sys.modules.pop("admin_memory_panel", None)
            else:
                sys.modules["admin_memory_panel"] = old_module


if __name__ == "__main__":
    unittest.main()
