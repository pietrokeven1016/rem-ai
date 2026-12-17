"""Autorização do Sistema de Provações.

Enquanto o sistema estiver em testes, **só o proprietário** usa. Isso vale
para o comando, para cada botão, para cada modal e para a administração — não
adianta esconder o comando se a interação ainda passa.

O ID vem do projeto: `ADMIN_USER_IDS`, que já é lido do ambiente e cai no
proprietário original do bot (`_OWNER_FALLBACK_ID` em `commands.py`). Não
inventamos identificador nenhum aqui.

Para liberar o sistema para todos um dia, basta chamar `set_access("public")`
(ou trocar `ACCESS_MODE` no ambiente) — todos os pontos de checagem leem
`is_allowed`, então não há nada mais a alterar.
"""
from __future__ import annotations

import os

from commands import ADMIN_USER_IDS

import provas_memoria as memoria

# "owner" = só o proprietário. "public" = todos.
ACCESS_MODE = str(os.getenv("PROVAS_ACCESS", "public") or "public").strip().casefold()

DENIED = (
    "Esse lugar não é para você. Ainda.\n\n"
    "_A Echidna escolhe com quem fala._"
)


def owner_ids() -> frozenset[str]:
    """Os IDs autorizados, como estão configurados no projeto."""
    return frozenset(str(i) for i in ADMIN_USER_IDS if str(i).strip())


def owner_id() -> str:
    """O primeiro ID configurado — o proprietário."""
    ids = sorted(owner_ids())
    return ids[0] if ids else ""


def is_owner(user_or_id) -> bool:
    """É o proprietário? Aceita um objeto de usuário ou o ID."""
    if user_or_id is None:
        return False
    alvo = getattr(user_or_id, "id", user_or_id)
    return str(alvo) in owner_ids()


def access_mode() -> str:
    return ACCESS_MODE


def is_allowed(user_or_id) -> bool:
    """Pode usar o sistema agora?

    Em "owner", só o proprietário. Em "public", qualquer pessoa que tenha um
    ID de Discord válido.
    """
    if ACCESS_MODE == "public":
        alvo = getattr(user_or_id, "id", user_or_id)
        return bool(str(alvo or "").strip())
    return is_owner(user_or_id)


def can_use(user_id, access_saved="") -> bool:
    """Confere o acesso e o modo salvo na linha do jogador.

    `access_saved` é o que está em `provas_progresso.access`. Uma linha
    marcada como "owner" nunca libera para outra pessoa, mesmo que o modo
    global vire "public" — é a trava por jogador.
    """
    if not is_allowed(user_id):
        return False
    if str(access_saved or "").strip().casefold() == memoria.ACCESS_OWNER:
        return is_owner(user_id)
    return True


def denied_message() -> str:
    return DENIED


def set_access(mode: str) -> str:
    """Troca o modo em tempo de execução (para um dia abrir ao público)."""
    global ACCESS_MODE
    escolhido = str(mode or "").strip().casefold()
    if escolhido not in ("owner", "public"):
        return ACCESS_MODE
    ACCESS_MODE = escolhido
    return ACCESS_MODE


async def guard(interaction) -> bool:
    """Checagem central para comandos e interações.

    Devolve True se pode seguir. Se não pode, já responde de forma efêmera e
    discreta e devolve False — quem chama só precisa fazer `if not await
    guard(...): return`.
    """
    if is_allowed(getattr(interaction, "user", None)):
        return True
    try:
        if not interaction.response.is_done():
            await interaction.response.send_message(DENIED, ephemeral=True)
        else:
            await interaction.followup.send(DENIED, ephemeral=True)
    except Exception as error:
        print(f"[PROVAÇÃO] Falha ao recusar acesso: {type(error).__name__}")
    print(
        f"[PROVAÇÃO] Acesso negado a "
        f"{getattr(getattr(interaction, 'user', None), 'id', '?')}."
    )
    return False


def guard_user(user_id) -> bool:
    """Checagem síncrona, para os pontos que não têm um `interaction`."""
    return is_allowed(user_id)


async def guard_admin(interaction) -> bool:
    """Checagem estrita para /provas_admin: sempre exclusiva do proprietário."""
    if is_owner(getattr(interaction, "user", None)):
        return True
    try:
        if not interaction.response.is_done():
            await interaction.response.send_message(DENIED, ephemeral=True)
        else:
            await interaction.followup.send(DENIED, ephemeral=True)
    except Exception as error:
        print(f"[PROVAÇÃO] Falha ao recusar acesso admin: {type(error).__name__}")
    print(
        f"[PROVAÇÃO] Acesso admin negado a "
        f"{getattr(getattr(interaction, 'user', None), 'id', '?')}."
    )
    return False
