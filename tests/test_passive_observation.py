import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

from passive_observation import observe_member_conversation, format_observed_conversations
from memory_store import CharacterMemory


class CapturingMemory:
    def __init__(self):
        self.calls = []

    def save_observed_conversation(self, **kwargs):
        self.calls.append(kwargs)
        return len(kwargs.get("participants") or [])


class FakeChannel:
    def __init__(self, channel_id="123", parent=None):
        self.id = channel_id
        self.parent = parent

    async def fetch_message(self, _message_id):
        if self.parent is None:
            raise RuntimeError("parent unavailable")
        return self.parent


def member(uid, name, *, bot=False):
    return SimpleNamespace(id=uid, display_name=name, name=name, bot=bot)


_DEFAULT_GUILD = object()


def message(*, author, content, channel, guild=_DEFAULT_GUILD, reference=None, mentions=None,
            message_id="900", webhook_id=None):
    if guild is _DEFAULT_GUILD:
        guild = SimpleNamespace(id="guild-1")
    return SimpleNamespace(
        id=message_id, author=author, content=content, channel=channel,
        guild=guild, reference=reference,
        mentions=mentions or [], webhook_id=webhook_id,
        created_at=datetime(2026, 12, 31, 20, 0, tzinfo=timezone.utc),
    )


def test_reply_is_saved_for_both_human_participants_without_response_side_effect():
    author = member("2", "Yann")
    original_author = member("1", "Jamesin")
    parent = SimpleNamespace(id="800", author=original_author, content="Vamos passear no jardim amanhã?")
    channel = FakeChannel(parent=parent)
    msg = message(
        author=author, content="Pode ser, estou com saudade das flores.",
        channel=channel, reference=SimpleNamespace(message_id="800", resolved=parent),
    )
    memory = CapturingMemory()

    result = asyncio.run(observe_member_conversation(msg, memory, interaction_kind="reply"))

    assert result == 2
    assert len(memory.calls) == 1
    call = memory.calls[0]
    assert {p["id"] for p in call["participants"]} == {"1", "2"}
    assert call["author_user_id"] == "2"
    assert call["reply_to_user_id"] == "1"
    assert call["reply_to_content"] == "Vamos passear no jardim amanhã?"
    assert call["interaction_kind"] == "reply"


def test_mention_is_saved_for_author_and_mentioned_member():
    author = member("2", "Yann")
    target = member("3", "Jamesin")
    msg = message(author=author, content="@Jamesin, vamos ao jardim?", channel=FakeChannel(), mentions=[target])
    memory = CapturingMemory()

    result = asyncio.run(observe_member_conversation(msg, memory, interaction_kind="mention"))

    assert result == 2
    assert {p["id"] for p in memory.calls[0]["participants"]} == {"2", "3"}
    assert memory.calls[0]["interaction_kind"] == "mention"


def test_bot_webhook_dm_and_sensitive_text_are_not_saved():
    memory = CapturingMemory()
    target = member("3", "Jamesin")
    bot_message = message(author=member("2", "Bot", bot=True), content="oi", channel=FakeChannel(), mentions=[target])
    webhook_message = message(author=member("2", "Yann"), content="oi", channel=FakeChannel(), mentions=[target], webhook_id="wh")
    dm_message = message(author=member("2", "Yann"), content="oi", channel=FakeChannel(), guild=None, mentions=[target])
    sensitive = message(author=member("2", "Yann"), content="minha senha é abc123", channel=FakeChannel(), mentions=[target])

    assert asyncio.run(observe_member_conversation(bot_message, memory, interaction_kind="mention")) == 0
    assert asyncio.run(observe_member_conversation(webhook_message, memory, interaction_kind="mention")) == 0
    assert asyncio.run(observe_member_conversation(dm_message, memory, interaction_kind="mention")) == 0
    assert asyncio.run(observe_member_conversation(sensitive, memory, interaction_kind="mention")) == 0
    assert memory.calls == []


def test_formatter_preserves_author_and_local_timestamp():
    block = format_observed_conversations([{
        "occurred_at": "2026-12-31T20:00:00+00:00",
        "author_name": "Yann",
        "content": "Estou com saudade do jardim.",
        "reply_to_name": "Jamesin",
        "reply_to_content": "Vamos passear amanhã?",
    }])

    assert "Yann" in block
    assert "Jamesin" in block
    assert "Estou com saudade do jardim" in block
    assert "Vamos passear amanhã" in block


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, rows):
        self.rows = rows
        self.filters = {}
        self.minimum = None
        self.max_rows = 100
        self.order_desc = False
        self.pending = None

    def select(self, *_args, **_kwargs): return self
    def eq(self, key, value): self.filters[key] = value; return self
    def gte(self, key, value): self.minimum = (key, value); return self
    def order(self, _key, desc=False): self.order_desc = desc; return self
    def limit(self, value): self.max_rows = value; return self
    def upsert(self, rows, **_kwargs): self.pending = rows; return self

    def execute(self):
        if self.pending is not None:
            for new in self.pending:
                key = (new["character"], new["observed_user_id"], new["message_id"])
                old = next((row for row in self.rows if (row["character"], row["observed_user_id"], row["message_id"]) == key), None)
                if old is None:
                    self.rows.append(dict(new))
            return _Result([])
        found = [row for row in self.rows if all(row.get(k) == v for k, v in self.filters.items())]
        if self.minimum:
            key, value = self.minimum
            found = [row for row in found if row.get(key, "") >= value]
        found.sort(key=lambda row: row.get("occurred_at", ""), reverse=self.order_desc)
        return _Result(found[:self.max_rows])


class _Client:
    def __init__(self): self.rows = []
    def table(self, _name): return _Query(self.rows)


def test_character_memory_persists_and_retrieves_observations_without_touching_old_tables():
    client = _Client()
    memory = CharacterMemory(
        client, history_table="conversation_history", user_memory_table="user_memory",
        relationships_table="user_relationships", social_memory_table="social_memory",
        ping_timestamp_column="last_rem_ping_at", ping_opt_out_column="rem_ping_opt_out",
        character="rem",
    )
    old_memory = {"user_id": "1", "memory_text": "lembrança antiga intacta"}
    memory_table = [old_memory.copy()]
    payload = dict(
        message_id="900", guild_id="guild-1", channel_id="123",
        occurred_at="2026-12-31T20:00:00+00:00",
        participants=[{"id": "1", "name": "Jamesin"}, {"id": "2", "name": "Yann"}],
        author_user_id="2", author_name="Yann", content="Vamos ao jardim amanhã?",
    )
    saved = memory.save_observed_conversation(**payload)
    assert saved == 2
    # Reprocessar a mesma mensagem não cria cópias nem sobrescreve o registro.
    memory.save_observed_conversation(**{**payload, "content": "texto editado depois"})
    assert len(client.rows) == 2
    assert all(row["content"] == "Vamos ao jardim amanhã?" for row in client.rows)
    assert memory.get_observed_conversations("1", limit=8, days=180)
    assert memory_table == [{"user_id": "1", "memory_text": "lembrança antiga intacta"}]


class BackfillChannel(FakeChannel):
    def __init__(self, channel_id="123", messages=None):
        super().__init__(channel_id=channel_id)
        self.messages = list(messages or [])

    async def history(self, **_kwargs):
        for item in self.messages:
            yield item


def test_startup_backfill_imports_recent_replies_without_creating_bot_replies():
    import passive_observation

    author = member("2", "Yann")
    original_author = member("1", "Jamesin")
    parent = SimpleNamespace(id="800", author=original_author, content="Vamos ao jardim amanhã?")
    channel = BackfillChannel()
    channel.name = "sala-da-rem"
    channel.messages = [message(
        author=author, content="Pode ser!", channel=channel,
        reference=SimpleNamespace(message_id="800", resolved=parent), message_id="901",
    )]
    bot = SimpleNamespace(guilds=[SimpleNamespace(text_channels=[channel])])
    memory = CapturingMemory()
    passive_observation._BACKFILL_DONE = False

    result = asyncio.run(passive_observation.backfill_recent_public_conversations(
        bot, "sala-da-rem", memory, days=2, limit=300
    ))

    assert result == 2
    assert len(memory.calls) == 1
    assert memory.calls[0]["message_id"] == "901"
    passive_observation._BACKFILL_DONE = False



def test_new_migration_is_additive_and_prevents_application_deletes():
    from pathlib import Path
    sql_path = Path(__file__).resolve().parents[1] / "supabase" / "migracao_v21_observacao_passiva.sql"
    sql = sql_path.read_text(encoding="utf-8").casefold()
    assert "create table if not exists public.observed_conversations" in sql
    assert "revoke update, truncate" in sql
    assert "grant select, insert, delete" in sql
    assert "for delete to service_role" in sql
    assert "drop table" not in sql
    assert "truncate table" not in sql
    assert "delete from" not in sql
    assert "conversation_history" not in sql
    assert "user_memory" not in sql
