"""Roteamento inteligente de provedores/modelos conforme a dificuldade da tarefa."""
from __future__ import annotations

import os
import re

_COMPLEX_TERMS = (
    "analise", "analisar", "explique", "explicar", "compare", "comparar",
    "historia", "história", "diario", "diário", "lore", "teoria", "conselho",
    "resumo", "resuma", "por que", "porque", "planej", "estrateg",
    "memória", "memoria", "consequencia", "consequência", "echidna", "bruxa",
)

_SIMPLE_GREETINGS = re.compile(
    r"^\s*(?:oi|ol[aá]|hey|opa|eai|e\s+a[ií]|bom\s+dia|boa\s+tarde|boa\s+noite|"
    r"tudo\s+bem|td\s+bem|sim|n[aã]o|ok|okay|blz|beleza|obrigad[oa]|valeu|"
    r"vlw|kk+|h(?:a|e)+h(?:a|e)*|rs+|tchau|at[eé]|[\W_]+)\b[.!?, ]*$",
    re.IGNORECASE,
)


def _parse_order(env_name: str, default: tuple[str, ...]) -> list[str]:
    raw = os.getenv(env_name, "").strip()
    if not raw:
        return list(default)
    valid = {"Gemini", "Groq", "Cloudflare", "OpenRouter", "NVIDIA"}
    alias = {name.casefold(): name for name in valid}
    items = []
    for part in raw.split(","):
        canonical = alias.get(part.strip().casefold())
        if canonical and canonical not in items:
            items.append(canonical)
    return items or list(default)


def classify_task_difficulty(
    system_prompt: str = "",
    user_prompt: str = "",
    feature: str = "conversations",
) -> str:
    """Classifica a tarefa em 'simple', 'normal' ou 'complex'."""
    feat = str(feature or "conversations").strip().casefold()
    prompt = str(user_prompt or "").strip()
    sys_len = len(str(system_prompt or ""))

    if feat in {"stories", "echidna", "memory"}:
        return "complex"
    if len(prompt) <= 45 and _SIMPLE_GREETINGS.match(prompt):
        return "simple"
    folded = prompt.casefold()
    if len(prompt) >= 260 or sys_len >= 4500 or any(term in folded for term in _COMPLEX_TERMS):
        return "complex"
    if len(prompt) <= 35:
        return "simple"
    return "normal"


def provider_order_for(difficulty: str) -> list[str]:
    """Retorna a ordem recomendada de provedores para a dificuldade informada."""
    level = str(difficulty or "normal").strip().casefold()
    if level == "simple":
        return _parse_order("AI_ORDER_SIMPLE", ("Groq", "Cloudflare", "OpenRouter", "NVIDIA", "Gemini"))
    if level == "complex":
        return _parse_order("AI_ORDER_COMPLEX", ("Gemini", "OpenRouter", "Groq", "Cloudflare", "NVIDIA"))
    return _parse_order("AI_ORDER_NORMAL", ("Gemini", "Groq", "Cloudflare", "OpenRouter", "NVIDIA"))
