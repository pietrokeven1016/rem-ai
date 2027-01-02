"""Visual dos comandos (um tema por personagem) e cortes de texto sem quebrar frases."""
from __future__ import annotations

import re

TEMAS = {
    "rem": {"nome": "Rem", "cor": 0x6FA8FF, "icone": "💙", "rodape": "Rem está sempre por perto"},
    "ram": {"nome": "Ram", "cor": 0xE8799F, "icone": "🌸", "rodape": "Ram não vai repetir"},
    "echidna": {"nome": "Echidna", "cor": 0xB9A7E0, "icone": "🦋", "rodape": "Castelo dos Sonhos · o chá está servido"},
    "shaula": {"nome": "Shaula", "cor": 0xE0533D, "icone": "🦂", "rodape": "Torre das Plêiades · volta logo, tá?"},
}

TITULOS = {
    "abracar": "🤗 Abraço", "album": "📸 Álbum do casal", "aniversario": "🎂 Aniversário",
    "apelido": "🏷️ Apelido do casal", "beijar": "💋 Beijo", "cancelar_limpeza": "↩️ Limpeza cancelada",
    "carta": "💌 Carta", "confirmar_limpeza": "🧹 Memória", "limpar_memoria": "🧹 Limpar memória",
    "encontro": "🌙 Encontro", "fofoca": "👀 Fofoca", "namorar": "💞 Pedido de namoro",
    "presente": "🎁 Presente", "primeiras_vezes": "✨ Primeiras vezes", "progresso": "📈 Progresso",
    "ranking": "🏆 Ranking", "ranking_afinidade": "🏆 Ranking de afinidade",
    "reconciliar": "🕊️ Reconciliação", "silencio": "🤫 Silêncio", "status_namoro": "💗 Status do namoro",
    "surpreender": "🎀 Sua surpresa", "surpresa": "🎉 Surpresa", "tempo_juntos": "⏳ Tempo juntos",
    "terminar": "💔 Término", "laboratorio": "🧪 Laboratório", "provacoes": "🗝️ Provações",
    "carta_echidna": "💌 Carta da Echidna", "reler_carta": "📜 Sua última carta",
    "questionar": "❓ Questionamento", "observacoes": "🔎 Observações", "experimento": "⚗️ Perguntas e respostas",
    "nosso_resumo": "📖 Nossa história", "preferencias_casal": "💝 Preferências do casal",
    "parar": "✋ Parar", "rem": "💙 Conversa com a Rem", "ram": "🌸 Conversa com a Ram",
    "ambas": "👭 Conversa com as duas", "sem_mencoes": "🔕 Menções", "aceitar_mencoes": "🔔 Menções",
    "resetar_conversa": "🔄 Conversa reiniciada", "_escolhida": "🔮 Conselho das bruxas",
    "conselho": "🔮 Conselho das bruxas", "conselho_todas": "🔮 Conselho das bruxas",
}

LIMITE_EMBED = 4000


def tema(personagem: str) -> dict:
    return TEMAS.get(str(personagem or "").casefold(), TEMAS["echidna"])


def cortar(texto, limite: int) -> str:
    """Encurta no fim de uma frase ou palavra e marca com reticências."""
    texto = str(texto or "").strip()
    if len(texto) <= limite:
        return texto
    trecho = texto[: max(1, limite - 1)]
    fins = [m.end() for m in re.finditer(r"[.!?…](?=\s)", trecho)]
    if fins and fins[-1] >= limite * 0.6:
        return trecho[: fins[-1]]
    if " " in trecho:
        trecho = trecho.rsplit(" ", 1)[0]
    return trecho.rstrip(" ,;:-—") + "…"


def fechar_frase(texto) -> str:
    """Para falas da IA que pararam no meio: volta até a última frase completa."""
    texto = str(texto or "").strip()
    if not texto or re.search(r"[.!?…~)\"”'’*_\]♪♡❤]$|[^\w\s,;:]$", texto):
        return texto
    fins = [m.end() for m in re.finditer(r"[.!?…]+[\"”*_]*(?=\s)", texto)]
    if fins and fins[-1] >= len(texto) * 0.5:
        return texto[: fins[-1]]
    return texto.rstrip(" ,;:-—") + "…"


def paginas(texto, limite: int = LIMITE_EMBED) -> list[str]:
    """Divide um texto longo em partes, sem perder nada."""
    resto = str(texto or "").strip()
    partes = []
    while len(resto) > limite:
        corte = max(resto.rfind("\n", 0, limite), resto.rfind(" ", 0, limite))
        if corte <= 0:
            corte = limite
        partes.append(resto[:corte].rstrip())
        resto = resto[corte:].lstrip()
    partes.append(resto or "…")
    return partes


def _avatar(interaction):
    usuario = getattr(getattr(interaction, "client", None), "user", None)
    url = getattr(getattr(usuario, "display_avatar", None), "url", None)
    return url if isinstance(url, str) else None


def vestir(embed, personagem: str, interaction=None):
    """Aplica o tema a um embed sem apagar autor ou rodapé já definidos."""
    import discord

    t = tema(personagem)
    if embed.color != discord.Color.orange():  # laranja é usado nos avisos de erro
        embed.color = t["cor"]
    if not embed.author.name:
        embed.set_author(name=f"{t['icone']} {t['nome']}", icon_url=_avatar(interaction))
    if not embed.footer.text:
        embed.set_footer(text=t["rodape"])
    return embed


async def enviar(send, personagem: str, comando: str, texto, *, interaction=None, **kwargs):
    """Envia um texto como embed temático. `send` é followup.send ou response.send_message."""
    import discord

    partes = paginas(texto)
    extras = {k: kwargs.pop(k) for k in ("view", "file", "files") if k in kwargs}
    for indice, parte in enumerate(partes):
        titulo = TITULOS.get(comando) if indice == 0 else None
        embed = vestir(discord.Embed(title=titulo, description=parte), personagem, interaction)
        finais = extras if indice == len(partes) - 1 else {}
        await send(embed=embed, **kwargs, **finais)
