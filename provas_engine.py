"""O motor das Provações: onde a resposta certa vira progresso.

Separado dos comandos de propósito. Os comandos falam com o Discord; este
módulo decide o que aconteceu e o que muda no banco. Assim o fluxo inteiro —
nove etapas, dicas, modal, sequência, título — pode ser testado sem Discord.

Nada aqui levanta exceção para fora: cada falha de banco é registrada e
devolvida como estado, porque derrubar o jogo por causa de um log não faz
sentido.
"""
from __future__ import annotations

import random

import provas_acesso as acesso
import provas_conteudo as conteudo
import provas_dialogo as dialogo
import provas_memoria as memoria
import provas_validacao as validacao


# ---------------------------------------------------------------------------
# Leitura de estado
# ---------------------------------------------------------------------------

def snapshot(user_id):
    """Tudo o que a interface precisa saber, em uma leitura."""
    progresso = memoria.get_progress(user_id)
    etapa = str(progresso.get("current_stage") or conteudo.first_stage()).upper()
    if progresso.get("status") == memoria.STATUS_CONCLUIDO:
        etapa = ""
    interacao = memoria.get_interaction(user_id, etapa) if etapa else {
        "sequence": "", "pending": "", "attempts": 0,
        "modal_done": False, "unlocked": False,
    }
    return {
        "progress": progresso,
        "stage": etapa,
        "hints": memoria.get_hints(user_id, etapa) if etapa else [],
        "interaction": interacao,
        "done": progresso.get("status") == memoria.STATUS_CONCLUIDO,
        "equipped_title": memoria.get_equipped_title(user_id),
    }


def state(user_id):
    """O estado resumido que a interface usa para decidir o que mostrar."""
    dados = snapshot(user_id)
    if dados["done"]:
        return {"kind": "concluido", **dados}
    etapa = dados["stage"]
    if not etapa:
        return {"kind": "concluido", **dados}
    if not memoria.has_progress(user_id):
        return {"kind": "novo", **dados}
    if dados["interaction"].get("modal_done") or dados["interaction"].get("unlocked"):
        # F1 já foi resolvida por modal: o mapa da próxima etapa pode sair.
        return {"kind": "liberado", **dados}
    return {"kind": "andamento", **dados}


# ---------------------------------------------------------------------------
# Começo e retomada
# ---------------------------------------------------------------------------

def start(user_id):
    """Começa do zero. Só faz efeito se o jogador nunca começou.

    Devolve o texto de abertura e o estado. Quem já tem progresso recebe a
    retomada — `/provacoes` nunca reinicia nada.
    """
    if memoria.has_progress(user_id):
        return resume(user_id)
    memoria.save_progress(
        user_id,
        current_stage=conteudo.first_stage(),
        status=memoria.STATUS_JOGANDO,
        completed=[],
        hints={},
        access=memoria.ACCESS_OWNER if acesso.access_mode() == "owner" else memoria.ACCESS_PUBLIC,
    )
    etapa = conteudo.first_stage()
    partes = [dialogo.intro()]
    intro_prova = dialogo.trial_intro(conteudo.trial_of(etapa))
    if intro_prova:
        partes.append(intro_prova)
    print(f"[PROVAÇÃO] Início para {user_id}.")
    return {"kind": "inicio", "stage": etapa, "text": "\n\n".join(partes)}


def resume(user_id):
    """Retoma exatamente onde parou. Não apaga nada."""
    dados = state(user_id)
    if dados["kind"] == "concluido":
        return {"kind": "concluido", "stage": "", "text": dialogo.ALREADY_DONE}
    etapa = dados["stage"]
    texto = dialogo.resume(etapa)
    print(f"[PROVAÇÃO] Retomada de {user_id} na etapa {etapa}.")
    return {"kind": "retomada", "stage": etapa, "text": texto}


def current_stage(user_id) -> str:
    """A etapa em que o jogador está — "" se terminou."""
    progresso = memoria.get_progress(user_id)
    if progresso.get("status") == memoria.STATUS_CONCLUIDO:
        return ""
    return str(progresso.get("current_stage") or conteudo.first_stage()).upper()


def can_play_stage(user_id, stage_id) -> bool:
    """O jogador está NESTA etapa? É a trava contra pular etapa.

    Toda interação — botão, modal, texto — confere isto antes de agir. Sem
    isso, um botão antigo continuaria valendo depois de a etapa ter passado.
    """
    return current_stage(user_id) == str(stage_id or "").upper()


# ---------------------------------------------------------------------------
# Respostas de texto
# ---------------------------------------------------------------------------

def submit_answer(user_id, resposta, chooser=None):
    """Avalia uma resposta digitada para a etapa atual.

    Devolve um dicionário com `kind`: "certo", "errado", "modal", "bloqueado"
    ou "concluido".
    """
    etapa = current_stage(user_id)
    if not etapa:
        return {"kind": "concluido", "text": dialogo.ALREADY_DONE, "stage": ""}
    if validacao.is_blank(resposta):
        return {"kind": "errado", "stage": etapa,
                "text": dialogo.wrong(etapa, chooser), "blank": True}

    # A etapa pode exigir o modal antes de aceitar a resposta digitada.
    if conteudo.has_modal(etapa):
        return _submit_with_modal(user_id, etapa, resposta, chooser)

    # F2 é resolvida pelos botões da constelação, não por texto digitado.
    if conteudo.has_sequence(etapa):
        return {
            "kind": "sequencia",
            "stage": etapa,
            "text": "As estrelas da constelação respondem ao toque, não à voz. Use os botões A–E.",
        }

    certo = validacao.check_answer(etapa, resposta)
    memoria.record_attempt(user_id, etapa, resposta, certo, kind="text")
    if not certo:
        return {
            "kind": "errado",
            "stage": etapa,
            "text": dialogo.wrong(etapa, chooser),
            "attempts": memoria.count_attempts(user_id, etapa),
        }
    return _advance(user_id, etapa, chooser)


def _submit_with_modal(user_id, etapa, resposta, chooser=None):
    """F1: acertar o texto libera o botão; não avança sozinho."""
    config = conteudo.modal_config(etapa)
    interacao = memoria.get_interaction(user_id, etapa)

    if interacao.get("modal_done"):
        # O modal já foi validado: a etapa está concluída de fato.
        return _advance(user_id, etapa, chooser)

    certo = validacao.check_answer(etapa, resposta)
    memoria.record_attempt(user_id, etapa, resposta, certo, kind="text")
    if not certo:
        return {
            "kind": "errado",
            "stage": etapa,
            "text": dialogo.wrong(etapa, chooser),
            "attempts": memoria.count_attempts(user_id, etapa),
        }

    memoria.save_interaction(user_id, etapa, unlocked=True)
    print(f"[PROVAÇÃO] {user_id}: {etapa} liberada para o modal.")
    return {
        "kind": "modal",
        "stage": etapa,
        "text": dialogo.MODAL_PROMPT,
        "button": str(config.get("button") or "Inserir resposta"),
    }


def submit_modal(user_id, stage_id, resposta):
    """A resposta digitada no modal de F1. Valida no servidor."""
    etapa = str(stage_id or "").upper()
    if not can_play_stage(user_id, etapa):
        return {"kind": "bloqueado", "stage": etapa,
                "text": "Essa etapa já passou. Você está em outra."}
    if not conteudo.has_modal(etapa):
        return {"kind": "bloqueado", "stage": etapa, "text": ""}

    interacao = memoria.get_interaction(user_id, etapa)
    if not interacao.get("unlocked"):
        return {
            "kind": "bloqueado",
            "stage": etapa,
            "text": "Você ainda não chegou lá. Resolva o enigma primeiro.",
        }
    if interacao.get("modal_done"):
        return {"kind": "bloqueado", "stage": etapa,
                "text": "Isso já foi registrado."}

    certo = validacao.check_modal(etapa, resposta)
    memoria.record_attempt(user_id, etapa, resposta, certo, kind="modal")
    if not certo:
        return {
            "kind": "errado",
            "stage": etapa,
            "text": dialogo.MODAL_WRONG,
            "modal": True,
        }

    memoria.save_interaction(user_id, etapa, modal_done=True)
    print(f"[PROVAÇÃO] {user_id}: modal de {etapa} validado.")
    avancou = _advance(user_id, etapa)
    return {
        "kind": "modal_certo",
        "stage": etapa,
        "text": dialogo.MODAL_RIGHT,
        "next": avancou,
    }


# ---------------------------------------------------------------------------
# Sequência de botões (F2)
# ---------------------------------------------------------------------------

def click(user_id, stage_id, botao):
    """Registra um clique na sequência e diz se ela fechou."""
    etapa = str(stage_id or "").upper()
    if not can_play_stage(user_id, etapa):
        return {"kind": "bloqueado", "stage": etapa,
                "text": "Essa etapa já passou. Você está em outra."}
    if not conteudo.has_sequence(etapa):
        return {"kind": "bloqueado", "stage": etapa, "text": ""}

    interacao = memoria.get_interaction(user_id, etapa)
    atual = str(interacao.get("sequence") or "")
    nova = validacao.append_click(atual, botao)

    if validacao.check_sequence(etapa, nova):
        memoria.save_interaction(user_id, etapa, sequence=nova, pending="")
        memoria.record_attempt(user_id, etapa, nova, True, kind="sequence")
        print(f"[PROVAÇÃO] {user_id}: sequência de {etapa} correta.")
        avancou = _advance(user_id, etapa)
        return {
            "kind": "sequencia_certa",
            "stage": etapa,
            "text": dialogo.SEQUENCE_RIGHT,
            "sequence": nova,
            "next": avancou,
        }

    if validacao.sequence_is_partial(etapa, nova):
        # Ainda no caminho certo: guarda e espera o próximo clique.
        memoria.save_interaction(user_id, etapa, sequence=nova, pending="")
        return {"kind": "parcial", "stage": etapa, "sequence": nova, "text": ""}

    # Errou: a sequência reinicia, mas o clique que ele acabou de dar conta
    # como o primeiro de uma nova tentativa, se servir.
    reinicio = botao if validacao.sequence_is_partial(etapa, botao) else ""
    tentativas = int(interacao.get("attempts") or 0) + 1
    memoria.save_interaction(
        user_id, etapa, sequence=reinicio, pending="", attempts=tentativas
    )
    memoria.record_attempt(user_id, etapa, nova, False, kind="sequence")
    print(f"[PROVAÇÃO] {user_id}: sequência de {etapa} errada ({nova}).")
    return {
        "kind": "sequencia_errada",
        "stage": etapa,
        "sequence": reinicio,
        "attempts": tentativas,
        "text": dialogo.sequence_wrong(tentativas),
    }


def reset_sequence(user_id, stage_id):
    etapa = str(stage_id or "").upper()
    memoria.save_interaction(user_id, etapa, sequence="", pending="")
    return {"kind": "sequencia_reiniciada", "stage": etapa,
            "text": dialogo.SEQUENCE_RESET}


# ---------------------------------------------------------------------------
# Dicas
# ---------------------------------------------------------------------------

def request_hint(user_id, stage_id, numero):
    """Libera e devolve uma dica. Persistente: consultar de novo é grátis."""
    etapa = str(stage_id or "").upper()
    if not can_play_stage(user_id, etapa):
        return {"kind": "bloqueado", "stage": etapa, "text": ""}
    try:
        numero = int(numero)
    except (TypeError, ValueError):
        numero = 1
    if numero not in (1, 2):
        numero = 1

    texto = conteudo.hint(etapa, numero)
    if not texto:
        return {"kind": "vazia", "stage": etapa, "text": ""}

    ja_tinha = numero in memoria.get_hints(user_id, etapa)
    if not ja_tinha:
        memoria.unlock_hint(user_id, etapa, numero)
        print(f"[PROVAÇÃO] {user_id}: dica {numero} de {etapa} liberada.")

    return {
        "kind": "dica",
        "stage": etapa,
        "numero": numero,
        "text": texto,
        "already": ja_tinha,
        "intro": dialogo.HINT_ALREADY if ja_tinha else dialogo.hint_intro(numero),
    }


def unlocked_hints(user_id, stage_id):
    etapa = str(stage_id or "").upper()
    return memoria.get_hints(user_id, etapa)


# ---------------------------------------------------------------------------
# Avanço
# ---------------------------------------------------------------------------

def _advance(user_id, etapa, chooser=None):
    """Conclui a etapa, avança, e monta a fala de acerto + próxima.

    Uma escrita só para concluir e avançar (`complete_stage`), para não haver
    estado em que a pessoa concluiu e continua presa.
    """
    prova_atual = conteudo.trial_of(etapa)
    feitas, proxima, terminou = memoria.complete_stage(user_id, etapa)
    memoria.clear_interaction(user_id)
    print(f"[PROVAÇÃO] {user_id}: {etapa} concluída; próxima={proxima or 'fim'}.")

    partes = [dialogo.correct(etapa, chooser)]

    if terminou:
        entregou = memoria.grant_final_title(user_id)
        partes.append("")
        partes.append(dialogo.CONCLUSION)
        if entregou:
            print(f"[PROVAÇÃO] {user_id}: título final entregue.")
        return {
            "kind": "final",
            "stage": etapa,
            "text": "\n\n".join(partes),
            "finished": True,
            "title": conteudo.TITULO_FINAL,
            "completed": feitas,
        }

    if conteudo.trial_of(proxima) != prova_atual:
        # Fim de provação: fala de fecho e a introdução da próxima.
        fecho = dialogo.trial_complete(prova_atual)
        if fecho:
            partes.append("")
            partes.append(fecho)
        intro = dialogo.trial_intro(conteudo.trial_of(proxima))
        if intro:
            partes.append("")
            partes.append(intro)

    return {
        "kind": "avancou",
        "stage": etapa,
        "next": proxima,
        "text": "\n\n".join(partes),
        "completed": feitas,
        "trial_changed": conteudo.trial_of(proxima) != prova_atual,
    }


def stage_view(user_id, stage_id=""):
    """O que mostrar para uma etapa: enunciado, progresso e dicas abertas."""
    etapa = str(stage_id or "").upper() or current_stage(user_id)
    dados = conteudo.stage(etapa)
    if not dados:
        return {}
    return {
        "id": etapa,
        "title": dados.get("title") or "",
        "trial": dados.get("trial") or "",
        "trial_title": conteudo.trial_title(dados.get("trial") or ""),
        "ordinal": dados.get("ordinal") or 0,
        "puzzle": dados.get("puzzle") or "",
        "method": conteudo.method(etapa),
        "progress": conteudo.progress_label(etapa),
        "hints": memoria.get_hints(user_id, etapa),
        "has_modal": conteudo.has_modal(etapa),
        "has_sequence": conteudo.has_sequence(etapa),
        "sequence": conteudo.sequence_of(etapa),
    }


# ---------------------------------------------------------------------------
# Administração
# ---------------------------------------------------------------------------

def admin_consultar(user_id):
    """O progresso detalhado, para o /provas_admin consultar."""
    dados = snapshot(user_id)
    linhas = [
        f"**Jogador** `{user_id}`",
        f"Status: `{dados['progress'].get('status')}`",
        f"Etapa atual: `{dados['stage'] or '—'}`",
        f"Concluídas: `{len(dados['progress'].get('completed') or [])}/9`",
        "Título equipado: "
        + (f"`{dados['equipped_title']['name']}`" if dados["equipped_title"] else "nenhum"),
    ]
    feitas = dados["progress"].get("completed") or []
    if feitas:
        linhas.append("Etapas: " + ", ".join(f"`{s}`" for s in feitas))
    dicas = dados["progress"].get("hints") or {}
    if dicas:
        linhas.append(
            "Dicas: " + ", ".join(f"`{k}`={len(v)}" for k, v in dicas.items())
        )
    tentativas = memoria.count_attempts(user_id)
    linhas.append(f"Tentativas registradas: `{tentativas}`")
    return "\n".join(linhas)


def admin_reiniciar(user_id):
    memoria.reset_progress(user_id)
    print(f"[PROVAÇÃO] ADMIN: progresso de {user_id} reiniciado.")
    return f"Progresso de `{user_id}` apagado. Ele volta ao começo."


def admin_concluir(user_id, stage_id):
    """Marca uma etapa como concluída manualmente, na ordem correta."""
    etapa = str(stage_id or "").upper()
    if not conteudo.exists(etapa):
        return f"Etapa `{stage_id}` não existe."
    atual = current_stage(user_id)
    if not atual:
        return "Esse jogador já concluiu tudo."
    if etapa != atual:
        return (
            f"Ele está em `{atual}`. Concluir `{etapa}` fora de ordem deixaria "
            "o progresso inconsistente."
        )
    resultado = _advance(user_id, etapa)
    print(f"[PROVAÇÃO] ADMIN: {etapa} marcada como concluída para {user_id}.")
    proxima = resultado.get("next") or "fim"
    return f"Etapa `{etapa}` marcada como concluída. Próxima: `{proxima}`."


def admin_titulo(user_id, conceder=True):
    """Dá ou tira o título final. Conceder exige o histórico completo."""
    if conceder:
        if not memoria.grant_final_title(user_id):
            return (
                "Não dá para conceder: o histórico de etapas dele está "
                "incompleto. O título exige as nove."
            )
        return f"Título **{conteudo.TITULO_FINAL}** concedido a `{user_id}`."
    memoria.revoke_title(user_id, "desbravador_da_ganancia")
    memoria.unequip_title(user_id)
    print(f"[PROVAÇÃO] ADMIN: título removido de {user_id}.")
    return f"Título removido de `{user_id}`."


def admin_estatisticas():
    dados = memoria.stats()
    linhas = [
        "**Estatísticas das Provações**",
        "",
        f"Jogadores: `{dados['jogadores']}`",
        f"Concluíram: `{dados['concluiram']}`",
        f"Tentativas: `{dados['tentativas']}` (acertos: `{dados['acertos']}`)",
        f"Títulos entregues: `{dados['titulos']}`",
    ]
    etapas = dados.get("etapas_concluidas") or {}
    if etapas:
        linhas.append("")
        linhas.append("Acertos por etapa:")
        for chave in conteudo.STAGE_ORDER:
            if chave in etapas:
                linhas.append(f"`{chave}` — {etapas[chave]}")
    return "\n".join(linhas)
