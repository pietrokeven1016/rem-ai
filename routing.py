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


def is_calling_rem_by_name(content: str) -> bool:
    """Reconhece vocativos/saudações à Rem (útil quando o modo ativo está na Ram)."""
    text = _fold(content)
    if not text:
        return False
    greetings = (
        r"(?:ei|oi|ola|hey|fala|fale|bom\s+dia|boa\s+tarde|boa\s+noite|"
        r"boa\s+madrugada|alo|opa|[oo])"
    )
    if re.match(rf"^\s*(?:{greetings}\s*[,!?.:;—-]?\s*)?rem\b", text):
        return True
    if re.match(rf"^\s*{greetings}\s+(?:pra|para|a|à)?\s*rem\b", text):
        return True
    if re.match(rf"^\s*rem\s*[,!?.:;—-]\s*{greetings}\b", text):
        return True
    return False


_ACTIVE_CHARACTERS: dict[tuple[str, str], str] = {}


def get_active_character(channel_id: str | int, user_id: str | int) -> str:
    """Retorna 'rem' (padrão), 'ram', 'ambas' ou 'nenhuma' para o par (canal, usuário)."""
    return _ACTIVE_CHARACTERS.get((str(channel_id), str(user_id)), "rem")


def set_active_character(channel_id: str | int, user_id: str | int, character: str) -> str:
    """Define qual irmã responde por padrão para (canal, usuário) sem precisar marcar."""
    chosen = str(character or "").strip().casefold()
    if chosen not in ("rem", "ram", "ambas", "nenhuma"):
        raise ValueError(f"Personagem inválido para alternância: {character!r}")
    key = (str(channel_id), str(user_id))
    if chosen == "rem":
        _ACTIVE_CHARACTERS.pop(key, None)
    else:
        if len(_ACTIVE_CHARACTERS) >= 5000:
            _ACTIVE_CHARACTERS.pop(next(iter(_ACTIVE_CHARACTERS)), None)
        _ACTIVE_CHARACTERS[key] = chosen
    return chosen


def clear_active_characters() -> None:
    """Limpa o estado de alternância (útil em testes)."""
    _ACTIVE_CHARACTERS.clear()
