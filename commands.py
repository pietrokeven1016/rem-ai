"""Comandos administrativos e de consulta pessoal, fora do núcleo dos bots."""
from __future__ import annotations

import ui

import os
import re
import discord


def _target_user_id(message, argument: str = ""):
    mentions = list(getattr(message, "mentions", []) or [])
    for member in mentions:
        if not getattr(member, "bot", False):
            return str(member.id), str(getattr(member, "display_name", member.name))
    match = re.search(r"\b(\d{15,22})\b", argument or "")
    if match:
        return match.group(1), match.group(1)
    return str(message.author.id), str(message.author.display_name)


# Somente estes IDs podem usar os comandos administrativos.
# Configurado por variável de ambiente ADMIN_USER_IDS (IDs separados por vírgula).
# Se a variável não estiver definida, cai no proprietário original do projeto,
# para que um deploy sem a variável não fique sem administrador.
_OWNER_FALLBACK_ID = "928304614594449459"


def _parse_admin_ids(raw: str | None) -> frozenset[str]:
    return frozenset(
        piece.strip()
        for piece in str(raw or "").replace(";", ",").split(",")
        if piece.strip().isdigit()
    )


ADMIN_USER_IDS = _parse_admin_ids(os.getenv("ADMIN_USER_IDS")) or frozenset({_OWNER_FALLBACK_ID})

# Mantido por compatibilidade com o código e os testes que já usavam este nome:
# é o primeiro ID configurado (o proprietário).
RELATIONSHIP_ADMIN_ID = next(iter(sorted(ADMIN_USER_IDS)))


def is_admin_user(user) -> bool:
    """True se o autor/usuário do Discord está na lista de administradores."""
    return str(getattr(user, "id", "")) in ADMIN_USER_IDS


_RELATIONSHIP_FIELDS = {
    "confianca": ("trust_score", "trust_delta", "Confiança"),
    "confiança": ("trust_score", "trust_delta", "Confiança"),
    "afinidade": ("affinity_score", "affinity_delta", "Afinidade"),
    "respeito": ("respect_score", "respect_delta", "Respeito"),
    "intimidade": ("intimacy_score", "intimacy_delta", "Intimidade"),
    "irritacao": ("irritation_score", "irritation_delta", "Irritação"),
    "irritação": ("irritation_score", "irritation_delta", "Irritação"),
    "admiracao": ("admiration_score", "admiration_delta", "Admiração"),
    "admiração": ("admiration_score", "admiration_delta", "Admiração"),
}


async def _handle_relationship_adjustment(message, content, rem_memory, ram_memory):
    """Aplica um delta em uma relação, com autorização estrita por ID."""
    if not re.match(r"^!admin_relacoes\s+ajustar(?:\s|$)", content, re.IGNORECASE):
        return False

    if not is_admin_user(message.author):
        await message.reply(
            "Você não tem permissão para alterar relacionamentos. Este comando é exclusivo do proprietário.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        print(f"[ADMIN RELAÇÕES] Tentativa não autorizada por {getattr(message.author, 'id', 'desconhecido')}.")
        return True

    pattern = re.compile(
        r"^!admin_relacoes\s+ajustar\s+(<@!?\d{15,22}>|\d{15,22}|eu|self)\s+"
        r"(rem|ram)\s+(confianca|confiança|afinidade|respeito|intimidade|"
        r"irritacao|irritação|admiracao|admiração)\s+([+-]\d{1,3})$",
        re.IGNORECASE,
    )
    match = pattern.fullmatch(content)
    if not match:
        await message.reply(
            "Uso: `!admin_relacoes ajustar @membro rem confianca +20`\n"
            "Personagem: `rem` ou `ram`. Atributos: `confianca`, `afinidade`, `respeito`, "
            "`intimidade`, `irritacao` ou `admiracao`. "
            "Use um valor com sinal, como `+15` ou `-10`. Também pode usar `eu` no lugar do membro.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        return True

    target_token, character, metric, delta_text = match.groups()
    if target_token.casefold() in {"eu", "self"}:
        target_id = str(message.author.id)
        target_name = str(getattr(message.author, "display_name", "Você"))
    else:
        mention_match = re.fullmatch(r"<@!?(\d{15,22})>", target_token)
        target_id = mention_match.group(1) if mention_match else target_token
        mentioned_member = next(
            (member for member in (getattr(message, "mentions", []) or [])
             if str(getattr(member, "id", "")) == target_id),
            None,
        )
        target_name = str(
            getattr(mentioned_member, "display_name", target_id)
        )

    delta = int(delta_text)
    if delta == 0:
        await message.reply("O ajuste precisa ser diferente de zero.", mention_author=False)
        return True

    field, delta_field, label = _RELATIONSHIP_FIELDS[metric.casefold()]
    memory_module = rem_memory if character.casefold() == "rem" else ram_memory
    try:
        current = await __import__("asyncio").to_thread(memory_module.get_relationship, target_id)
        before = int(current.get(field, 50 if field != "irritation_score" else 0))
        # O armazenamento central aplica o limite de 0 a 100 e persiste no Supabase.
        updated = await __import__("asyncio").to_thread(
            memory_module.update_relationship,
            target_id,
            **{delta_field: delta},
        )
        after = int(updated.get(field, before))
        await message.reply(
            f"**Relacionamento atualizado**\n"
            f"Personagem: **{character.title()}**\n"
            f"Membro: **{discord.utils.escape_markdown(target_name)}** (`{target_id}`)\n"
            f"{label}: `{before}` → `{after}` ({after - before:+d})",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        print(
            f"[ADMIN RELAÇÕES] {message.author.id} ajustou {character}/{target_id}: "
            f"{field} {before}->{after}."
        )
    except Exception as error:
        print(f"[ADMIN RELAÇÕES] Falha ao ajustar: {type(error).__name__}: {str(error)[:200]}")
        await message.reply(
            "Não consegui salvar o ajuste no banco de dados. Verifique a conexão com o Supabase e tente novamente.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
    return True


async def handle_admin_relations_command(message, rem_memory, ram_memory):
    """Consulta (e, para administradores, ajuste) dos relacionamentos.

    A consulta é restrita aos administradores configurados em ADMIN_USER_IDS:
    ela expõe confiança, afinidade e irritação de outra pessoa, que são dados
    privados e não devem ficar legíveis por qualquer membro do servidor.
    """
    content = str(message.content or "").strip()
    if not content.lower().startswith("!admin_relacoes"):
        return False
    if not is_admin_user(message.author):
        await message.reply(
            "Você não tem permissão para usar este comando. Ele é exclusivo da administração do servidor.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        print(f"[RELACOES] Consulta negada para {getattr(message.author, 'id', 'desconhecido')}.")
        return True
    if await _handle_relationship_adjustment(message, content, rem_memory, ram_memory):
        return True
    argument = content[len("!admin_relacoes"):].strip()
    target_id, target_name = _target_user_id(message, argument)
    try:
        rem = await __import__("asyncio").to_thread(rem_memory.get_relationship, target_id)
        ram = await __import__("asyncio").to_thread(ram_memory.get_relationship, target_id)
        def fmt(label, row):
            return (
                f"**{label}**\n"
                f"Confiança: `{row.get('trust_score', 50)}` · "
                f"Afinidade: `{row.get('affinity_score', 50)}` · "
                f"Respeito: `{row.get('respect_score', 50)}` · "
                f"Intimidade: `{row.get('intimacy_score', 20)}` · "
                f"Irritação: `{row.get('irritation_score', 0)}` · "
                f"Admiração: `{row.get('admiration_score', 0)}`\n"
                f"Interações: `{row.get('interaction_count', 0)}` · "
                f"Nome salvo: `{ui.cortar(row.get('display_name') or target_name, 60)}`"
            )
        text = f"**Relacionamentos de {discord.utils.escape_markdown(target_name)}** (`{target_id}`)\n\n{fmt('Rem', rem)}\n\n{fmt('Ram', ram)}"
        try:
            await message.author.send(text[:1900])
            await message.reply(
                "Enviei os relacionamentos por mensagem direta para proteger os dados dos membros.",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        except discord.Forbidden:
            await message.reply(
                "Não consegui enviar os dados por mensagem direta. Ative as DMs deste servidor e tente novamente; não vou exibir pontuações de relacionamento no canal público.",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        print(f"[RELACOES] Consulta realizada por {message.author.id}: alvo={target_id}.")
    except Exception as error:
        print("[ADMIN] Falha ao consultar relações:", type(error).__name__, str(error)[:200])
        await message.reply("Não consegui consultar os relacionamentos agora.", mention_author=False, allowed_mentions=discord.AllowedMentions.none())
    return True


async def handle_my_promises_command(message, character: str, promise_module):
    key = str(character or "rem").casefold()
    expected_command = "!ram_minhas_promessas" if key == "ram" else "!minhas_promessas"
    if str(message.content or "").strip().lower() != expected_command:
        return False
    try:
        rows = await __import__("asyncio").to_thread(
            promise_module.list_user_promises, character, message.author.id, 8
        )
        if not rows:
            text = "Não há promessas pendentes registradas para você."
        else:
            lines = []
            for row in rows:
                due = str(row.get("due_at") or "sem prazo")[:16].replace("T", " ")
                lines.append(f"• {ui.cortar(row.get('promise_text') or '', 170)} (prazo: {due}; estado: {row.get('status')})")
            text = "**Promessas que ainda acompanho:**\n" + "\n".join(lines)
        await message.reply(text[:1800], mention_author=False, allowed_mentions=discord.AllowedMentions.none())
    except Exception as error:
        print(f"[PROMESSA] Falha ao listar promessas de {character}: {type(error).__name__}: {str(error)[:160]}")
        await message.reply("Não consegui consultar suas promessas agora.", mention_author=False, allowed_mentions=discord.AllowedMentions.none())
    return True


async def handle_admin_memory_panel(message, memory_module):
    """Abre o painel privado de memórias, restrito ao proprietário."""
    content = str(getattr(message, "content", "") or "").strip()
    if content.casefold() != "/painel":
        return False

    if not is_admin_user(getattr(message, "author", None)):
        await message.reply(
            "Você não tem permissão para abrir o painel administrativo.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        print(f"[ADMIN MEMÓRIAS] Tentativa não autorizada por {getattr(message.author, 'id', 'desconhecido')}.")
        return True

    try:
        from admin_memory_panel import send_admin_memory_panel
        await send_admin_memory_panel(message, memory_module)
        print(f"[ADMIN MEMÓRIAS] Painel aberto por {message.author.id}.")
    except Exception as error:
        print(f"[ADMIN MEMÓRIAS] Falha ao abrir painel: {type(error).__name__}: {str(error)[:250]}")
        await message.reply(
            "Não consegui abrir o painel. Verifique se a versão instalada do discord.py é 2.7.1 e tente novamente.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
    return True


async def handle_verify_social_command(message, memory_module):
    """`!verificar_relato` — lista relatos ou confirma/desmente um deles.

    Restrito à administração: verificar um relato muda o que a personagem
    trata como informação segura sobre outra pessoa.
    """
    content = str(getattr(message, "content", "") or "").strip()
    if not content.casefold().startswith("!verificar_relato"):
        return False

    if not is_admin_user(getattr(message, "author", None)):
        await message.reply(
            "Você não tem permissão para usar este comando. Ele é exclusivo da administração do servidor.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        print(f"[RELATOS] Tentativa não autorizada por {getattr(message.author, 'id', 'desconhecido')}.")
        return True

    from social_memory import parse_verification_command, verify_claim

    claim_id, status = parse_verification_command(content)
    if claim_id is None:
        # Sem id: lista os relatos recentes com o id de cada um.
        try:
            rows = memory_module.get_recent_social_claims(limit=10)
        except Exception as error:
            print(f"[RELATOS] Falha ao listar: {type(error).__name__}: {str(error)[:200]}")
            await message.reply("Não consegui consultar os relatos agora.", mention_author=False,
                                allowed_mentions=discord.AllowedMentions.none())
            return True
        if not rows:
            await message.reply("Não há relatos registrados.", mention_author=False,
                                allowed_mentions=discord.AllowedMentions.none())
            return True
        lines = ["**Relatos recentes** (id · status · quem contou sobre quem):"]
        for row in rows:
            status_label = {
                "confirmado": "✅ confirmado",
                "desmentido": "❌ desmentido",
            }.get(str(row.get("verification_status") or "").casefold(), "❔ não verificado")
            lines.append(
                f"`{row.get('id')}` · {status_label} · "
                f"{row.get('source_name') or '?'} → {row.get('subject_name') or '?'}: "
                f"{ui.cortar(row.get('claim_text') or '', 120)}"
            )
        lines.append("\nUse `!verificar_relato <id> confirmar` ou `... desmentir`.")
        await message.reply("\n".join(lines)[:1900], mention_author=False,
                            allowed_mentions=discord.AllowedMentions.none())
        return True

    author = getattr(message, "author", None)
    ok = verify_claim(memory_module, claim_id, status, f"admin:{getattr(author, 'id', '')}")
    if ok:
        label = {"confirmado": "confirmado", "desmentido": "desmentido"}.get(status, "marcado como não verificado")
        await message.reply(f"Relato `{claim_id}` {label}.", mention_author=False,
                            allowed_mentions=discord.AllowedMentions.none())
        print(f"[RELATOS] {claim_id} -> {status} por {getattr(author, 'id', '')}.")
    else:
        await message.reply(f"Não consegui atualizar o relato `{claim_id}`.", mention_author=False,
                            allowed_mentions=discord.AllowedMentions.none())
    return True


async def handle_profile_command(message, memory_module, character="rem"):
    """`!perfil @membro` — mostra o que a personagem lembra daquela pessoa.

    Só administração. É o painel de observabilidade: relacionamento, marcas
    emocionais, assuntos em aberto e consequências duradouras em um só lugar.
    """
    content = str(getattr(message, "content", "") or "").strip()
    if not content.casefold().startswith("!perfil"):
        return False

    if not is_admin_user(getattr(message, "author", None)):
        await message.reply(
            "Você não tem permissão para usar este comando.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        return True

    target = None
    for mention in getattr(message, "mentions", None) or []:
        if not getattr(mention, "bot", False):
            target = mention
            break
    if target is None:
        await message.reply(
            "Marque a pessoa: `!perfil @membro`.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        return True

    user_id = str(target.id)
    name = getattr(target, "display_name", None) or getattr(target, "name", "membro")
    label = "Rem" if str(character).casefold() == "rem" else "Ram"

    def _safe(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as error:
            print(f"[PERFIL] Falha em {getattr(fn, '__name__', fn)}: {type(error).__name__}")
            return None

    relationship = _safe(memory_module.get_relationship, user_id) or {}
    memories = _safe(memory_module.get_emotional_memories_layered, character, user_id) or []
    threads = _safe(memory_module.get_open_threads, character, user_id, 5) or []
    consequences = _safe(memory_module.get_lasting_consequences, character, user_id, 5) or []
    user_memory = _safe(memory_module.get_user_memory, user_id) or ""

    trust = int(relationship.get("trust_score") or 50)
    affinity = int(relationship.get("affinity_score") or 50)
    irritation = int(relationship.get("irritation_score") or 0)
    count = int(relationship.get("interaction_count") or 0)

    lines = [
        f"**Perfil de {name} — o que {label} lembra**",
        f"Confiança {trust} · Afinidade {affinity} · Irritação {irritation} · "
        f"{count} interação(ões)",
    ]
    if user_memory:
        lines.append(f"\n**Memória pessoal:** {ui.cortar(user_memory, 300)}")

    if memories:
        lines.append("\n**Marcas emocionais:**")
        for row in memories[:5]:
            when = str(row.get("created_at") or "")[:10]
            lines.append(f"- {when} · {row.get('kind')} ({row.get('intensity')}): "
                         f"{ui.cortar(row.get('summary') or '', 120)}")

    if consequences:
        lines.append("\n**Consequências duradouras:**")
        for row in consequences[:5]:
            lines.append(f"- {ui.cortar(row.get('consequence') or '', 150)}")

    if threads:
        lines.append("\n**Assuntos em andamento:**")
        for row in threads[:5]:
            lines.append(f"- {ui.cortar(row.get('topic') or '', 140)}")

    if not (user_memory or memories or consequences or threads):
        lines.append("\n_Nada registrado sobre esta pessoa ainda._")

    await message.reply("\n".join(lines)[:1900], mention_author=False,
                        allowed_mentions=discord.AllowedMentions.none())
    return True
