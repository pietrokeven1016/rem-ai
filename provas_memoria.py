"""Persistência do Sistema de Provações.

Tudo vai para o Supabase — nada fica só em memória. O bot pode reiniciar, cair
ou ser redeployado no meio de uma etapa: o progresso está no banco e o
`/provacoes` retoma de onde parou.

Regra que vale para todas as operações de escrita daqui: **a conclusão de uma
etapa e a liberação da próxima são uma só escrita**. Se a etapa entra em
`completed`, a `current_stage` já sai avançada na mesma chamada — não existe
um estado intermediário onde a pessoa concluiu e continua presa.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from memory import supabase

import provas_conteudo as conteudo

STATUS_JOGANDO = "jogando"
STATUS_CONCLUIDO = "concluido"

# Modo de acesso: enquanto estiver em "owner", só o proprietário usa o
# sistema. Está aqui para virar "public" um dia sem mexer em mais nada.
ACCESS_OWNER = "owner"
ACCESS_PUBLIC = "public"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _as_list(value) -> list:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []
    return []


def _as_dict(value) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except (ValueError, TypeError):
            return {}
    return {}


# ---------------------------------------------------------------------------
# Progresso
# ---------------------------------------------------------------------------

def get_progress(user_id):
    """O progresso do jogador. Sem linha ainda: um progresso zerado."""
    result = (
        supabase.table("provas_progresso")
        .select("user_id, current_stage, status, completed, hints, "
                "equipped_title, access, created_at, updated_at")
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = result.data or []
    if not rows:
        return {
            "user_id": str(user_id),
            "current_stage": conteudo.first_stage(),
            "status": STATUS_JOGANDO,
            "completed": [],
            "hints": {},
            "equipped_title": None,
            "access": ACCESS_OWNER,
            "created_at": None,
            "updated_at": None,
        }
    row = dict(rows[0])
    row["completed"] = _as_list(row.get("completed"))
    row["hints"] = _as_dict(row.get("hints"))
    return row


def has_progress(user_id) -> bool:
    """O jogador já começou? (linha existe)"""
    result = (
        supabase.table("provas_progresso")
        .select("user_id")
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )
    return bool(result.data)


def save_progress(user_id, **campos):
    """Grava o progresso. Campo não passado é preservado.

    `None` explícito em `equipped_title` é respeitado (é como se desequipa),
    por isso a lista de campos é montada à mão em vez de filtrar None.
    """
    atual = get_progress(user_id)
    valores = {
        "user_id": str(user_id),
        "current_stage": atual.get("current_stage") or conteudo.first_stage(),
        "status": atual.get("status") or STATUS_JOGANDO,
        "completed": atual.get("completed") or [],
        "hints": atual.get("hints") or {},
        "equipped_title": atual.get("equipped_title"),
        "access": atual.get("access") or ACCESS_OWNER,
        "updated_at": _now_iso(),
    }
    for chave in ("current_stage", "status", "completed", "hints",
                  "equipped_title", "access"):
        if chave in campos:
            valores[chave] = campos[chave]
    if valores.get("completed") is None:
        valores["completed"] = []
    if valores.get("hints") is None:
        valores["hints"] = {}
    supabase.table("provas_progresso").upsert(
        valores, on_conflict="user_id"
    ).execute()
    return valores


def complete_stage(user_id, stage_id):
    """Conclui a etapa e já aponta para a próxima — uma escrita só.

    Devolve (concluidas, proxima, terminou). `proxima` é "" quando era a
    última etapa.
    """
    chave = str(stage_id or "").upper()
    atual = get_progress(user_id)
    feitas = [str(s) for s in (atual.get("completed") or [])]
    if chave and chave not in feitas:
        feitas.append(chave)

    proxima = conteudo.next_stage(chave)
    terminou = not proxima
    save_progress(
        user_id,
        completed=feitas,
        current_stage=proxima or chave,
        status=STATUS_CONCLUIDO if terminou else STATUS_JOGANDO,
    )
    return feitas, proxima, terminou


def is_completed(user_id, stage_id) -> bool:
    feitas = get_progress(user_id).get("completed") or []
    return str(stage_id or "").upper() in [str(s).upper() for s in feitas]


def reset_progress(user_id):
    """Zera tudo: progresso, interação, tentativas e títulos do jogador.

    Não apaga o catálogo de títulos — só o que este jogador desbloqueou.
    """
    uid = str(user_id)
    save_progress(
        uid,
        current_stage=conteudo.first_stage(),
        status=STATUS_JOGANDO,
        completed=[],
        hints={},
        equipped_title=None,
    )
    supabase.table("provas_interacao").delete().eq("user_id", uid).execute()
    supabase.table("provas_tentativas").delete().eq("user_id", uid).execute()
    supabase.table("provas_titulos_user").delete().eq("user_id", uid).execute()
    return True


# ---------------------------------------------------------------------------
# Dicas
# ---------------------------------------------------------------------------

def get_hints(user_id, stage_id) -> list[int]:
    """Quais dicas da etapa já foram desbloqueadas (1 e/ou 2)."""
    chave = str(stage_id or "").upper()
    todas = get_progress(user_id).get("hints") or {}
    numeros = _as_list(todas.get(chave))
    return sorted({int(n) for n in numeros if str(n).isdigit()})


def unlock_hint(user_id, stage_id, numero):
    """Libera a dica e devolve a lista atualizada. Idempotente."""
    chave = str(stage_id or "").upper()
    numero = int(numero)
    atual = get_progress(user_id)
    todas = dict(atual.get("hints") or {})
    numeros = set(_as_list(todas.get(chave)))
    numeros.add(numero)
    todas[chave] = sorted(numeros)
    save_progress(user_id, hints=todas)
    return todas[chave]


# ---------------------------------------------------------------------------
# Interação (botões e modais)
# ---------------------------------------------------------------------------

def get_interaction(user_id, stage_id=""):
    """O estado dos botões/modais. Se a etapa mudou, começa limpo."""
    chave = str(stage_id or "").upper()
    result = (
        supabase.table("provas_interacao")
        .select("user_id, stage_id, sequence, pending, attempts, modal_done, unlocked")
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = result.data or []
    if not rows or (chave and str(rows[0].get("stage_id") or "").upper() != chave):
        return {
            "user_id": str(user_id), "stage_id": chave, "sequence": "",
            "pending": "", "attempts": 0, "modal_done": False,
            "unlocked": False,
        }
    row = dict(rows[0])
    row["modal_done"] = bool(row.get("modal_done"))
    row["unlocked"] = bool(row.get("unlocked"))
    row["attempts"] = int(row.get("attempts") or 0)
    return row


def save_interaction(user_id, stage_id, **campos):
    chave = str(stage_id or "").upper()
    atual = get_interaction(user_id, chave)
    valores = {
        "user_id": str(user_id),
        "stage_id": chave,
        "sequence": campos.get("sequence", atual.get("sequence") or ""),
        "pending": campos.get("pending", atual.get("pending") or ""),
        "attempts": int(campos.get("attempts", atual.get("attempts") or 0)),
        "modal_done": bool(campos.get("modal_done", atual.get("modal_done"))),
        "unlocked": bool(campos.get("unlocked", atual.get("unlocked"))),
        "updated_at": _now_iso(),
    }
    supabase.table("provas_interacao").upsert(
        valores, on_conflict="user_id"
    ).execute()
    return valores


def clear_interaction(user_id):
    supabase.table("provas_interacao").delete().eq(
        "user_id", str(user_id)
    ).execute()
    return True


# ---------------------------------------------------------------------------
# Tentativas
# ---------------------------------------------------------------------------

def record_attempt(user_id, stage_id, answer, correct, kind="text"):
    """Registra a tentativa. Nunca levanta: perder um log não pode travar o jogo."""
    try:
        supabase.table("provas_tentativas").insert({
            "user_id": str(user_id),
            "stage_id": str(stage_id or "").upper(),
            "answer": str(answer or "")[:400],
            "correct": bool(correct),
            "kind": str(kind or "text")[:20],
        }).execute()
        return True
    except Exception as error:
        print(f"[PROVAÇÃO] Falha ao registrar tentativa: {type(error).__name__}")
        return False


def count_attempts(user_id, stage_id=""):
    query = supabase.table("provas_tentativas").select("id").eq(
        "user_id", str(user_id)
    )
    if stage_id:
        query = query.eq("stage_id", str(stage_id).upper())
    result = query.execute()
    return len(result.data or [])


def last_wrong_line(user_id, stage_id) -> str:
    """A última resposta errada da etapa — para não repetir a mesma fala."""
    result = (
        supabase.table("provas_tentativas")
        .select("answer")
        .eq("user_id", str(user_id))
        .eq("stage_id", str(stage_id).upper())
        .eq("correct", False)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = result.data or []
    return str(rows[0].get("answer") or "") if rows else ""


# ---------------------------------------------------------------------------
# Títulos
# ---------------------------------------------------------------------------

def get_catalog():
    """Todos os títulos que existem no jogo."""
    result = supabase.table("provas_titulos").select(
        "slug, name, description, origin"
    ).execute()
    return result.data or []


def get_catalog_title(slug):
    result = (
        supabase.table("provas_titulos")
        .select("slug, name, description, origin")
        .eq("slug", str(slug))
        .limit(1)
        .execute()
    )
    rows = result.data or []
    return rows[0] if rows else None


def get_unlocked_titles(user_id):
    """Os títulos que este jogador desbloqueou, com nome e descrição."""
    result = (
        supabase.table("provas_titulos_user")
        .select("slug, unlocked_at, origin")
        .eq("user_id", str(user_id))
        .order("unlocked_at", desc=True)
        .execute()
    )
    rows = result.data or []
    catalogo = {str(t.get("slug")): t for t in get_catalog()}
    saida = []
    for row in rows:
        slug = str(row.get("slug") or "")
        dados = catalogo.get(slug) or {}
        saida.append({
            "slug": slug,
            "name": dados.get("name") or slug,
            "description": dados.get("description") or "",
            "origin": row.get("origin") or dados.get("origin") or "",
            "unlocked_at": row.get("unlocked_at"),
        })
    return saida


def has_title(user_id, slug) -> bool:
    result = (
        supabase.table("provas_titulos_user")
        .select("slug")
        .eq("user_id", str(user_id))
        .eq("slug", str(slug))
        .limit(1)
        .execute()
    )
    return bool(result.data)


def unlock_title(user_id, slug, origin=""):
    """Dá o título ao jogador. Idempotente: não duplica nem reescreve a data."""
    if has_title(user_id, slug):
        return False
    supabase.table("provas_titulos_user").insert({
        "user_id": str(user_id),
        "slug": str(slug),
        "origin": str(origin or conteudo.TITULO_ORIGEM)[:120],
    }).execute()
    return True


def revoke_title(user_id, slug):
    supabase.table("provas_titulos_user").delete().eq(
        "user_id", str(user_id)
    ).eq("slug", str(slug)).execute()
    return True


def equip_title(user_id, slug):
    """Equipa um título — só se ele foi desbloqueado. Valida no servidor."""
    if not has_title(user_id, slug):
        return False
    save_progress(user_id, equipped_title=str(slug))
    return True


def unequip_title(user_id):
    save_progress(user_id, equipped_title=None)
    return True


def get_equipped_title(user_id):
    """O título equipado, com nome — ou None."""
    slug = get_progress(user_id).get("equipped_title")
    if not slug:
        return None
    dados = get_catalog_title(slug) or {}
    return {
        "slug": str(slug),
        "name": dados.get("name") or str(slug),
        "description": dados.get("description") or "",
    }


def get_display_name(user_id, fallback=""):
    """Como os bots chamam a pessoa: o título equipado, se houver.

    É o ponto de integração com a Rem, a Ram e a Echidna — todas leem o nome
    por aqui antes de montar o prompt.
    """
    titulo = get_equipped_title(user_id)
    if titulo and titulo.get("name"):
        return str(titulo["name"])
    return str(fallback or "")


# ---------------------------------------------------------------------------
# Conclusão de tudo
# ---------------------------------------------------------------------------

def grant_final_title(user_id):
    """Entrega o título final — e SÓ depois de conferir as nove etapas.

    A verificação fica aqui, não em quem chama: mesmo que o comando erre, o
    título não sai com o histórico incompleto.
    """
    feitas = [str(s).upper() for s in (get_progress(user_id).get("completed") or [])]
    if not all(stage in feitas for stage in conteudo.STAGE_ORDER):
        return False
    return unlock_title(
        user_id, "desbravador_da_ganancia", conteudo.TITULO_ORIGEM
    )


def all_stages_done(user_id) -> bool:
    feitas = [str(s).upper() for s in (get_progress(user_id).get("completed") or [])]
    return all(stage in feitas for stage in conteudo.STAGE_ORDER)


def stats():
    """Números gerais, para o /provas_admin estatisticas."""
    progresso = supabase.table("provas_progresso").select(
        "user_id, status, current_stage, completed"
    ).execute().data or []
    tentativas = supabase.table("provas_tentativas").select(
        "stage_id, correct"
    ).execute().data or []
    titulos = supabase.table("provas_titulos_user").select(
        "user_id, slug"
    ).execute().data or []
    por_etapa: dict[str, int] = {}
    for row in tentativas:
        chave = str(row.get("stage_id") or "")
        if row.get("correct"):
            por_etapa[chave] = por_etapa.get(chave, 0) + 1
    return {
        "jogadores": len(progresso),
        "concluiram": sum(1 for r in progresso if r.get("status") == STATUS_CONCLUIDO),
        "tentativas": len(tentativas),
        "acertos": sum(1 for r in tentativas if r.get("correct")),
        "titulos": len(titulos),
        "etapas_concluidas": por_etapa,
    }
