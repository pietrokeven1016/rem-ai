"""Orçamento diário individual de chamadas de IA por funcionalidade.

Impede que um sistema (ex.: romance ou histórias) consuma toda a cota dos
outros (ex.: conversas normais, memória ou Echidna).
"""
from __future__ import annotations

import os
import threading
from datetime import date

FEATURES = ("romance", "memory", "conversations", "stories", "echidna")

_DEFAULT_LIMITS = {
    "romance": 40,
    "memory": 80,
    "conversations": 250,
    "stories": 30,
    "echidna": 120,
}

_lock = threading.Lock()
_usage_day: str = ""
_usage: dict[str, int] = {}


def _normalize_feature(feature: str) -> str:
    key = str(feature or "conversations").strip().casefold()
    return key if key in _DEFAULT_LIMITS else "conversations"


def _limit_for(feature: str) -> int:
    key = _normalize_feature(feature)
    env_name = f"BUDGET_{key.upper()}_DAILY"
    raw = os.getenv(env_name)
    if raw is not None and str(raw).strip():
        try:
            return max(0, int(raw))
        except ValueError:
            pass
    return _DEFAULT_LIMITS[key]


def _roll_day_locked(today: str | None = None) -> None:
    global _usage_day
    current = today or date.today().isoformat()
    if _usage_day != current:
        _usage_day = current
        _usage.clear()


def can_consume(feature: str, amount: int = 1, today: str | None = None) -> bool:
    """Verifica se a funcionalidade ainda tem orçamento disponível hoje."""
    key = _normalize_feature(feature)
    limit = _limit_for(key)
    with _lock:
        _roll_day_locked(today)
        used = _usage.get(key, 0)
        return (used + max(0, int(amount))) <= limit


def consume(feature: str, amount: int = 1, today: str | None = None) -> bool:
    """Tenta consumir do orçamento diário da funcionalidade. Retorna True se permitido."""
    key = _normalize_feature(feature)
    limit = _limit_for(key)
    cost = max(0, int(amount))
    with _lock:
        _roll_day_locked(today)
        used = _usage.get(key, 0)
        if used + cost > limit:
            return False
        _usage[key] = used + cost
        return True


def remaining(feature: str, today: str | None = None) -> int:
    key = _normalize_feature(feature)
    limit = _limit_for(key)
    with _lock:
        _roll_day_locked(today)
        return max(0, limit - _usage.get(key, 0))


def snapshot(today: str | None = None) -> dict[str, dict[str, int]]:
    with _lock:
        _roll_day_locked(today)
        return {
            key: {
                "used": _usage.get(key, 0),
                "limit": _limit_for(key),
                "remaining": max(0, _limit_for(key) - _usage.get(key, 0)),
            }
            for key in FEATURES
        }


def reset_all() -> None:
    global _usage_day
    with _lock:
        _usage_day = ""
        _usage.clear()
