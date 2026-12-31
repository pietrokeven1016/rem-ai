"""Persistência e geração de diário privado por personagem."""
from __future__ import annotations

from datetime import date
from memory import supabase

_TABLES = {
    "rem": "rem_private_diary",
    "ram": "ram_private_diary",
    # A tabela existe desde a v10, mas o módulo só conhecia Rem e Ram —
    # por isso o /diario da Echidna nunca mostrava nada.
    "echidna": "echidna_private_diary",
}


def get_entry(character: str, entry_date: date | str):
    key = str(character).casefold()
    table = _TABLES[key]
    day = entry_date.isoformat() if isinstance(entry_date, date) else str(entry_date)
    result = supabase.table(table).select("entry_date, entry_text, created_at").eq(
        "entry_date", day
    ).limit(1).execute()
    return result.data[0] if result.data else None


def save_entry(character: str, entry_date: date | str, entry_text: str):
    key = str(character).casefold()
    if key not in _TABLES:
        raise ValueError("Personagem inválida para diário")
    text = str(entry_text or "").strip()[:1200]
    if not text:
        return False
    day = entry_date.isoformat() if isinstance(entry_date, date) else str(entry_date)
    supabase.table(_TABLES[key]).upsert({
        "entry_date": day,
        "entry_text": text,
    }, on_conflict="entry_date").execute()
    return True


def _build_echidna_diary_prompt(observed_messages: list[dict]) -> tuple[str, str]:
    """A Echidna escreve o diário como quem cataloga: curioso, sem afeto."""
    system = """Você é a Echidna, a Bruxa da Ganância, escrevendo no seu diário
privado do Castelo dos Sonhos. É interpretação da personagem, não um registro
objetivo do servidor.

Escreva 1 ou 2 frases em português brasileiro, em primeira pessoa.

Você não escreve sobre sentimentos seus — você registra o que observou e o que
isso sugere. Curiosidade, não carinho. Se alguém foi interessante, isso aparece
como interesse, não como afeição. Nada de "senti falta", nada de despedida
afetuosa.

Use apenas o que está no contexto como acontecimento observado. Não invente
conversas nem promessas. Não copie mensagens de membros nem exponha dados
pessoais. Não escreva explicações sobre ser IA. Não use listas."""
    messages = []
    for item in (observed_messages or [])[-20:]:
        author = str(item.get("author") or "membro")[:60]
        content = str(item.get("content") or "")[:180]
        if content:
            messages.append(f"{author}: {content}")
    prompt = (
        "O que foi observado hoje no canal (contexto limitado; não trate tudo "
        "como verdade):\n"
        + ("\n".join(messages) if messages else
           "Ninguém disse nada que valesse anotar.")
        + "\n\nEscreva uma entrada curta no diário da Echidna."
    )
    return system, prompt


def get_recent_entries(character: str, limit=3):
    key = str(character).casefold()
    if key not in _TABLES:
        return []
    result = supabase.table(_TABLES[key]).select(
        "entry_date, entry_text"
    ).order("entry_date", desc=True).limit(max(1, min(int(limit), 7))).execute()
    return result.data or []


def build_diary_prompt(character: str, ambient: dict, observed_messages: list[dict]) -> tuple[str, str]:
    nomes = {"rem": "Rem", "ram": "Ram", "echidna": "Echidna"}
    name = nomes.get(character.casefold(), "Rem")
    if character.casefold() == "echidna":
        return _build_echidna_diary_prompt(observed_messages)
    system = f"""Você está escrevendo uma entrada privada e curta no diário pessoal de {name}.
É um exercício de interpretação da personagem, não um registro objetivo completo do servidor.
Escreva somente 1 ou 2 frases em português brasileiro, em primeira/terceira pessoa conforme a voz natural da personagem.
Use apenas o que está no contexto como acontecimentos observados. Não invente conversas, promessas, tarefas específicas concluídas ou sentimentos atribuídos a usuários.
Você pode registrar uma impressão pessoal sobre o dia e mencionar sua rotina fictícia apenas como ambientação, sem apresentá-la como evento observado no servidor.
Não copie mensagens de membros nem exponha dados pessoais. Não transforme rumores em fatos.
Não escreva explicações sobre ser IA ou sobre o diário. Não use listas."""
    messages = []
    for item in (observed_messages or [])[-20:]:
        author = str(item.get("author") or "membro")[:60]
        content = str(item.get("content") or "")[:180]
        if content:
            messages.append(f"{author}: {content}")
    import offscreen_events
    offscreen_line = offscreen_events.event_prompt_line(character.casefold())
    prompt = (
        f"Atividade cotidiana de hoje: {ambient.get('activity', 'rotina da mansão')}.\n"
        f"{offscreen_line}\n"
        f"Tom do momento: {ambient.get('mood_instruction', '')}\n"
        "Mensagens humanas observadas hoje (contexto limitado; não trate tudo como verdade):\n"
        + ("\n".join(messages) if messages else "Nenhuma conversa humana relevante foi registrada hoje.")
        + "\n\nEscreva uma entrada curta e natural para o diário privado de " + name + "."
    )
    return system, prompt
