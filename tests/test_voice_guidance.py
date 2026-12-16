"""Testes simples para a camada de orientação contextual de voz."""
import ast
import re
from pathlib import Path

SOURCE = Path(__file__).with_name("main.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
NODE = next(node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name == "build_turn_voice_guidance")
MODULE = ast.Module(body=[NODE], type_ignores=[])
namespace = {"re": re}
exec(compile(MODULE, "main.py", "exec"), namespace)
build = namespace["build_turn_voice_guidance"]


def test_ram_roswaal_mansion_question():
    result = build("ram", "Ram, você gosta de trabalhar na mansão ou fica por Roswaal?")
    assert "duas explicações" in result.lower()


def test_ram_about_rem_no_artificial_secrecy():
    result = build("ram", "O que você pensa da Rem?")
    assert "intimidade" in result.lower()
    assert "reserva artificial" in result.lower()


def test_rem_about_sister():
    result = build("rem", "O que é mais irritante na sua irmã Ram?")
    assert "intimidade" in result.lower()


def test_playful_tease():
    result = build("ram", "Aposto que você não admite que estou certo.")
    assert "provocação amistosa" in result.lower()


if __name__ == "__main__":
    tests = [test_ram_roswaal_mansion_question, test_ram_about_rem_no_artificial_secrecy, test_rem_about_sister, test_playful_tease]
    for test in tests:
        test()
        print(f"PASS: {test.__name__}")
