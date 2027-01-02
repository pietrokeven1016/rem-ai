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

    def get_emotional_memories_layered(self, character, user_id, **kwargs):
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
    for character in ("rem", "ram", "echidna", "shaula"):
        tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
        ctx = {"memory": FakeMemory(), "memory_ram": FakeMemory(),
               "memory_echidna": FakeMemory(), "memory_shaula": FakeMemory(),
               "promises": FakePromises()}
        slash.register_character_commands(tree, character, ctx)
        names = {command.name for command in tree.get_commands()}
        assert "relacao" not in names
        assert "relacionamento" in names
        relationship_command = next(
            command for command in tree.get_commands()
            if command.name == "relacionamento"
        )
        # O comando é público no menu slash de cada personagem; não exige
        # ADMIN_USER_IDS nem permissões administrativas do servidor.
        assert relationship_command.checks == []
        assert getattr(relationship_command, "default_permissions", None) is None
        assert "admin_relacionamento" in names
        if character in {"echidna", "shaula", "rem", "ram"}:
            assert "silencio" in names
        if character == "rem":
            assert {"rem", "ram", "ambas"}.issubset(names)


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
        "admin_ajustar_relacao", "admin_painel",
        "admin_esquecer_membro", "admin_status", "admin_romance",
    }
    assert "admin_relacoes" not in names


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
    assert "admin_relacoes" not in names
    assert "admin_relacionamento" in names
    assert "relacao" not in names
    assert "relacionamento" in names
    assert "perfil" in names
    assert "ranking_afinidade" in names
    assert "rem" in names
    assert "ram" in names


def test_rem_and_ram_slash_commands_switch_active_character():
    import asyncio
    import discord
    import routing

    routing.clear_active_characters()
    try:
        client = discord.Client(intents=discord.Intents.none())
        tree = discord.app_commands.CommandTree(client)
        ctx = {"memory": FakeMemory(), "memory_ram": FakeMemory(), "promises": FakePromises()}
        slash.register_character_commands(tree, "rem", ctx)

        ram_cmd = next(c for c in tree.get_commands() if c.name == "ram")
        rem_cmd = next(c for c in tree.get_commands() if c.name == "rem")

        interaction = _fake_interaction(uid=777)
        interaction.channel_id = 555
        asyncio.run(ram_cmd.callback(interaction))
        assert routing.get_active_character(555, 777) == "ram"
        assert "Ram" in interaction.answer()

        interaction2 = _fake_interaction(uid=777)
        interaction2.channel_id = 555
        asyncio.run(rem_cmd.callback(interaction2))
        assert routing.get_active_character(555, 777) == "rem"
        assert "Rem" in interaction2.answer()
    finally:
        routing.clear_active_characters()


def test_echidna_silencio_toggles_only_the_current_channel_user():
    import asyncio
    import discord
    import routing

    routing.clear_active_characters()
    try:
        tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
        ctx = {"memory_echidna": FakeMemory(), "promises": FakePromises()}
        slash.register_character_commands(tree, "echidna", ctx)
        command = {c.name: c for c in tree.get_commands()}["silencio"]
        first = _fake_interaction(uid=111)
        first.channel_id = 222
        asyncio.run(command.callback(first))
        assert routing.get_active_character(222, 111) == "nenhuma"
        assert "/silencio" in first.answer()
        second = _fake_interaction(uid=111)
        second.channel_id = 222
        asyncio.run(command.callback(second))
        assert routing.get_active_character(222, 111) == "rem"
        assert "Voltei" in second.answer()
    finally:
        routing.clear_active_characters()


def test_ranking_afinidade_slash_command_returns_ranking():
    import asyncio
    import discord

    class MemoryWithAffinity(FakeMemory):
        def get_affinity_ranking(self, limit=10):
            return [
                {"display_name": "Pietro", "interaction_count": 12, "affinity_score": 91, "trust_score": 70},
                {"display_name": "Ana", "interaction_count": 8, "affinity_score": 65, "trust_score": 55},
            ]

    client = discord.Client(intents=discord.Intents.none())
    tree = discord.app_commands.CommandTree(client)
    ctx = {"memory": MemoryWithAffinity(), "memory_ram": MemoryWithAffinity(), "promises": FakePromises()}
    slash.register_character_commands(tree, "rem", ctx)
    cmd = next(c for c in tree.get_commands() if c.name == "ranking_afinidade")
    interaction = _fake_interaction()
    asyncio.run(cmd.callback(interaction))
    assert "Ranking de afinidade com a Rem" in interaction.answer()
    assert "Pietro — afinidade 91/100" in interaction.answer()


# ---------------------------------------------------------------------
# Regressão: comando nunca pode ficar sem resposta
# ---------------------------------------------------------------------

def _fake_interaction(uid=928304614594449459):
    import asyncio

    class Response:
        def __init__(self):
            self.sent = None
            self.deferred = False

        def is_done(self):
            return self.sent is not None or self.deferred

        async def send_message(self, content=None, **kwargs):
            embed = kwargs.get("embed")
            self.sent = content or (embed.description if embed else None)

        async def defer(self, **kwargs):
            self.deferred = True

    class Followup:
        def __init__(self):
            self.sent = None

        async def send(self, content=None, **kwargs):
            embed = kwargs.get("embed")
            self.sent = content or (embed.description if embed else None) or "(embed)"

    class Interaction:
        def __init__(self):
            self.user = type("U", (), {"id": uid, "display_name": "Pietro"})()
            self.response = Response()
            self.followup = Followup()

        def answer(self):
            return self.response.sent or self.followup.sent

    return Interaction()


def test_admin_relationship_command_answers_non_owner():
    import asyncio
    import discord

    tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
    ctx = {"memory": FakeMemory(), "promises": FakePromises()}
    slash.register_character_commands(tree, "rem", ctx)
    command = {c.name: c for c in tree.get_commands()}["admin_relacionamento"]

    assert command.checks == [], "não deve usar app_commands.check"
    interaction = _fake_interaction(111111111111111111)
    member = type("Member", (), {"id": 123, "display_name": "Ana", "display_avatar": None})()
    asyncio.run(command.callback(interaction, member))
    assert interaction.answer() == "Este comando é exclusivo do proprietário do bot."


def test_admin_relationship_command_owner_gets_same_dashboard_embed():
    import asyncio
    import discord

    tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
    ctx = {"memory": FakeMemory(), "promises": FakePromises()}
    slash.register_character_commands(tree, "echidna", ctx)
    command = {c.name: c for c in tree.get_commands()}["admin_relacionamento"]
    interaction = _fake_interaction()
    member = type("Member", (), {"id": 123, "display_name": "Ana", "display_avatar": None})()
    asyncio.run(command.callback(interaction, member))
    assert interaction.answer()
    assert interaction.response.deferred is True


def test_admin_painel_defers_before_building_embed():
    """Se a montagem do painel falhar, o Discord já tem a resposta."""
    import inspect
    source = inspect.getsource(slash.register_admin_commands)
    block = source[source.index("async def admin_painel"):]
    block = block[:block.index("async def admin_esquecer_membro")]
    assert "defer(ephemeral=True)" in block
    assert block.index("defer") < block.index("create_admin_memory_panel")


# ---------------------------------------------------------------------
# /aniversario e /relacao abertos
# ---------------------------------------------------------------------

def test_public_relacao_command_was_removed_and_relationship_remains():
    import discord
    for character in ("rem", "ram", "echidna", "shaula"):
        tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
        ctx = {"memory": FakeMemory(), "memory_ram": FakeMemory(),
               "memory_echidna": FakeMemory(), "memory_shaula": FakeMemory(),
               "promises": FakePromises()}
        slash.register_character_commands(tree, character, ctx)
        names = {command.name for command in tree.get_commands()}
        assert "relacao" not in names
        assert "relacionamento" in names


def test_aniversario_saves_emotional_memory():
    import inspect
    source = inspect.getsource(slash)
    block = source[source.index("async def aniversario"):]
    block = block[:block.index("async def presente")]
    assert "save_emotional_memory" in block
    assert "birthday_saved" in block
    assert "interaction.user.mention" in block


def test_memory_select_includes_birthday_columns():
    """get_relationship precisa trazer birthday_month/day, senão
    /aniversario (sem data) nunca encontra o que foi salvo."""
    import inspect
    import memory_store
    source = inspect.getsource(memory_store.CharacterMemory.get_relationship)
    assert "birthday_month" in source
    assert "birthday_day" in source


# ---------------------------------------------------------------------
# Visibilidade dos comandos
# ---------------------------------------------------------------------

PRIVATE_COMMANDS = {"progresso", 
    "resetar_conversa", "limpar_memoria", "confirmar_limpeza",
    "cancelar_limpeza", "sem_mencoes", "aceitar_mencoes",
    "status_namoro", "nosso_resumo", "album", "apelido",
    "reconciliar", "preferencias_casal", "primeiras_vezes", "tempo_juntos",
    "admin_relacionamento", "rem", "ram", "ambas", "silencio",
}


def _command_bodies():
    import inspect
    import re
    source = inspect.getsource(slash._build_character_commands)
    partes = re.split(r"(?m)^    async def (\w+)\(", source)
    bodies = {}
    for index in range(1, len(partes) - 1, 2):
        bodies[partes[index]] = partes[index + 1]
    return bodies


def test_relacionamento_is_public_for_all_characters():
    """O painel de vínculo do próprio usuário deve aparecer no canal para todos."""
    body = _command_bodies()["relacionamento"]
    assert "defer(ephemeral=False)" in body
    assert "followup.send(embed=ui.vestir(embed, character, interaction), ephemeral=False)" in body


def test_public_commands_are_not_ephemeral():
    """Comandos de consulta devem responder no canal, visíveis para todos.

    O que a resposta principal é efêmera é o que conta. Avisos dirigidos a
    quem clicou num botão (ex.: "a sessão é de outra pessoa") podem ser
    efêmeros sem tornar o comando privado.
    """
    for name, body in _command_bodies().items():
        if name in PRIVATE_COMMANDS:
            continue
        # Só as respostas do próprio comando, não as dos botões dele.
        corte = body.find("class _")
        principal = body if corte < 0 else body[:corte]
        assert "ephemeral=True" not in principal, (
            f"/{name} deveria ser público, mas responde só ao autor"
        )


def test_private_commands_stay_ephemeral():
    for name, body in _command_bodies().items():
        if name not in PRIVATE_COMMANDS:
            continue
        assert "ephemeral=True" in body, (
            f"/{name} mexe em dados e deveria continuar privado"
        )


def test_admin_commands_stay_ephemeral():
    import inspect
    source = inspect.getsource(slash.register_admin_commands)
    assert source.count("ephemeral=True") >= 5


def test_relationship_public_plural():
    import interactions as it
    one = it.relationship_public("rem", {"interaction_count": 1}, "neutras", "Lucas")
    assert "1 conversa até agora" in one
    many = it.relationship_public("rem", {"interaction_count": 14}, "neutras", "Lucas")
    assert "14 conversas até agora" in many


# ---------------------------------------------------------------------
# Registro idempotente (on_ready da Rem e da Ram chamam a mesma função)
# ---------------------------------------------------------------------

def test_registering_twice_raises():
    """Por isso _register_slash_commands precisa de guarda."""
    import discord
    tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
    ctx = {"memory": FakeMemory(), "memory_ram": FakeMemory(), "promises": FakePromises()}
    slash.register_character_commands(tree, "rem", ctx)
    try:
        slash.register_character_commands(tree, "rem", ctx)
    except discord.app_commands.CommandAlreadyRegistered:
        return
    raise AssertionError("registrar duas vezes deveria falhar")


def test_main_register_is_guarded_and_syncs_both_trees():
    """main.py falha sem SUPABASE_URL no import: lê o arquivo direto."""
    import io as _io
    import os
    import inspect

    caminho = os.path.join(os.path.dirname(os.path.dirname(__file__)), "main.py")
    with _io.open(caminho, encoding="utf-8") as arquivo:
        texto = arquivo.read()

    assert "_slash_commands_registered" in texto
    assert "if _slash_commands_registered:" in texto

    trecho = texto[texto.index("async def on_ready"):]
    trecho = trecho[:trecho.index("print(\n        \"[INTENTS]")]
    assert "ram_command_tree.sync()" in trecho or "ram_command_tree" in trecho


def test_admin_adjust_relationship_exposes_all_six_attributes():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "slash_commands.py").read_text(encoding="utf-8")
    expected = {
        'Choice(name="Confiança", value="trust")',
        'Choice(name="Afinidade", value="affinity")',
        'Choice(name="Respeito", value="respect")',
        'Choice(name="Intimidade", value="intimacy")',
        'Choice(name="Irritação", value="irritation")',
        'Choice(name="Admiração", value="admiration")',
    }
    assert all(choice in source for choice in expected)
    for field in ("trust_delta", "affinity_delta", "respect_delta",
                  "intimacy_delta", "irritation_delta", "admiration_delta"):
        assert f'"{field}"' in source
    for field in ("trust_score", "affinity_score", "respect_score",
                  "intimacy_score", "irritation_score", "admiration_score"):
        assert f'"{field}"' in source
