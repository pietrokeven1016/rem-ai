"""Regressões para registro dos eventos Discord e tarefas assíncronas."""
import ast
import asyncio
from pathlib import Path
import unittest


MAIN_PATH = Path(__file__).resolve().parents[1] / "main.py"


class DiscordEventRegistrationTests(unittest.TestCase):
    def test_each_client_registers_a_real_on_message_event(self):
        tree = ast.parse(MAIN_PATH.read_text(encoding="utf-8"))
        registrations = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "on_message":
                for decorator in node.decorator_list:
                    target = decorator.func if isinstance(decorator, ast.Call) else decorator
                    if isinstance(target, ast.Attribute):
                        if target.attr == "event" and isinstance(target.value, ast.Name):
                            registrations.append(target.value.id)
        self.assertCountEqual(registrations, ["bot", "ram_bot"])

    def test_dispatch_helpers_are_not_registered_as_events(self):
        tree = ast.parse(MAIN_PATH.read_text(encoding="utf-8"))
        bad_registrations = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "event" and node.args:
                    arg = node.args[0]
                    if isinstance(arg, ast.Name) and arg.id.endswith("_message_dispatch"):
                        bad_registrations.append(arg.id)
        self.assertEqual(bad_registrations, [])


class BackgroundTaskTests(unittest.IsolatedAsyncioTestCase):
    async def test_duplicate_coroutine_is_closed_and_existing_task_reused(self):
        tree = ast.parse(MAIN_PATH.read_text(encoding="utf-8"))
        wanted = {"_background_task_finished", "start_background_task"}
        nodes = [
            node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in wanted
        ]
        namespace = {"asyncio": asyncio, "background_tasks": {}, "print": lambda *a, **k: None}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(MAIN_PATH), "exec"), namespace)

        async def worker():
            await asyncio.sleep(0.05)

        first = namespace["start_background_task"]("same", worker())
        duplicate_coro = worker()
        second = namespace["start_background_task"]("same", duplicate_coro)
        self.assertIs(first, second)
        self.assertTrue(duplicate_coro.cr_frame is None)
        await first


if __name__ == "__main__":
    unittest.main()
