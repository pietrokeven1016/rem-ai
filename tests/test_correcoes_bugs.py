"""Regressões: campos da relação, limpeza de memória, nomes no contexto e rótulos."""
import ast
import re
from pathlib import Path

import conversation_context as cc
from memory_store import CharacterMemory

ROOT = Path(__file__).resolve().parent.parent


class Query:
    def __init__(self, log, table):
        self.log, self.table = log, table

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.log.append((self.table, name, args))
            return self
        return call

    def execute(self):
        return type("R", (), {"data": [{"interaction_count": 1}]})()


class Client:
    def __init__(self):
        self.log = []

    def table(self, name):
        return Query(self.log, name)


def store(client, **extra):
    return CharacterMemory(
        client, history_table="h", user_memory_table="m", relationships_table="r",
        social_memory_table="s", ping_timestamp_column="last_x_ping_at",
        ping_opt_out_column="x_ping_opt_out", **extra)


def test_relacao_traz_ultima_conversa_e_recusa_de_mencoes():
    client = Client()
    store(client).get_relationship("1")
    columns = next(a[0] for t, n, a in client.log if n == "select")
    assert "last_interaction_at" in columns and "x_ping_opt_out" in columns


def test_limpeza_apaga_marcas_assuntos_presentes_e_tabelas_extras():
    client = Client()
    store(client, character="echidna", extra_user_tables=("echidna_tea",)).clear_user_data("1")
    deleted = {t for t, n, _ in client.log if n == "delete"}
    assert {"emotional_memories", "lasting_consequences", "open_threads",
            "gifts", "echidna_tea"} <= deleted


def test_contexto_usa_a_personagem_certa():
    hostile = {"trust_score": 10, "affinity_score": 10, "irritation_score": 90}
    for key, name in (("echidna", "Echidna"), ("shaula", "Shaula")):
        text = "\n".join([
            cc.build_return_context(key, hostile, 30),
            cc.build_irritation_context(key, hostile),
            cc.build_nickname_context(key, "a", "b"),
            "\n".join(cc.consequences_from_relationship(key, hostile)),
            cc.build_sister_attention_context(key, True),
        ])
        assert name in text
        assert not re.search(r"\bRam\b|\bRem\b", text), text


def test_rotulo_removido_sem_cortar_o_fim_da_frase():
    tree = ast.parse((ROOT / "main.py").read_text(encoding="utf-8"))
    node = next(n for n in tree.body
                if isinstance(n, ast.FunctionDef) and n.name == "strip_character_label")
    scope = {"re": re}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "main", "exec"), scope)
    strip = scope["strip_character_label"]
    assert strip("Shaula: Eiii!") == "Eiii!"
    assert strip("Obrigado por pensar em Rem.") == "Obrigado por pensar em Rem."
    assert strip("Tudo certo. Ram") == "Tudo certo."


def test_relacao_e_lida_antes_de_registrar_a_interacao():
    for name in ("bot_rem", "bot_ram", "bot_echidna", "bot_shaula"):
        source = (ROOT / f"{name}.py").read_text(encoding="utf-8")
        read = re.search(r"previous(_relationship)? = await asyncio\.to_thread", source)
        write = re.search(r"register_interaction,", source)
        assert read and write and read.start() < write.start(), name


def test_cada_personagem_tem_o_proprio_caderno_de_relatos():
    tables = {re.search(r'social_memory_table="(\w+)"',
                        (ROOT / f"{m}.py").read_text(encoding="utf-8")).group(1)
              for m in ("memory", "memory_ram", "memory_echidna", "memory_shaula")}
    assert len(tables) == 4


def test_imagem_de_romance_aceita_jpg(tmp_path, monkeypatch):
    import romance_media
    (tmp_path / "surpresa_shaula.jpg").write_bytes(b"x")
    monkeypatch.setattr(romance_media, "ASSETS_DIR", tmp_path)
    embed, file = romance_media.build_romance_embed("shaula", "surpresa", "oi")
    assert file.filename == "surpresa_shaula.jpg"
    file.close()


def test_echidna_e_shaula_dao_boas_vindas_pela_propria_conta(monkeypatch):
    import asyncio
    from types import SimpleNamespace as NS
    import welcome_events

    async def no_sleep(_):
        return None

    monkeypatch.setattr(welcome_events.asyncio, "sleep", no_sleep)
    sent = []

    def bot(name, ready=True):
        async def send(**kwargs):
            sent.append((name, kwargs["embed"].title))
        channel = NS(guild=NS(id=7), send=send)
        return NS(is_ready=lambda: ready, get_channel=lambda _: channel)

    member = NS(bot=False, guild=NS(id=7), mention="<@1>", display_name="Ana")
    count = asyncio.run(welcome_events.send_extra_welcomes(
        {"echidna": bot("echidna"), "shaula": bot("shaula")}, member))
    assert count == 2 and [n for n, _ in sent] == ["echidna", "shaula"]
    assert "Echidna" in sent[0][1] and "Shaula" in sent[1][1]
    assert asyncio.run(welcome_events.send_extra_welcomes(
        {"echidna": bot("x", ready=False)}, member)) == 0


def test_ausencia_tem_folga_de_horas_e_fim_de_semana_sao_dois_dias():
    import romance
    bond = {"trust_score": 60, "affinity_score": 60}
    assert romance.happiness_delta(bond, 1.1) == (3, False)
    assert romance.happiness_delta(bond, 1.5) == (-12, True)
    assert romance._extract_absence_days("vou viajar no fim de semana") == 2
    assert romance._extract_absence_days("vou viajar uma semana") == 7
    assert romance._extract_absence_days("hoje não vou conseguir falar") == 1
