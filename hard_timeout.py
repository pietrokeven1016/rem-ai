"""Executa função bloqueante em thread daemon com timeout rígido.

Diferente de asyncio.to_thread(), uma chamada presa em I/O de rede nunca
bloqueia o executor global nem segura `channel_lock` / `typing()` para sempre.
"""
from __future__ import annotations

import asyncio
import threading


async def run_with_hard_timeout(func, *args, timeout: float = 45.0, **kwargs):
    loop = asyncio.get_running_loop()
    future = loop.create_future()

    def _worker():
        try:
            result = func(*args, **kwargs)
        except BaseException as exc:
            if not future.done():
                try:
                    loop.call_soon_threadsafe(future.set_exception, exc)
                except RuntimeError:
                    pass
        else:
            if not future.done():
                try:
                    loop.call_soon_threadsafe(future.set_result, result)
                except RuntimeError:
                    pass

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    return await asyncio.wait_for(future, timeout=timeout)
