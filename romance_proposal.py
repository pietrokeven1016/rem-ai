"""Pedido de namoro feito pela personagem, com botões Aceitar / Agora não.

As regras (quando pedir e a chance) ficam em `romance.draw_proposal`; aqui é só
a parte do Discord. Nada aqui pode derrubar a conversa.
"""
import asyncio

import discord

import romance

TIMEOUT_SECONDS = 3600

# fala do pedido, reação ao "sim", reação ao "agora não"
LINES = {
    "rem": (
        "{n}... Rem pensou muito antes de dizer isso. Você quer namorar com Rem?",
        "{n}! Rem está tão feliz... Por favor, fique ao lado dela.",
        "Rem entende, {n}. Quando quiser, use o /namorar. Ela vai estar aqui.",
    ),
    "ram": (
        "{n}. Ram vai perguntar uma vez só: quer namorar com ela?",
        "Ótimo, {n}. Você teve o bom senso de aceitar. Ram está... satisfeita.",
        "Hmpf. Azar o seu, {n}. Se mudar de ideia, peça você com o /namorar.",
    ),
    "echidna": (
        "{n}, cheguei a uma hipótese que só você pode testar. Quer namorar comigo?",
        "Fascinante. Então o experimento começa agora, {n}. E pretendo ser muito atenta.",
        "Uma resposta também é um dado, {n}. Se mudar de ideia, o /namorar continua aí.",
    ),
    "shaula": (
        "{n}! Eu não aguento mais esperar! Quer ser meu Mestre e namorar comigo?!",
        "AHHH! Sério?! Agora não tem devolução, {n}! Você é meu Mestre!",
        "Ahh, que maldade, {n}... Tá bom. Se mudar de ideia, pede você com o /namorar!",
    ),
}


class ProposalView(discord.ui.View):
    def __init__(self, character, user_id, user_name, store, channel_id):
        super().__init__(timeout=TIMEOUT_SECONDS)
        self.character = character
        self.user_id = str(user_id)
        self.user_name = user_name
        self.store = store
        self.channel_id = str(channel_id)
        self.answered = False
        self.message = None

    async def interaction_check(self, interaction):
        if str(interaction.user.id) == self.user_id:
            return True
        await interaction.response.send_message("Esse pedido não é para você.", ephemeral=True)
        return False

    async def answer(self, interaction, accept: bool):
        if self.answered:
            await interaction.response.defer()
            return
        self.answered = True
        self.stop()
        try:
            await interaction.response.edit_message(view=None)
            _, yes, no = LINES[self.character]
            if accept:
                relationship = await asyncio.to_thread(self.store.get_relationship, self.user_id)
                text, accepted = await asyncio.to_thread(
                    romance.request_dating, self.character, self.user_id,
                    self.user_name, relationship)
                # Se algo mudou desde o pedido, vale a resposta das regras.
                if accepted:
                    text = yes.format(n=self.user_name)
            else:
                text = no.format(n=self.user_name)
            await interaction.followup.send(
                text, allowed_mentions=discord.AllowedMentions.none())
            await asyncio.to_thread(self.store.save_message, self.user_id, "assistant",
                                    text, self.channel_id)
        except Exception as error:
            print(f"[ROMANCE] Resposta ao pedido ({self.character}): {type(error).__name__}")
            try:
                await interaction.followup.send(
                    "Algo deu errado aqui. Use o /namorar para tentar de novo.")
            except Exception:
                pass

    @discord.ui.button(label="Aceitar", style=discord.ButtonStyle.success, emoji="\U0001F496")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.answer(interaction, True)

    @discord.ui.button(label="Agora não", style=discord.ButtonStyle.secondary)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.answer(interaction, False)

    async def on_timeout(self):
        if self.message is not None:
            try:
                await self.message.edit(view=None)
            except Exception:
                pass


async def offer(message, character, store) -> bool:
    """Depois de responder, sorteia e envia o pedido. Devolve se enviou."""
    user_id = str(message.author.id)
    name = str(message.author.display_name)
    drawn = False
    try:
        relationship = await asyncio.to_thread(store.get_relationship, user_id)
        drawn = await asyncio.to_thread(
            romance.draw_proposal, character, user_id, name, relationship)
        if not drawn:
            return False
        text = LINES[character][0].format(n=name)
        view = ProposalView(character, user_id, name, store, message.channel.id)
        view.message = await message.channel.send(
            f"<@{user_id}> {text}", view=view,
            allowed_mentions=discord.AllowedMentions(
                users=[message.author], roles=False, everyone=False))
    except Exception as error:
        print(f"[ROMANCE] Pedido de {character} falhou: {type(error).__name__}")
        if drawn:
            try:
                await asyncio.to_thread(romance.cancel_proposal_draw, character, user_id)
            except Exception:
                pass
        return False
    try:
        await asyncio.to_thread(store.save_message, user_id, "assistant", text,
                                str(message.channel.id))
    except Exception as error:
        print(f"[ROMANCE] Pedido sem histórico ({character}): {type(error).__name__}")
    return True
