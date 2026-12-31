"""Contador informativo de chamadas de IA por funcionalidade.

Não existe limite diário interno: as chamadas seguem para os provedores
configurados. Os próprios provedores ainda podem aplicar cotas, rate limits,
créditos e períodos temporários de espera.

O módulo mantém a API antiga (consume/can_consume/remaining/snapshot) para não
quebrar integrações e painéis existentes. ``consume`` agora apenas registra o
uso e nunca bloqueia uma chamada por quantidade diária.
"""
from __future__ import annotations

import threading
from datetime import date

FEATURES = ("romance", "memory", "conversations", "stories", "echidna")

_lock = threading.Lock()
_usage_day: str = ""
_usage: dict[str, int] = {}


def _normalize_feature(feature: str) -> str:
    key = str(feature or "conversations").strip().casefold()
    return key if key in FEATURES else "conversations"


def _roll_day_locked(today: str | None = None) -> None:
    """Mantém estatísticas diárias sem impor um teto de chamadas."""
    global _usage_day
    current = today or date.today().isoformat()
    if _usage_day != current:
        _usage_day = current
        _usage.clear()


def can_consume(feature: str, amount: int = 1, today: str | None = None) -> bool:
    """Sempre permite a chamada; não há cota diária interna."""
    _normalize_feature(feature)  # valida/normaliza a categoria por compatibilidade
    max(0, int(amount))
    with _lock:
        _roll_day_locked(today)
    return True


def consume(feature: str, amount: int = 1, today: str | None = None) -> bool:
    """Registra o uso e sempre retorna True, sem bloquear por volume diário."""
    key = _normalize_feature(feature)
    cost = max(0, int(amount))
    with _lock:
        _roll_day_locked(today)
        _usage[key] = _usage.get(key, 0) + cost
    return True


def remaining(feature: str, today: str | None = None) -> None:
    """Retorna None porque não há quantidade diária restante a calcular."""
    _normalize_feature(feature)
    with _lock:
        _roll_day_locked(today)
    return None


def snapshot(today: str | None = None) -> dict[str, dict[str, int | None]]:
    """Expõe contadores para diagnóstico; ``limit`` e ``remaining`` são ilimitados."""
    with _lock:
        _roll_day_locked(today)
        return {
            key: {
                "used": _usage.get(key, 0),
                "limit": None,
                "remaining": None,
            }
            for key in FEATURES
        }


def reset_all() -> None:
    """Limpa apenas as estatísticas locais (útil para testes e diagnóstico)."""
    global _usage_day
    with _lock:
        _usage_day = ""
        _usage.clear()
