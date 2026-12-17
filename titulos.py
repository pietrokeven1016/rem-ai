"""Sistema de títulos — compartilhado por todos os bots.

Um título equipado vale para a Rem, a Ram e a Echidna ao mesmo tempo, porque
ele mora no perfil do jogador (`provas_progresso.equipped_title`), não em cada
personagem. Nenhum bot tem o seu próprio.

O título **substitui o nome** na forma de tratamento. Não muda a conta do
Discord nem o apelido no servidor — muda só como os bots chamam a pessoa.

Se o Supabase não responder, `display_name` devolve o nome de sempre: um
perfil inacessível nunca pode calar um bot.
"""
from __future__ import annotations

import provas_conteudo as conteudo
import provas_memoria as memoria


def list_titles(user_id) -> list[dict]:
    """Os títulos que o jogador desbloqueou, com o de equipado marcado."""
    equipado = memoria.get_equipped_title(user_id)
    slug_equipado = str((equipado or {}).get("slug") or "")
    titulos = memoria.get_unlocked_titles(user_id)
    for titulo in titulos:
        titulo["equipped"] = titulo.get("slug") == slug_equipado
    return titulos


def equipped(user_id):
    return memoria.get_equipped_title(user_id)


def equip(user_id, slug) -> bool:
    """Equipa um título já desbloqueado. A validação é do banco."""
    return memoria.equip_title(user_id, slug)


def unequip(user_id) -> bool:
    return memoria.unequip_title(user_id)


def resolve_slug(texto: str):
    """Aceita o slug, o nome exato ou um pedaço do nome."""
    alvo = str(texto or "").strip().casefold()
    if not alvo:
        return None
    catalogo = memoria.get_catalog()
    for titulo in catalogo:
        if alvo in (str(titulo.get("slug") or "").casefold(),
                    str(titulo.get("name") or "").casefold()):
            return titulo.get("slug")
    for titulo in catalogo:
        if alvo in str(titulo.get("name") or "").casefold():
            return titulo.get("slug")
    return None


def display_name(user_id, fallback="") -> str:
    """Como os bots devem chamar a pessoa: o título, ou o nome de sempre.

    Este é o único ponto que os três bots precisam chamar. Ele nunca levanta:
    qualquer falha de banco devolve o `fallback`.
    """
    try:
        titulo = memoria.get_equipped_title(user_id)
    except Exception as error:
        print(f"[TÍTULOS] Falha ao ler título de {user_id}: {type(error).__name__}")
        return str(fallback or "")
    if titulo and titulo.get("name"):
        return str(titulo["name"])
    return str(fallback or "")


def has_equipped(user_id) -> bool:
    try:
        return bool(memoria.get_progress(user_id).get("equipped_title"))
    except Exception:
        return False


def summary_text(user_id, nome: str = "") -> str:
    """O texto do /titulos: lista, equipado e como equipar."""
    titulos = list_titles(user_id)
    linhas = [f"**Títulos de {nome or 'você'}**", ""]
    if not titulos:
        linhas.append(
            "Nenhum ainda. As Provações da Echidna dão o primeiro — "
            "`/provacoes`."
        )
        return "\n".join(linhas)

    for titulo in titulos:
        marca = " \u2b50 **equipado**" if titulo.get("equipped") else ""
        linhas.append(f"**{titulo.get('name')}**{marca}")
        if titulo.get("description"):
            linhas.append(f"_{titulo['description'][:300]}_")
        if titulo.get("origin"):
            linhas.append(f"Origem: {titulo['origin']}")
        linhas.append("")

    if not any(t.get("equipped") for t in titulos):
        linhas.append("Nenhum título equipado. Use `/titulos equipar`.")
    else:
        linhas.append("Use `/titulos desequipar` para voltar ao seu nome.")
    return "\n".join(linhas)[:1900]


def detail_text(slug: str) -> str:
    """Os detalhes de um título."""
    dados = memoria.get_catalog_title(slug)
    if not dados:
        return "Esse título não existe."
    linhas = [
        f"**{dados.get('name')}**",
        "",
        str(dados.get("description") or ""),
        "",
        f"Origem: {dados.get('origin') or '—'}",
    ]
    return "\n".join(linhas)[:1900]


def final_title_slug() -> str:
    return "desbravador_da_ganancia"


def final_title_name() -> str:
    return conteudo.TITULO_FINAL
