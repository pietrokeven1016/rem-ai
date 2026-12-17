"""Captura conservadora e recuperação de relatos sociais com atribuição explícita."""
from __future__ import annotations

import re

from character_voice import strip_own_vocative

_QUESTION_ONLY = re.compile(r"^\s*(?:o que|oq|quem|vc conhece|você conhece|conhece)\b", re.I)
_CLAIM_CUES = re.compile(
    r"\b(?:acho que|na minha opini[aã]o|é|e|está|esta|parece|me ajudou|"
    r"me contou|me disse|fez|costuma|sempre|nunca|gosto de|não gosto de|nao gosto de)\b",
    re.I,
)
_SENSITIVE_OR_HIGH_RISK = re.compile(
    r"\b(?:diagn[oó]stico|doen[cç]a|rem[eé]dio|medica[cç][aã]o|depress[aã]o|"
    r"gay|l[eé]sbica|bissexual|transg[eê]nero|religi[aã]o|partido|pol[ií]tica|"
    r"endereco|endereço|cpf|senha|token|conta banc[aá]ria)\b",
    re.I,
)
_HARASSMENT = re.compile(r"\b(?:idiota|imbecil|lixo|verme|desgra[cç]ado|vai tomar no cu|te odeio)\b", re.I)


def capture_mentioned_social_claims(character, source_user_id, source_name, content, mentioned_users, own_memory_module):
    text = str(content or "").strip()
    if not text or _QUESTION_ONLY.search(text) or not _CLAIM_CUES.search(text):
        return 0
    if _SENSITIVE_OR_HIGH_RISK.search(text) or _HARASSMENT.search(text):
        return 0
    if "@everyone" in text.casefold() or "@here" in text.casefold():
        return 0
    saved = 0
    for target in mentioned_users or []:
        target_id = str(getattr(target, "id", "") or "")
        if not target_id or target_id == str(source_user_id) or getattr(target, "bot", False):
            continue
        target_name = str(getattr(target, "display_name", None) or getattr(target, "name", "membro"))[:100]
        kind = "opiniao" if re.search(r"\b(?:acho que|na minha opini[aã]o|gosto|não gosto|nao gosto|parece)\b", text, re.I) else "relato"
        # Substitui IDs de menções por nomes legíveis; a origem continua em colunas próprias.
        claim_text = re.sub(r"<@!?" + re.escape(target_id) + r">", "@" + target_name, text, flags=re.I)
        try:
            if own_memory_module.save_social_claim(
                target_id, str(source_user_id), target_name,
                str(source_name or "membro"), claim_text[:700], kind,
            ):
                saved += 1
        except Exception as error:
            print(f"[SOCIAL] Falha ao salvar relato sobre {target_name}: {type(error).__name__}: {str(error)[:160]}")
    if saved:
        print(f"[SOCIAL] {character.title()}: {saved} relato(s) atribuídos e não verificados.")
    return saved


def build_social_context(character, mentioned_users, own_memory_module):
    targets = [u for u in (mentioned_users or []) if not getattr(u, "bot", False)]
    if not targets:
        return ""
    name = "Rem" if character.casefold() == "rem" else "Ram"
    chunks = []
    for target in targets[:3]:
        target_id = str(target.get("id") if isinstance(target, dict) else getattr(target, "id", ""))
        target_name = str((target.get("name") if isinstance(target, dict) else (getattr(target, "display_name", None) or getattr(target, "name", "membro"))) or "membro")[:100]
        if not target_id:
            continue
        try:
            relation = own_memory_module.get_relationship(target_id)
        except Exception:
            relation = None
        try:
            claims = own_memory_module.get_social_memory_about_user(target_id, limit=4)
        except Exception as error:
            print(f"[SOCIAL] Falha ao consultar relatos sobre {target_name}: {type(error).__name__}")
            claims = []
        interaction_count = int((relation or {}).get("interaction_count") or 0)
        lines = [f"MEMBRO MENCIONADO: {target_name} (ID interno {target_id})."]
        lines.append(f"Interações observadas por {name}: {interaction_count}.")
        if claims:
            lines.append("Relatos humanos sobre esta pessoa — cada item conserva seu próprio status:")
            for claim in claims:
                status = str(claim.get("verification_status") or "nao_verificado").casefold()
                if status in {"confirmado", "verificado", "verified"}:
                    status_label = "confirmado por quem administra o servidor"
                elif status == "desmentido":
                    status_label = "desmentido"
                else:
                    status_label = "não verificado"
                lines.append(
                    f"- {claim.get('source_name') or 'Um membro'} comentou ({claim.get('claim_type') or 'relato'}; {status_label}): "
                    f"{str(claim.get('claim_text') or '')[:280]}"
                )
            lines.append(
                "Atribua sempre a origem ('Fulano comentou que...'). Um relato não verificado não é verdade comprovada. "
                "Um relato CONFIRMADO ainda precisa ser atribuído, mas pode ser tratado como informação segura. "
                "Um relato DESMENTIDO não deve ser repetido como acusação: se for o caso, diga que aquilo foi desmentido. "
                "Não espalhe acusações, não repita conteúdo sensível e não forme julgamento apenas com base em rumores. "
                "Considere também suas próprias interações com essa pessoa. Se discordar do relato, diga isso."
            )
        else:
            lines.append(
                "Não há relatos sociais registrados sobre esta pessoa. Não invente informações. "
                "Use suas próprias interações observadas em conversas com ela; se ainda não a conhece o suficiente, diga isso naturalmente. "
                "Não recuse automaticamente comentar sobre membros do servidor."
            )
        chunks.append("\n".join(lines))
    return f"CONTEXTO SOCIAL ATRIBUÍDO PARA {name.upper()}:\n" + "\n\n".join(chunks)


# ---------------------------------------------------------------------
# Verificação de relatos
# ---------------------------------------------------------------------
# Antes, todo relato ficava permanentemente como "nao_verificado". Agora a
# administração pode confirmar ou desmentir, e o próprio membro que contou
# pode confirmar o que disse.

_VERIFY_ACTIONS = {
    "confirmar": "confirmado",
    "confirmado": "confirmado",
    "desmentir": "desmentido",
    "desmentido": "desmentido",
    "resetar": "nao_verificado",
    "limpar": "nao_verificado",
}


def parse_verification_command(content: str):
    """Interpreta `!verificar_relato <id> confirmar|desmentir|resetar`.

    Devolve (claim_id, status) ou (None, None) se o texto não for o comando.
    """
    match = re.match(
        r"^\s*!verificar_relato\s+(\d+)\s+(\w+)\s*$",
        str(content or ""),
        re.I,
    )
    if not match:
        return None, None
    status = _VERIFY_ACTIONS.get(match.group(2).casefold())
    if not status:
        return None, None
    return int(match.group(1)), status


def verify_claim(memory_module, claim_id: int, status: str, verified_by: str) -> bool:
    """Aplica a verificação usando o módulo de memória da personagem."""
    try:
        memory_module.verify_social_claim(claim_id, status, verified_by)
        return True
    except Exception as error:
        print(f"[SOCIAL] Falha ao verificar relato {claim_id}: {type(error).__name__}: {str(error)[:160]}")
        return False


def auto_confirm_own_claims(character, memory_module, user_id, content) -> int:
    """Quando a própria pessoa reconhece o que contou, o relato é confirmado.

    Só vale para relatos em que ela é a origem. Isso reduz rumor sem depender
    de ninguém digitar comando.
    """
    text = str(content or "").casefold()
    if not re.search(r"\b(?:eu (?:disse|contei|falei|confirmo)|foi isso mesmo|"
                     r"sim, foi eu|pode falar que fui eu)\b", text):
        return 0
    try:
        claims = memory_module.get_social_claims_made_by_user(user_id, limit=5)
    except Exception:
        return 0
    confirmed = 0
    for claim in claims or []:
        if str(claim.get("verification_status") or "nao_verificado") == "nao_verificado":
            if verify_claim(memory_module, claim.get("id"), "confirmado",
                            f"auto:{user_id}"):
                confirmed += 1
    if confirmed:
        print(f"[SOCIAL] {character.title()}: {confirmed} relato(s) confirmado(s) pelo próprio autor.")
    return confirmed
