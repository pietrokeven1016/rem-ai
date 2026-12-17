"""Cache curto de contexto: evita remontar o prompt inteiro a cada mensagem.

O contexto de convivência faz várias consultas ao Supabase por mensagem
(canal, membros, emoções, assuntos, consequências, relacionamento). Numa
conversa animada isso se repete sem mudar nada.

O cache guarda por chave (personagem + usuário + canal) com TTL curto e é
invalidado quando algo é gravado para aquela pessoa.
"""
from __future__ import annotations

import time

DEFAULT_TTL = 75  # segundos


class ContextCache:
    def __init__(self, ttl=DEFAULT_TTL, clock=time.monotonic):
        self.ttl = float(ttl)
        self._clock = clock
        self._store: dict[str, tuple[float, str]] = {}
        self.hits = 0
        self.misses = 0

    @staticmethod
    def key(character, user_id, channel_id):
        return f"{str(character).casefold()}:{user_id}:{channel_id or '-'}"

    def get(self, character, user_id, channel_id):
        entry = self._store.get(self.key(character, user_id, channel_id))
        if not entry:
            self.misses += 1
            return None
        stored_at, value = entry
        if self._clock() - stored_at > self.ttl:
            self._store.pop(self.key(character, user_id, channel_id), None)
            self.misses += 1
            return None
        self.hits += 1
        return value

    def set(self, character, user_id, channel_id, value):
        self._store[self.key(character, user_id, channel_id)] = (self._clock(), value)

    def invalidate_user(self, user_id):
        """Descarta tudo daquela pessoa, em qualquer personagem e canal."""
        marker = f":{user_id}:"
        for key in [k for k in self._store if marker in k]:
            self._store.pop(key, None)

    def clear(self):
        self._store.clear()

    def stats(self):
        total = self.hits + self.misses
        return {
            "entries": len(self._store),
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(self.hits / total, 3) if total else 0.0,
        }


# Cache único do processo, usado por main.py.
context_cache = ContextCache()
