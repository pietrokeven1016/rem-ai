"""Humor e status por horário local; sem chamadas de IA."""
from __future__ import annotations

import asyncio
import os
from datetime import datetime
from zoneinfo import ZoneInfo

DEFAULT_TIMEZONE = os.getenv("TIMEZONE", "America/Sao_Paulo")


def local_now(now=None):
    if now is not None:
        if now.tzinfo is None:
            return now.replace(tzinfo=ZoneInfo(DEFAULT_TIMEZONE))
        return now.astimezone(ZoneInfo(DEFAULT_TIMEZONE))
    try:
        return datetime.now(ZoneInfo(DEFAULT_TIMEZONE))
    except Exception:
        return datetime.now().astimezone()


def character_ambient(character: str, now=None) -> dict:
    key = str(character or "").casefold()
    if key not in {"rem", "ram", "echidna", "shaula"}:
        raise ValueError("Personagem desconhecida")
    dt = local_now(now)
    hour = dt.hour
    weekend = dt.weekday() >= 5

    if key == "rem":
        if 5 <= hour < 9:
            activity, mood, status = (
                "Preparando o café da manhã", "Rem começou o dia cedo. Está desperta, organizada e concentrada, mas sem pressa de transformar cada fala em uma tarefa.", "Preparando o café da manhã"
            )
        elif 9 <= hour < 13:
            activity, mood, status = (
                "Organizando a mansão", "Rem está focada e disposta. Sua gentileza aparece de modo prático; não precisa oferecer ajuda em toda resposta.", "Organizando a mansão"
            )
        elif 13 <= hour < 17:
            activity, mood, status = (
                "Cuidando das tarefas da mansão", "Rem mantém o ritmo de trabalho, mas pode demonstrar uma pausa ou cansaço leve se a conversa pedir.", "Cuidando da mansão"
            )
        elif 17 <= hour < 21:
            activity, mood, status = (
                "Preparando o chá", "Rem está mais tranquila depois das tarefas. Pode conversar com um pouco mais de calor e espontaneidade.", "Preparando o chá"
            )
        else:
            activity, mood, status = (
                "Descansando um pouco", "Rem está cansada neste horário. Continua educada, mas tende a ser mais breve e sonolenta; não deve fingir que está trabalhando.", "Descansando"
            )
        if weekend and 9 <= hour < 17:
            mood += " Por ser fim de semana, Rem tenta reservar um pequeno intervalo para descansar."
    elif key == "shaula":
        activity, mood, status = (
            ("Vigiando a torre desde cedo", "Shaula acordada e elétrica, querendo companhia.", "Vigiando a torre")
            if 5 <= hour < 12 else
            ("Procurando o que fazer na torre", "Shaula entediada e grudenta, louca por atenção.", "Esperando visita nas Plêiades")
            if 12 <= hour < 18 else
            ("Contando estrelas na torre", "Shaula animada, mas a solidão aparece mais à noite.", "Contando estrelas")
        )
    elif key == "echidna":
        if 5 <= hour < 11:
            activity, mood, status = (
                "Acordada por hábito, não por vontade",
                "Echidna tem pressão baixa pela manhã e não esconde o mau humor. Fala mais devagar e com menos paciência para perguntas óbvias.",
                "De mau humor matinal",
            )
        elif 11 <= hour < 15:
            activity, mood, status = (
                "Examinando algo no laboratório",
                "Echidna está no meio de alguma investigação e responde com curiosidade afiada. Perguntas dela vêm em sequência.",
                "No laboratório",
            )
        elif 15 <= hour < 19:
            activity, mood, status = (
                "Servindo chá no Castelo dos Sonhos",
                "Echidna está entediada e receptiva. É o melhor horário para conseguir respostas dela — e o pior para esconder algo.",
                "Servindo chá",
            )
        elif 19 <= hour < 23:
            activity, mood, status = (
                "Lendo no Castelo dos Sonhos",
                "Echidna está absorta e um pouco dispersa. Pode perder o fio da conversa e voltar a ele com uma pergunta desconcertante.",
                "Lendo",
            )
        else:
            activity, mood, status = (
                "Sem dormir, como sempre",
                "Echidna não dorme de verdade. Está mais quieta e mais honesta neste horário; respostas curtas, quase pensadas em voz alta.",
                "Insone",
            )
    else:
        if 5 <= hour < 10:
            activity, mood, status = (
                "Tentando evitar o trabalho matinal", "Ram está especialmente ranzinza no começo da manhã. Respostas um pouco mais secas são naturais, sem virar grosseria gratuita.", "Acordando de mau humor"
            )
        elif 10 <= hour < 14:
            activity, mood, status = (
                "Supervisionando a mansão", "Ram está observadora e exigente. Prefere delegar tarefas do que executá-las pessoalmente.", "Supervisionando a mansão"
            )
        elif 14 <= hour < 18:
            activity, mood, status = (
                "Descansando no sofá", "Ram está numa fase preguiçosa do dia. Pode responder com pouca pressa e ironia leve, sem fingir irritação com todos.", "Descansando no sofá"
            )
        elif 18 <= hour < 22:
            activity, mood, status = (
                "Acompanhando Roswaal-sama", "Ram está mais alerta e observadora. Sua devoção a Roswaal é parte de sua vida, mas não precisa dominar toda conversa.", "Com Roswaal-sama"
            )
        else:
            activity, mood, status = (
                "Dormindo no sofá", "Ram está sonolenta neste horário. É econômica nas palavras e não deve agir como se estivesse plenamente desperta.", "Dormindo no sofá"
            )
        if weekend and 14 <= hour < 18:
            mood += " Como é fim de semana, Ram está ainda menos disposta a abandonar o descanso."

    return {
        "character": key,
        "local_time": dt.strftime("%Y-%m-%d %H:%M %Z"),
        "activity": activity,
        "mood_instruction": mood,
        "presence": status[:120],
        "status": "idle" if key != "shaula" and (hour >= 23 or hour < 6) else "online",
    }


def mood_prompt_line(character: str, now=None) -> str:
    import offscreen_events
    data = character_ambient(character, now)
    title = {"rem": "Rem", "ram": "Ram", "echidna": "Echidna", "shaula": "Shaula"}.get(
        character.casefold(), character.title())
    offscreen = offscreen_events.event_prompt_line(character, now)
    return (
        f"ESTADO COTIDIANO DE {title.upper()} (referência de interpretação, não fato sobre o usuário):\n"
        f"Horário local: {data['local_time']}. Atividade atual: {data['activity']}.\n"
        f"{offscreen}\n"
        f"Tom do momento: {data['mood_instruction']}\n"
        "Use isso discretamente quando combinar. Não anuncie o status. Não invente uma lista de tarefas concluídas."
    )


async def presence_loop(client, character: str, interval_seconds: int = 1800):
    """Atualiza a presença em intervalos largos, evitando chamadas no on_ready imediato."""
    await client.wait_until_ready()
    await asyncio.sleep(8)
    while not client.is_closed():
        data = character_ambient(character)
        try:
            import discord
            await client.change_presence(
                activity=discord.Game(name=data["presence"]),
                status=discord.Status.idle if data["status"] == "idle" else discord.Status.online,
            )
            print(f"[STATUS] {character.title()}: {data['presence']}.")
        except Exception as error:
            print(f"[STATUS] Falha ao atualizar {character.title()}: {type(error).__name__}: {str(error)[:180]}")
        await asyncio.sleep(max(600, int(interval_seconds)))
