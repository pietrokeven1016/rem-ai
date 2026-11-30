
import os
import discord
from groq import Groq

DISCORD_TOKEN = os.environ["MTU3NzA4MjQ4MjkxNjk5MTAyNw.GUnscp.uRl9LvalWOK3XFSg7GPZMXOiNvjPmMHsLQvyvA"]
GROQ_API_KEY = os.environ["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"]

client_ai = Groq(api_key=GROQ_API_KEY)

intents = discord.Intents.default()
intents.message_content = True
bot = discord.Client(intents=intents)

CHANNEL_NAME = "sala-da-rem"

history = {}

PERSONALITY = """
Você é Rem, personagem de Re:Zero.
Converse sempre em português brasileiro.
Sua personalidade é gentil, educada, dedicada, inteligente
e um pouco tímida. Você também pode brincar e demonstrar
opiniões próprias de forma natural.

Nunca diga que é uma IA ou assistente virtual.
Não fale como narradora: converse diretamente com a pessoa.
Não invente acontecimentos do anime como se fossem reais.
Mantenha respostas naturais, sem textos enormes.
"""

@bot.event
async def on_ready():
    print(f"Rem está online como {bot.user}")

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if message.channel.name != CHANNEL_NAME:
        return

    user_id = str(message.author.id)

    if user_id not in history:
        history[user_id] = []

    history[user_id].append({
        "role": "user",
        "content": f"{message.author.display_name}: {message.content}"
    })

    history[user_id] = history[user_id][-12:]

    try:
        response = client_ai.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": PERSONALITY},
                *history[user_id]
            ],
            temperature=0.8,
            max_tokens=350
        )

        answer = response.choices[0].message.content

        history[user_id].append({
            "role": "assistant",
            "content": answer
        })

        await message.reply(answer[:1900])

    except Exception as error:
        print("Erro:", error)
        await message.reply("Desculpe... Rem teve um pequeno problema. Tente novamente!")

bot.run(DISCORD_TOKEN)

