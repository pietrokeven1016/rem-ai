"""Testes dos comandos de barra: corpos de lógica e registro nas árvores."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import slash_commands as slash  # noqa: E402


# ---------------------------------------------------------------------
# Dublês
# ---------------------------------------------------------------------

class FakeMemory:
    def __init__(self):
        self.reset_calls = []
        self.clear_calls = []
        self.ping_calls = []

    def clear_conversation_history(self, user_id):
        self.reset_calls.append(user_id)

    def clear_user_data(self, user_id):
        self.clear_calls.append(user_id)

    def set_ping_opt_out(self, user_id, opted_out):
        self.ping_calls.append((user_id, opted_out))

    def get_relationship(self, user_id):
        return {"trust_score": 70, "affinity_score": 60,
                "irritation_score": 5, "interaction_count": 42}

    def get_emotional_memories_layered(self, character, user_id):
        return [{"created_at": "2026-12-01", "kind": "alegria",
                 "intensity": 5, "summary": "riu muito"}]

    def get_open_threads(self, character, user_id, limit=5):
        return [{"topic": "viagem de fim de ano"}]

    def get_lasting_consequences(self, character, user_id, limit=5):
        return [{"consequence": "aprendeu a confiar devagar"}]

    def get_user_memory(self, user_id):
        return "gosta de café"


class FakePromises:
    def __init__(self):
        self.cleared = []

    def clear_user_promises(self, character, user_id):
        self.cleared.append((character, user_id))

    def list_user_promises(self, character, user_id, limit=10):
        return [{"promise_text": "trazer o livro", "due_at": "2026-12-20T10:00",
                 "status": "pendente"}]


# ---------------------------------------------------------------------
# Reset de conversa
# ---------------------------------------------------------------------

def test_reset_keeps_permanent_memory():
    memory, counts = FakeMemory(), {"1": 50}
    text = slash.reset_conversation(memory, counts, "1", "rem")
    assert memory.reset_calls == ["1"]
    assert counts["1"] == 0
    assert "histórico" in text
    assert "permanentes" in text


def test_reset_mentions_the_character():
    text = slash.reset_conversation(FakeMemory(), {}, "1", "ram")
    assert "Ram" in text


# ---------------------------------------------------------------------
# Limpeza de memória
# ---------------------------------------------------------------------

def test_start_clear_creates_pending_entry():
    pending = {}
    text = slash.start_memory_clear(pending, "1", "rem")
    assert "1" in pending
    assert "2 minutos" in text


def test_cancel_clear_removes_pending():
    pending = {}
    slash.start_memory_clear(pending, "1", "rem")
    text = slash.cancel_memory_clear(pending, "1", "rem")
    assert "1" not in pending
    assert "cancelada" in text


def test_cancel_without_pending_says_so():
    text = slash.cancel_memory_clear({}, "1", "ram")
    assert "Não há nenhuma limpeza" in text


def test_confirm_without_start_is_refused():
    memory = FakeMemory()
    text = slash.confirm_memory_clear({}, "1", "rem", memory, FakePromises(), {})
    assert memory.clear_calls == []
    assert "Não há limpeza" in text


def test_confirm_erases_everything():
    pending = {}
    memory, promises = FakeMemory(), FakePromises()
    slash.start_memory_clear(pending, "1", "rem")
    text = slash.confirm_memory_clear(pending, "1", "rem", memory, promises, {"1": 9})
    assert memory.clear_calls == ["1"]
    assert promises.cleared == [("rem", "1")]
    assert "1" not in pending
    assert "Pronto" in text


def test_confirm_after_expiry_is_refused():
    pending = {"1": 0.0}  # expirado: monotonic já passou de 0
    memory = FakeMemory()
    text = slash.confirm_memory_clear(pending, "1", "rem", memory, FakePromises(), {})
    assert memory.clear_calls == []
    assert "expirou" in text


def test_confirm_also_clears_shared_contributions():
    pending = {}
    shared = []
    slash.start_memory_clear(pending, "1", "ram")
    slash.confirm_memory_clear(pending, "1", "ram", FakeMemory(), FakePromises(), {},
                               clear_shared=shared.append)
    assert shared == ["1"]


# ---------------------------------------------------------------------
# Menções
# ---------------------------------------------------------------------

def test_sem_mencoes_opts_out():
    memory = FakeMemory()
    text = slash.set_mentions(memory, "1", "rem", False)
    assert memory.ping_calls == [("1", True)]
    assert "não vai mais marcar" in text


def test_aceitar_mencoes_opts_in():
    memory = FakeMemory()
    text = slash.set_mentions(memory, "1", "ram", True)
    assert memory.ping_calls == [("1", False)]
    assert "poderá marcar" in text


# ---------------------------------------------------------------------
# Promessas
# ---------------------------------------------------------------------

def test_list_promises_shows_due_date():
    text = slash.list_promises(FakePromises(), "rem", "1")
    assert "trazer o livro" in text
    assert "2026-12-20" in text


def test_list_promises_empty():
    class Empty(FakePromises):
        def list_user_promises(self, character, user_id, limit=10):
            return []
    text = slash.list_promises(Empty(), "ram", "1")
    assert "nenhuma promessa" in text


# ---------------------------------------------------------------------
# Perfil
# ---------------------------------------------------------------------

def test_profile_shows_relationship_and_memories():
    text = slash._profile_text("rem", "1", FakeMemory())
    assert "Confiança" in text
    assert "riu muito" in text
    assert "viagem de fim de ano" in text
    assert "aprendeu a confiar devagar" in text
    assert "gosta de café" in text


def test_profile_empty_state():
    class Blank(FakeMemory):
        def get_emotional_memories_layered(self, character, user_id):
            return []

        def get_open_threads(self, character, user_id, limit=5):
            return []

        def get_lasting_consequences(self, character, user_id, limit=5):
            return []

        def get_user_memory(self, user_id):
            return ""
    text = slash._profile_text("ram", "1", Blank())
    assert "Nada registrado" in text


# ---------------------------------------------------------------------
# Relatórios administrativos
# ---------------------------------------------------------------------

def test_relationship_report_has_both_sisters():
    text = slash.relationship_report(FakeMemory(), FakeMemory(), "1", "Pietro")
    assert "**Rem**" in text and "**Ram**" in text
    assert "Confiança `70`" in text
    assert "Pietro" in text


def test_relationship_report_includes_beatrice_when_present():
    text = slash.relationship_report(FakeMemory(), FakeMemory(), "1", "Pietro",
                                     include_beatrice=FakeMemory())
    assert "**Beatrice**" in text


# ---------------------------------------------------------------------
# Registro nas árvores
# ---------------------------------------------------------------------

def test_character_commands_are_registered():
    import discord
    tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
    ctx = {"memory": FakeMemory(), "memory_ram": FakeMemory(),
           "promises": FakePromises()}
    slash.register_character_commands(tree, "rem", ctx)
    names = {command.name for command in tree.get_commands()}
    assert names == {
        "resetar_conversa", "limpar_memoria", "confirmar_limpeza",
        "cancelar_limpeza", "sem_mencoes", "aceitar_mencoes",
        "minhas_promessas", "perfil", "diario", "humor", "relacao",
        "consequencias", "assuntos", "timeline", "ranking", "aniversario",
        "presente", "aposta", "carta",
    }


def test_every_character_command_has_a_description():
    import discord
    tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
    ctx = {"memory": FakeMemory(), "memory_ram": FakeMemory(), "promises": FakePromises()}
    slash.register_character_commands(tree, "ram", ctx)
    for command in tree.get_commands():
        assert command.description, command.name
        assert len(command.description) <= 100, command.name


def test_admin_commands_are_registered():
    import discord
    tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
    slash.register_admin_commands(tree, {"memory": FakeMemory(), "memory_ram": FakeMemory()})
    names = {command.name for command in tree.get_commands()}
    assert names == {
        "admin_relacoes", "admin_ajustar_relacao", "admin_painel",
        "admin_esquecer_membro", "admin_status",
    }


def test_no_command_keeps_the_old_bang_prefix():
    import discord
    tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
    ctx = {"memory": FakeMemory(), "memory_ram": FakeMemory(), "promises": FakePromises()}
    slash.register_character_commands(tree, "rem", ctx)
    slash.register_admin_commands(tree, ctx)
    assert not [c.name for c in tree.get_commands() if c.name.startswith("!")]


# ---------------------------------------------------------------------
# Regressão: um cliente só aceita UMA árvore de comandos
# ---------------------------------------------------------------------

def test_only_one_tree_per_client():
    """O deploy caiu porque main.py criava duas árvores para o mesmo bot."""
    import discord
    client = discord.Client(intents=discord.Intents.none())
    discord.app_commands.CommandTree(client)
    try:
        discord.app_commands.CommandTree(client)
    except discord.errors.ClientException:
        return
    raise AssertionError("discord.py deveria recusar a segunda árvore")


def test_rem_tree_holds_character_and_admin_commands():
    import discord
    client = discord.Client(intents=discord.Intents.none())
    tree = discord.app_commands.CommandTree(client)
    ctx = {"memory": FakeMemory(), "memory_ram": FakeMemory(), "promises": FakePromises()}
    slash.register_character_commands(tree, "rem", ctx)
    slash.register_admin_commands(tree, ctx)
    names = {command.name for command in tree.get_commands()}
    assert len(names) == 24  # 19 de personagem + 5 de administração
    assert "admin_relacoes" in names
    assert "perfil" in names
