"""Testes da orientação de voz por turno (`character_voice.build_turn_voice_guidance`).

Os testes anteriores liam a função de `main.py`, onde ela não existe: em `main.py`
o nome é apenas importado de `character_voice`, então o `next(...)` levantava
`StopIteration` e o arquivo inteiro nem era coletado. Agora importamos o módulo
real.

As asserções também estavam presas a frases que foram reescritas ao longo da v7
("duas explicações", "reserva artificial", "provocação amistosa" no singular).
Elas foram trocadas por checagens do comportamento que o guia precisa garantir,
não do texto exato.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from character_voice import build_turn_voice_guidance as build  # noqa: E402


def test_ram_roswaal_mansion_question():
    result = build("ram", "Ram, você gosta de trabalhar na mansão ou fica por Roswaal?").lower()
    # Deve dar uma posição, e não fugir com "depende" ou duas explicações paralelas.
    assert "opinião" in result
    assert "roswaal" in result
    assert "não fuja definindo conceitos" in result


def test_ram_about_rem_no_artificial_secrecy():
    result = build("ram", "O que você pensa da Rem?").lower()
    assert "irmã" in result
    assert "íntima" in result or "intimidade" in result
    assert "não invente" in result


def test_rem_about_sister():
    result = build("rem", "O que é mais irritante na sua irmã Ram?").lower()
    assert "irmã" in result
    assert "íntima" in result or "intimidade" in result


def test_playful_tease():
    result = build("ram", "Aposto que você não admite que estou certo.").lower()
    assert "provocação" in result
    assert "amistos" in result


def test_invalid_character_raises():
    import pytest

    with pytest.raises(ValueError):
        build("subaru", "oi")


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_") and callable(test):
            test()
            print(f"PASS: {name}")
