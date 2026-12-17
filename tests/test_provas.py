"""Testes do Sistema de Provações da Echidna.

Três camadas:
1. O **conteúdo**: o gabarito de cada etapa bate com o método descrito?
2. O **fluxo**: as nove etapas, na ordem, com dicas, modal e sequência?
3. A **segurança**: só o proprietário entra, ninguém pula etapa, botão velho
   não vale, título não sai sem as nove etapas?

O banco é um dublê em memória (`_Banco`), então o fluxo inteiro roda sem
Supabase. Nada aqui fala com o Discord de verdade — as views são testadas
pelas funções puras e pelos checks de dono/etapa.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


# ---------------------------------------------------------------------------
# Dublês
# ---------------------------------------------------------------------------

class _Resultado:
    def __init__(self, data):
        self.data = data


class _Query:
    """Imita o query builder do supabase-py, no mínimo que o código usa."""

    def __init__(self, banco, tabela):
        self.banco = banco
        self.tabela = tabela
        self.filtros = []
        self.ordem = None
        self.limite = None
        self.acao = "select"
        self.valores = None

    def select(self, *_args, **_kwargs):
        self.acao = "select"
        return self

    def insert(self, valores):
        self.acao = "insert"
        self.valores = valores
        return self

    def upsert(self, valores, on_conflict=None):
        self.acao = "upsert"
        self.valores = valores
        self.on_conflict = on_conflict
        return self

    def delete(self):
        self.acao = "delete"
        return self

    def eq(self, campo, valor):
        self.filtros.append((campo, valor))
        return self

    def order(self, campo, desc=False):
        self.ordem = (campo, desc)
        return self

    def limit(self, n):
        self.limite = n
        return self

    def _casa(self, linha):
        return all(str(linha.get(c)) == str(v) for c, v in self.filtros)

    def execute(self):
        linhas = self.banco.setdefault(self.tabela, [])
        if self.acao == "select":
            achadas = [dict(l) for l in linhas if self._casa(l)]
            if self.ordem:
                campo, desc = self.ordem
                achadas.sort(key=lambda l: str(l.get(campo) or ""), reverse=desc)
            if self.limite:
                achadas = achadas[: self.limite]
            return _Resultado(achadas)
        if self.acao == "insert":
            linhas.append(dict(self.valores))
            return _Resultado([self.valores])
        if self.acao == "upsert":
            chave = getattr(self, "on_conflict", None) or "user_id"
            for linha in linhas:
                if str(linha.get(chave)) == str(self.valores.get(chave)):
                    linha.update(self.valores)
                    return _Resultado([self.valores])
            linhas.append(dict(self.valores))
            return _Resultado([self.valores])
        if self.acao == "delete":
            self.banco[self.tabela] = [
                l for l in linhas if not self._casa(l)
            ]
            return _Resultado([])
        return _Resultado([])


class _Banco:
    def __init__(self):
        self.dados = {
            "provas_titulos": [{
                "slug": "desbravador_da_ganancia",
                "name": "Desbravador da Ganância",
                "description": "Aquele que atravessou as memórias do passado…",
                "origin": "Provações da Echidna",
            }],
            "provas_progresso": [],
            "provas_interacao": [],
            "provas_tentativas": [],
            "provas_titulos_user": [],
        }

    def table(self, nome):
        return _Query(self.dados, nome)

    def setdefault(self, nome, padrao):
        return self.dados.setdefault(nome, padrao)


@pytest.fixture
def banco(monkeypatch):
    """Injeta o banco falso no lugar do Supabase.

    `provas_memoria` importa `supabase` de `memory`, que exige as variáveis
    de ambiente. Em vez de configurá-las, o módulo `memory` é trocado por um
    dublê antes do import — nada aqui fala com o Supabase de verdade.
    """
    import types

    falso_memory = types.ModuleType("memory")
    fake = _Banco()
    falso_memory.supabase = fake
    monkeypatch.setitem(sys.modules, "memory", falso_memory)

    import provas_memoria
    monkeypatch.setattr(provas_memoria, "supabase", fake)
    return fake


DONO = "928304614594449459"
OUTRO = "111111111111111111"


# ---------------------------------------------------------------------------
# 1. Conteúdo: o gabarito bate com o método?
# ---------------------------------------------------------------------------

def test_sao_nove_etapas_em_tres_provacoes():
    import provas_conteudo as c
    assert len(c.STAGE_ORDER) == 9
    assert len(c.TRIAL_STAGES) == 3
    for trial in (c.TRIAL_PASSADO, c.TRIAL_PRESENTE, c.TRIAL_FUTURO):
        assert len(c.trial_stages(trial)) == 3


def test_o_gabarito_bate_com_o_metodo_de_cada_etapa():
    """Cada resposta é reconstruída a partir do método descrito."""
    import provas_conteudo as c

    # P1 — primeira letra de cada linha (o markdown de negrito é ruído)
    linhas = c.STAGES["P1"]["puzzle"].split("\n")
    letras = "".join(linha.replace("*", "").strip()[0] for linha in linhas)
    assert letras.casefold() == c.accepted_answers("P1")[0]

    # P2 — de trás para frente
    assert "AIROMEM"[::-1].casefold() == c.accepted_answers("P2")[0]

    # P3 — binário para ASCII
    bits = ["01010011", "01000001", "01001100", "01000001"]
    assert "".join(chr(int(b, 2)) for b in bits).casefold() == c.accepted_answers("P3")[0]

    # PR1 — César, 3 para trás
    def cesar(texto, deslocamento=-3):
        saida = []
        for letra in texto:
            if letra.isalpha():
                base = ord("A")
                saida.append(chr((ord(letra) - base + deslocamento) % 26 + base))
            else:
                saida.append(letra)
        return "".join(saida)
    assert cesar("D SURALPD SLVWD XVD PRUVH").casefold() == c.accepted_answers("PR1")[0]

    # PR2 — Morse
    tabela = {"-.": "N", "..-": "U", "--": "M", ".": "E",
              ".-.": "R", "---": "O", "...": "S"}
    assert "".join(tabela[p] for p in "-. ..- -- . .-. --- ...".split()).casefold() \
        == c.accepted_answers("PR2")[0]

    # PR3 — A1Z26
    assert "".join(chr(int(n) + 64) for n in "6 21 20 21 18 15".split()).casefold() \
        == c.accepted_answers("PR3")[0]

    # F1 — Políbio (linha, coluna)
    quadrado = {"1": "ABCDE", "2": "FGHIK", "3": "LMNOP",
                "4": "QRSTU", "5": "VWXYZ"}
    polibio = "".join(
        quadrado[par[0]][int(par[1]) - 1] for par in "15 43 44 42 15 31 11".split()
    )
    assert polibio.casefold() == c.accepted_answers("F1")[0]

    # F2 — intensidade decrescente
    ordem = sorted(c.CONSTELACAO, key=lambda e: -e[1])
    assert "".join(e[2] for e in ordem) == c.sequence_word("F2")
    assert "".join(e[0] for e in ordem) == "".join(c.sequence_of("F2"))

    # F3 — Vigenère com a chave CHAV
    vigenere = "".join(
        chr((ord(m) - ord(k)) % 26 + 65) for m, k in zip("CIRV", "CHAV")
    )
    assert vigenere.casefold() == c.accepted_answers("F3")[0]


def test_cada_etapa_tem_exatamente_duas_dicas():
    import provas_conteudo as c
    for etapa in c.STAGE_ORDER:
        dicas = c.hints(etapa)
        assert len(dicas) == 2, etapa
        assert all(d.strip() for d in dicas), etapa
        assert dicas[0] != dicas[1], etapa


def test_a_dica_nao_entrega_a_resposta():
    import provas_conteudo as c
    import provas_validacao as v
    for etapa in c.STAGE_ORDER:
        for numero in (1, 2):
            dica = c.hint(etapa, numero)
            assert not v.check_answer(etapa, dica), (etapa, numero)


def test_a_ordem_das_etapas_e_a_especificada():
    import provas_conteudo as c
    assert c.STAGE_ORDER == ("P1", "P2", "P3", "PR1", "PR2", "PR3", "F1", "F2", "F3")
    assert c.next_stage("P3") == "PR1"
    assert c.next_stage("PR3") == "F1"
    assert c.next_stage("F3") == ""
    assert c.next_stage("inventado") == ""


# ---------------------------------------------------------------------------
# 2. Validação
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("etapa,resposta", [
    ("P1", "ESPELHO"), ("P1", "espelho."), ("P1", "  Espelho  "),
    ("P2", "memória"), ("P2", "MEMORIA"),
    ("P3", "sala"),
    ("PR1", "A PROXIMA PISTA USA MORSE"), ("PR1", "a próxima pista usa morse"),
    ("PR2", "números"), ("PR3", "Futuro"),
    ("F1", "estrela"), ("F3", "Abra!"),
])
def test_respostas_certas_sao_aceitas(etapa, resposta):
    import provas_validacao as v
    assert v.check_answer(etapa, resposta)


@pytest.mark.parametrize("etapa,resposta", [
    ("P1", "espelhos"), ("P1", ""), ("P1", "segredo"),
    ("P2", "memorias"), ("P3", "salao"),
    ("PR1", "d suralpd slvwd xvd pruvh"),  # ainda cifrado
    ("PR2", "numero"), ("PR3", "passado"),
    ("F1", "estrelas"), ("F3", "chave"),
])
def test_respostas_erradas_sao_recusadas(etapa, resposta):
    import provas_validacao as v
    assert not v.check_answer(etapa, resposta)


def test_a_sequencia_da_constelacao():
    import provas_validacao as v
    assert v.check_sequence("F2", "BDAEC")
    assert v.check_sequence("F2", ["B", "D", "A", "E", "C"])
    assert not v.check_sequence("F2", "BDACE")
    assert not v.check_sequence("F2", "BD")
    assert v.sequence_is_partial("F2", "BD")
    assert not v.sequence_is_partial("F2", "BX")


# ---------------------------------------------------------------------------
# 3. Fluxo: as nove etapas
# ---------------------------------------------------------------------------

RESPOSTAS = {
    "P1": "ESPELHO", "P2": "MEMORIA", "P3": "SALA",
    "PR1": "A PROXIMA PISTA USA MORSE", "PR2": "NUMEROS", "PR3": "FUTURO",
    "F1": "ESTRELA", "F2": "BDAEC", "F3": "ABRA",
}


def _jogar_ate(uid, etapa_alvo, banco):
    """Joga as etapas em ordem até chegar na alvo (sem resolver a alvo)."""
    import provas_engine as motor
    import provas_conteudo as c

    motor.start(uid)
    for etapa in c.STAGE_ORDER:
        if etapa == etapa_alvo:
            return
        if c.has_modal(etapa):
            motor.submit_answer(uid, RESPOSTAS[etapa])
            motor.submit_modal(uid, etapa, RESPOSTAS[etapa])
        elif c.has_sequence(etapa):
            for letra in RESPOSTAS[etapa]:
                motor.click(uid, etapa, letra)
        else:
            motor.submit_answer(uid, RESPOSTAS[etapa])


def test_o_jogo_comeca_na_primeira_etapa(banco):
    import provas_engine as motor
    resultado = motor.start(DONO)
    assert resultado["kind"] == "inicio"
    assert resultado["stage"] == "P1"
    assert motor.current_stage(DONO) == "P1"


def test_as_nove_etapas_na_ordem_concedem_o_titulo(banco):
    import provas_conteudo as c
    import provas_engine as motor
    import provas_memoria as memoria

    motor.start(DONO)
    for etapa in c.STAGE_ORDER:
        assert motor.current_stage(DONO) == etapa, etapa
        if c.has_modal(etapa):
            motor.submit_answer(DONO, RESPOSTAS[etapa])
            resultado = motor.submit_modal(DONO, etapa, RESPOSTAS[etapa])
            assert resultado["kind"] == "modal_certo"
        elif c.has_sequence(etapa):
            for letra in RESPOSTAS[etapa]:
                resultado = motor.click(DONO, etapa, letra)
            assert resultado["kind"] == "sequencia_certa"
        else:
            resultado = motor.submit_answer(DONO, RESPOSTAS[etapa])
            assert resultado["kind"] in ("avancou", "final"), (etapa, resultado)

    assert resultado["kind"] == "final"
    assert resultado["finished"] is True
    assert memoria.all_stages_done(DONO)
    assert memoria.has_title(DONO, "desbravador_da_ganancia")
    assert motor.current_stage(DONO) == ""


def test_resposta_errada_nao_avanca(banco):
    import provas_engine as motor
    motor.start(DONO)
    resultado = motor.submit_answer(DONO, "ERRADO")
    assert resultado["kind"] == "errado"
    assert motor.current_stage(DONO) == "P1"


def test_tentativas_sao_ilimitadas_e_registradas(banco):
    import provas_engine as motor
    import provas_memoria as memoria
    motor.start(DONO)
    for _ in range(5):
        motor.submit_answer(DONO, "ERRADO")
    assert memoria.count_attempts(DONO, "P1") == 5
    assert motor.current_stage(DONO) == "P1"
    # e ainda pode acertar depois
    assert motor.submit_answer(DONO, "ESPELHO")["kind"] == "avancou"


def test_as_duas_dicas_sao_persistentes(banco):
    import provas_engine as motor
    import provas_memoria as memoria
    motor.start(DONO)
    primeira = motor.request_hint(DONO, "P1", 1)
    assert primeira["kind"] == "dica" and primeira["already"] is False
    segunda = motor.request_hint(DONO, "P1", 2)
    assert segunda["kind"] == "dica"
    assert memoria.get_hints(DONO, "P1") == [1, 2]
    # consultar de novo não perde nada e avisa que já tinha
    de_novo = motor.request_hint(DONO, "P1", 1)
    assert de_novo["already"] is True


def test_o_modal_de_f1_e_obrigatorio(banco):
    import provas_engine as motor
    _jogar_ate(DONO, "F1", banco)

    # acertar o texto NÃO avança: libera o botão
    resultado = motor.submit_answer(DONO, "ESTRELA")
    assert resultado["kind"] == "modal"
    assert motor.current_stage(DONO) == "F1"

    # e a etapa seguinte ainda não existe
    assert motor.submit_modal(DONO, "F1", "ERRADO")["kind"] == "errado"
    assert motor.current_stage(DONO) == "F1"

    certo = motor.submit_modal(DONO, "F1", "estrela")
    assert certo["kind"] == "modal_certo"
    assert motor.current_stage(DONO) == "F2"


def test_o_modal_nao_abre_sem_antes_resolver_o_enigma(banco):
    import provas_engine as motor
    _jogar_ate(DONO, "F1", banco)
    resultado = motor.submit_modal(DONO, "F1", "ESTRELA")
    assert resultado["kind"] == "bloqueado"
    assert motor.current_stage(DONO) == "F1"


def test_sequencia_errada_permite_tentar_de_novo(banco):
    import provas_engine as motor
    _jogar_ate(DONO, "F2", banco)

    errado = motor.click(DONO, "F2", "A")
    assert errado["kind"] == "sequencia_errada"
    assert motor.current_stage(DONO) == "F2"

    # agora a sequência certa
    resultado = None
    for letra in "BDAEC":
        resultado = motor.click(DONO, "F2", letra)
    assert resultado["kind"] == "sequencia_certa"
    assert motor.current_stage(DONO) == "F3"


def test_a_sequencia_parcial_e_guardada(banco):
    import provas_engine as motor
    import provas_memoria as memoria
    _jogar_ate(DONO, "F2", banco)
    motor.click(DONO, "F2", "B")
    motor.click(DONO, "F2", "D")
    assert memoria.get_interaction(DONO, "F2")["sequence"] == "BD"
    assert motor.current_stage(DONO) == "F2"


def test_o_progresso_sobrevive_a_uma_reinicializacao(banco):
    """O progresso está no banco: uma sessão nova retoma igual."""
    import provas_engine as motor
    _jogar_ate(DONO, "PR2", banco)
    motor.request_hint(DONO, "PR2", 1)

    # simula reinício: nada em memória, só o banco
    estado = motor.state(DONO)
    assert estado["stage"] == "PR2"
    assert estado["hints"] == [1]
    retomada = motor.resume(DONO)
    assert retomada["kind"] == "retomada"
    assert retomada["stage"] == "PR2"


def test_rodar_de_novo_nao_reinicia(banco):
    import provas_engine as motor
    motor.start(DONO)
    motor.submit_answer(DONO, "ESPELHO")
    de_novo = motor.start(DONO)
    assert de_novo["kind"] == "retomada"
    assert motor.current_stage(DONO) == "P2"


def test_quem_terminou_recebe_o_aviso_de_concluido(banco):
    import provas_conteudo as c
    import provas_engine as motor
    motor.start(DONO)
    for etapa in c.STAGE_ORDER:
        if c.has_modal(etapa):
            motor.submit_answer(DONO, RESPOSTAS[etapa])
            motor.submit_modal(DONO, etapa, RESPOSTAS[etapa])
        elif c.has_sequence(etapa):
            for letra in RESPOSTAS[etapa]:
                motor.click(DONO, etapa, letra)
        else:
            motor.submit_answer(DONO, RESPOSTAS[etapa])
    estado = motor.state(DONO)
    assert estado["kind"] == "concluido"
    assert motor.start(DONO)["kind"] == "concluido"


def test_nao_da_para_pular_etapa(banco):
    import provas_engine as motor
    motor.start(DONO)
    # tenta agir numa etapa que não é a dele
    assert motor.can_play_stage(DONO, "F3") is False
    assert motor.submit_modal(DONO, "F1", "ESTRELA")["kind"] == "bloqueado"
    assert motor.click(DONO, "F2", "B")["kind"] == "bloqueado"
    assert motor.request_hint(DONO, "F3", 1)["kind"] == "bloqueado"


def test_botao_de_etapa_que_ja_passou_nao_vale(banco):
    import provas_engine as motor
    motor.start(DONO)
    motor.submit_answer(DONO, "ESPELHO")   # agora está em P2
    assert motor.can_play_stage(DONO, "P1") is False


# ---------------------------------------------------------------------------
# 4. Títulos
# ---------------------------------------------------------------------------

def test_o_titulo_nao_sai_sem_as_nove_etapas(banco):
    import provas_memoria as memoria
    memoria.save_progress(DONO, completed=["P1", "P2", "P3"])
    assert memoria.grant_final_title(DONO) is False
    assert not memoria.has_title(DONO, "desbravador_da_ganancia")


def test_equipar_exige_ter_desbloqueado(banco):
    import provas_memoria as memoria
    assert memoria.equip_title(DONO, "desbravador_da_ganancia") is False
    memoria.unlock_title(DONO, "desbravador_da_ganancia")
    assert memoria.equip_title(DONO, "desbravador_da_ganancia") is True
    assert memoria.get_equipped_title(DONO)["name"] == "Desbravador da Ganância"


def test_equipar_e_desequipar(banco):
    import provas_memoria as memoria
    memoria.unlock_title(DONO, "desbravador_da_ganancia")
    memoria.equip_title(DONO, "desbravador_da_ganancia")
    assert memoria.get_display_name(DONO, "Pietro") == "Desbravador da Ganância"
    memoria.unequip_title(DONO)
    assert memoria.get_display_name(DONO, "Pietro") == "Pietro"


def test_o_titulo_nao_duplica(banco):
    import provas_memoria as memoria
    assert memoria.unlock_title(DONO, "desbravador_da_ganancia") is True
    assert memoria.unlock_title(DONO, "desbravador_da_ganancia") is False
    assert len(memoria.get_unlocked_titles(DONO)) == 1


def test_o_titulo_aparece_na_lista_e_marca_o_equipado(banco):
    import titulos
    import provas_memoria as memoria
    memoria.unlock_title(DONO, "desbravador_da_ganancia")
    memoria.equip_title(DONO, "desbravador_da_ganancia")
    lista = titulos.list_titles(DONO)
    assert len(lista) == 1
    assert lista[0]["equipped"] is True
    assert "Desbravador da Ganância" in titulos.summary_text(DONO, "Pietro")


def test_resolver_o_titulo_pelo_nome(banco):
    import titulos
    assert titulos.resolve_slug("Desbravador da Ganância") == "desbravador_da_ganancia"
    assert titulos.resolve_slug("desbravador") == "desbravador_da_ganancia"
    assert titulos.resolve_slug("inexistente") is None


# ---------------------------------------------------------------------------
# 5. Acesso: só o proprietário
# ---------------------------------------------------------------------------

def test_o_id_do_proprietario_vem_do_projeto():
    import provas_acesso as acesso
    assert acesso.owner_id() == DONO
    assert acesso.is_owner(DONO) is True
    assert acesso.is_owner(OUTRO) is False


def test_o_modo_exclusivo_esta_ativo():
    import provas_acesso as acesso
    assert acesso.access_mode() == "owner"
    assert acesso.is_allowed(DONO) is True
    assert acesso.is_allowed(OUTRO) is False


def test_ninguem_pode_contornar_o_modo_exclusivo():
    import provas_acesso as acesso
    # mesmo com a linha marcada como "public", o modo owner manda
    assert acesso.can_use(OUTRO, "public") is False
    assert acesso.can_use(DONO, "owner") is True


def test_uma_mensagem_de_recusa_nao_entrega_nada():
    import provas_acesso as acesso
    texto = acesso.denied_message()
    assert "P1" not in texto and "ESPELHO" not in texto
    assert len(texto) < 200


class _RespostaFalsa:
    def __init__(self):
        self.enviado = None

    def is_done(self):
        return False

    async def send_message(self, texto, ephemeral=False):
        self.enviado = (texto, ephemeral)


class _InteracaoFalsa:
    def __init__(self, uid):
        class _U:
            pass
        self.user = _U()
        self.user.id = int(uid)
        self.response = _RespostaFalsa()
        self.followup = None


def test_o_guard_recusa_estranho_e_libera_o_dono():
    """O guard é assíncrono; aqui roda no laço sem precisar de plugin."""
    import asyncio

    import provas_acesso as acesso

    async def cenario():
        intruso = _InteracaoFalsa(OUTRO)
        assert await acesso.guard(intruso) is False
        assert intruso.response.enviado[1] is True  # efêmero

        dono = _InteracaoFalsa(DONO)
        assert await acesso.guard(dono) is True
        assert dono.response.enviado is None

    asyncio.run(cenario())


# ---------------------------------------------------------------------------
# 6. Integração com os bots
# ---------------------------------------------------------------------------

def test_os_tres_bots_usam_o_titulo_no_lugar_do_nome(banco):
    """Rem, Ram e Echidna leem o nome pelo mesmo lugar."""
    import provas_memoria as memoria
    import bot_echidna
    import bot_ram
    import bot_rem

    memoria.unlock_title(DONO, "desbravador_da_ganancia")
    memoria.equip_title(DONO, "desbravador_da_ganancia")

    for modulo in (bot_rem, bot_ram, bot_echidna):
        assert modulo._nome_de_tratamento(DONO, "Pietro") == "Desbravador da Ganância"

    memoria.unequip_title(DONO)
    for modulo in (bot_rem, bot_ram, bot_echidna):
        assert modulo._nome_de_tratamento(DONO, "Pietro") == "Pietro"


def test_sem_titulo_o_nome_continua(banco):
    import titulos
    assert titulos.display_name(OUTRO, "Pietro") == "Pietro"


# ---------------------------------------------------------------------------
# 7. Administração
# ---------------------------------------------------------------------------

def test_admin_consultar_mostra_o_progresso(banco):
    import provas_engine as motor
    motor.start(DONO)
    motor.submit_answer(DONO, "ESPELHO")
    texto = motor.admin_consultar(DONO)
    assert "P2" in texto
    assert "1/9" in texto


def test_admin_concluir_so_na_ordem(banco):
    import provas_engine as motor
    motor.start(DONO)
    assert "fora de ordem" in motor.admin_concluir(DONO, "F3")
    assert "marcada como concluída" in motor.admin_concluir(DONO, "P1")
    assert motor.current_stage(DONO) == "P2"


def test_admin_titulo_exige_historico(banco):
    import provas_engine as motor
    motor.start(DONO)
    assert "incompleto" in motor.admin_titulo(DONO, True)


def test_admin_reiniciar_zera_tudo(banco):
    import provas_engine as motor
    import provas_memoria as memoria
    motor.start(DONO)
    motor.submit_answer(DONO, "ESPELHO")
    motor.request_hint(DONO, "P2", 1)
    motor.admin_reiniciar(DONO)
    assert motor.current_stage(DONO) == "P1"
    assert memoria.get_progress(DONO)["completed"] == []
    assert memoria.get_hints(DONO, "P2") == []
    assert memoria.count_attempts(DONO) == 0


def test_admin_estatisticas(banco):
    import provas_engine as motor
    motor.start(DONO)
    motor.submit_answer(DONO, "ESPELHO")
    texto = motor.admin_estatisticas()
    assert "Jogadores" in texto
    assert "Acertos por etapa" in texto


# ---------------------------------------------------------------------------
# 8. Comandos registrados
# ---------------------------------------------------------------------------

def test_os_comandos_das_provacoes_estao_na_arvore():
    """`/provacoes`, `/titulos` e `/provas_admin` existem e são exclusivos."""
    import slash_commands as slash

    registrados = {}
    grupo_registrado = {}

    class _Arvore:
        def command(self, name, description=""):
            def decorator(func):
                registrados[name] = description
                return func
            return decorator

        def add_command(self, grupo):
            grupo_registrado[grupo.name] = grupo

    slash.register_trial_commands(_Arvore(), {})
    assert "provacoes" in registrados
    assert "titulos" in registrados
    assert "provas_admin" in grupo_registrado

    nomes = {c.name for c in grupo_registrado["provas_admin"].commands}
    assert {"consultar", "reiniciar", "concluir", "titulo", "estatisticas"} <= nomes
