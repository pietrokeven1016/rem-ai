"""Detecção determinística de chamadas por nome, sem chamadas de IA."""
from __future__ import annotations

import re
import unicodedata


def _fold(text: str) -> str:
    value = str(text or "").casefold().strip()
    value = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in value if not unicodedata.combining(ch))


def is_calling_ram_by_name(content: str) -> bool:
    """Reconhece vocativos/s saudações a Ram sem confundir memória RAM do computador."""
    text = _fold(content)
    if not text or re.search(r"\bmemoria\s+ram\b", text):
        return False
    greetings = (
        r"(?:ei|oi|ola|hey|fala|fale|bom\s+dia|boa\s+tarde|boa\s+noite|"
        r"boa\s+madrugada|alo|opa|[oo])"
    )
    # Exemplos: "boa noite, Ram", "fala Ram", "Ram?", "Ram, está aí?".
    if re.match(rf"^\s*(?:{greetings}\s*[,!?.:;—-]?\s*)?ram\b", text):
        return True
    # Aceita saudação com nome no fim: "boa noite pra Ram" / "bom dia à Ram".
    if re.match(
        rf"^\s*{greetings}\s+(?:pra|para|a|à)?\s*ram\b",
        text,
    ):
        return True
    # Também reconhece "Ram, boa noite" sem capturar referências no meio de frases.
    if re.match(rf"^\s*ram\s*[,!?.:;—-]\s*{greetings}\b", text):
        return True
    return False


def is_calling_echidna_by_name(content: str) -> bool:
    """Reconhece vocativos e saudações a Echidna.

    O canal da Echidna é exclusivo, então basta ela ser chamada — mas a
    chamada precisa ser dela, não uma referência no meio de uma frase.
    """
    text = _fold(content)
    if not text:
        return False
    greetings = (
        r"(?:ei|oi|ola|hey|fala|fale|bom\s+dia|boa\s+tarde|boa\s+noite|"
        r"boa\s+madrugada|alo|opa|[oo]|dona|senhora|bruxa)"
    )
    if re.match(rf"^\s*(?:{greetings}\s*[,!?.:;—-]?\s*)?echidna\b", text):
        return True
    if re.match(rf"^\s*{greetings}\s+(?:pra|para|a|à)?\s*echidna\b", text):
        return True
    if re.match(rf"^\s*echidna\s*[,!?.:;—-]\s*{greetings}\b", text):
        return True
    return False
