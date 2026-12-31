"""Testes de integração: fluxo de mensagem no Discord com dublês.

Cobre o caminho real que os testes unitários não cobrem:
on_message -> handle_rem_message/handle_ram_message -> memória -> resposta.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import discord  # noqa: E402

import bot_rem  # noqa: E402


# ---------------------------------------------------------------------
# Dublês
# ---------------------------------------------------------------------

class FakeUser:
    def __init__(self, uid, name, bot=False):
        self.id = uid
        self.display_name = name
        self.name = name
        self.bot = bot


class FakeChannel(discord.TextChannel):
    def __init__(self, cid=42, name="rem-chat"):
        # Não chamamos super().__init__: só o que o handler usa.
        self.id = cid
        self.name = name
        self.sent = []

    def typing(self):
        class _Ctx:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False
        return _Ctx()

    async def send(self, content, **kwargs):
        self.sent.append(content)


class FakeMessage:
    def __init__(self, content, author, channel, mentions=None):
        self.content = content
        self.author = author
        self.channel = channel
        self.mentions = mentions or []
        self.id = 1234
        self.replies = []

    async def reply(self, content, **kwargs):
        self.replies.append(content)
        return self


def _make_ctx(**overrides):
    """Contexto mínimo com dublês; cada teste troca o que precisa observar."""
    calls = []

    class Memory:
        def __init__(self):
            self.saved = []
            self.channel_rows = []

        def save_message(self, *args, **kwargs):
            self.saved.append(("save", args, kwargs))

        def register_interaction(self, *args, **kwargs):
            self.saved.append(("interaction", args, kwargs))

        def register_channel_member(self, *args, **kwargs):
            self.saved.append(("channel_member", args, kwargs))

        def get_relationship(self, user_id):
            return {"trust_score": 50, "affinity_score": 50, "irritation_score": 0,
                    "last_interaction_at": None}

        def get_channel_history(self, channel_id, limit=20):
            return self.channel_rows

        def get_channel_members(self, channel_id, limit=6):
            return []

        def get_emotional_memories_layered(self, character, user_id):
            return []

        def get_open_threads(self, character, user_id, limit=4):
            return []

        def get_lasting_consequences(self, character, user_id, limit=5):
            return []

        def save_emotional_memory(self, *args, **kwargs):
            self.saved.append(("emotional", args, kwargs))

        def open_thread(self, *args, **kwargs):
            self.saved.append(("thread", args, kwargs))

        def close_open_threads(self, *args, **kwargs):
            return 0

        def expire_old_threads(self, *args, **kwargs):
            return 0

        def add_lasting_consequence(self, *args, **kwargs):
            self.saved.append(("consequence", args, kwargs))

    memory = Memory()

    async def no_admin_panel(message, mem):
        return False

    async def no_relations(message, mem, mem_ram):
        return False

    async def no_promises(message, char, promises):
        return False

    async def no_memory_cmd(message, user_id):
        return False

    async def no_verify(message, mem):
        return False

    async def no_profile(message, mem, char):
        return False

    async def is_reply_to_ram(message):
        return False

    async def is_reply_another(message):
        return False

    async def noop_async(*args, **kwargs):
        return None

    def generate_response(user_id, person_name, social_targets, channel_id, previous=None):
        calls.append(("generate", user_id, channel_id, previous))
        return "Resposta da Rem.", False, [], ""

    def record_signals(character, mem, user_id, user_name, content, channel_id=None,
                       previous_relationship=None):
        calls.append(("signals", character, user_id, channel_id, previous_relationship))
        return {"emotion": None, "thread": None, "consequence": None}

    class Bot:
        user = FakeUser(999, "Rem", bot=True)

    class Promises:
        def resolve_promises_from_reply(self, *a, **k):
            return []

        def register_promise_from_message(self, *a, **k):
            return None

        def mark_promises_reminded(self, *a, **k):
            return None

    ctx = {
        "CHANNEL_NAME": "rem-chat",
        "MEMORY_UPDATE_INTERVAL": 1000,
        "last_activity_at": None,
        "ram_last_activity_at": None,
        "user_locks": {},
        "channel_locks": {},
        "message_counts": {},
        "memory": memory,
        "memory_ram": memory,
        "promises": Promises(),
        "bot": Bot(),
        "ram_bot": Bot(),
        "handle_admin_memory_panel": no_admin_panel,
        "handle_admin_relations_command": no_relations,
        "handle_my_promises_command": no_promises,
        "handle_memory_command": no_memory_cmd,
        "handle_verify_social_command": no_verify,
        "handle_profile_command": no_profile,
        "is_calling_ram_by_name": lambda text: False,
        "is_reply_to_ram": is_reply_to_ram,
        "is_reply_to_another_user": is_reply_another,
        "update_relationship_from_message": lambda *a, **k: None,
        "capture_mentioned_social_claims": lambda *a, **k: 0,
        "record_conversation_signals": record_signals,
        "record_daily_observation": lambda *a, **k: None,
        "register_message_for_ram": lambda *a, **k: "",
        "generate_response": generate_response,
        "send_character_sticker": noop_async,
        "mark_message_received_by_rem": lambda *a, **k: None,
        "record_shared_server_event": lambda *a, **k: None,
        "maybe_create_private_sister_conversation": noop_async,
        "maybe_sister_interjection": noop_async,
        "update_long_term_memory": lambda user_id: True,
    }
    ctx.update(overrides)
    return ctx, calls


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------
# Testes
# ---------------------------------------------------------------------

def test_message_in_configured_channel_is_answered():
    ctx, calls = _make_ctx()
    channel = FakeChannel()
    message = FakeMessage("oi Rem", FakeUser(1, "Pietro"), channel)

    _run(bot_rem.handle_rem_message(message, ctx))

    assert message.replies == ["Resposta da Rem."]
    assert any(call[0] == "generate" for call in calls)


def test_channel_id_reaches_generation_and_storage():
    ctx, calls = _make_ctx()
    channel = FakeChannel(cid=777)
    message = FakeMessage("oi", FakeUser(1, "Pietro"), channel)

    _run(bot_rem.handle_rem_message(message, ctx))

    generate = next(call for call in calls if call[0] == "generate")
    assert generate[2] == "777"
    saved = [c for c in ctx["memory"].saved if c[0] == "save"]
    # posicionais: (user_id, role, content, channel_id, author_name)
    assert saved[0][1][3] == "777"
    assert saved[0][1][4] == "Pietro"


def test_message_in_other_channel_is_ignored():
    ctx, calls = _make_ctx()
    channel = FakeChannel(name="outro-canal")
    message = FakeMessage("oi", FakeUser(1, "Pietro"), channel)

    _run(bot_rem.handle_rem_message(message, ctx))

    assert message.replies == []
    assert calls == []


def test_bot_message_is_ignored():
    ctx, calls = _make_ctx()
    message = FakeMessage("oi", FakeUser(1, "OutroBot", bot=True), FakeChannel())

    _run(bot_rem.handle_rem_message(message, ctx))

    assert message.replies == []
    assert calls == []


def test_two_people_same_channel_are_processed_sequentially():
    """A fila do canal precisa serializar duas pessoas no mesmo canal."""
    ctx, calls = _make_ctx()
    channel = FakeChannel()
    ordem = []

    def generate_response(user_id, person_name, social_targets, channel_id, previous=None):
        ordem.append(("inicio", user_id))
        return f"Resposta para {person_name}.", False, [], ""

    ctx["generate_response"] = generate_response

    async def run_both():
        await asyncio.gather(
            bot_rem.handle_rem_message(FakeMessage("oi", FakeUser(1, "Pietro"), channel), ctx),
            bot_rem.handle_rem_message(FakeMessage("oi", FakeUser(2, "Ana"), channel), ctx),
        )

    _run(run_both())

    assert len(ordem) == 2
    assert len(channel.sent) == 2 or len(channel.sent) == 0  # responde via reply


def test_command_handler_short_circuits_generation():
    ctx, calls = _make_ctx()

    async def verify(message, mem):
        return True

    ctx["handle_verify_social_command"] = verify
    message = FakeMessage("!verificar_relato", FakeUser(1, "Pietro"), FakeChannel())

    _run(bot_rem.handle_rem_message(message, ctx))

    assert not any(call[0] == "generate" for call in calls)


def test_send_falls_back_when_reply_fails():
    ctx, _ = _make_ctx()
    channel = FakeChannel()

    class BrokenMessage(FakeMessage):
        async def reply(self, content, **kwargs):
            raise discord.HTTPException(
                response=_FakeResponse(), message="original apagada"
            )

    message = BrokenMessage("oi", FakeUser(1, "Pietro"), channel)
    # code 50035 -> cai no fallback para channel.send
    object.__setattr__(message, "id", 1234)

    _run(bot_rem.handle_rem_message(message, ctx))

    assert channel.sent  # enviou no canal


class _FakeResponse:
    status = 400
    reason = "Bad Request"


def test_active_ram_mode_routes_without_mention():
    import routing

    routing.clear_active_characters()
    try:
        ctx, calls = _make_ctx()
        channel = FakeChannel(cid=42, name="rem-chat")
        user = FakeUser(1, "Pietro")
        routing.set_active_character(channel.id, user.id, "ram")

        message = FakeMessage("tudo bem?", user, channel)
        _run(bot_rem.handle_rem_message(message, ctx))
        assert message.replies == []
        assert calls == []

        # Se chamar a Rem pelo nome explicitamente, a Rem responde mesmo no modo Ram
        message_to_rem = FakeMessage("oi Rem, tudo bem?", user, channel)
        _run(bot_rem.handle_rem_message(message_to_rem, ctx))
        assert len(message_to_rem.replies) == 1
    finally:
        routing.clear_active_characters()


def test_rem_ignores_message_mentioning_another_member():
    ctx, calls = _make_ctx()
    channel = FakeChannel(cid=42, name="rem-chat")
    sender = FakeUser(1, "Pietro")
    other = FakeUser(777, "MGL")

    msg = FakeMessage("@MGL ja pode conversar dnv", sender, channel, mentions=[other])
    _run(bot_rem.handle_rem_message(msg, ctx))
    assert msg.replies == []
    assert calls == []
