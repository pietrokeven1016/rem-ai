"""A interface das Provações no Discord.

Aqui só existe Discord: embeds, botões, select de dicas e o modal de F1. Toda
decisão de jogo vem do `provas_engine` — este módulo não decide se uma
resposta está certa, ele mostra o que o motor disse.

Três regras que valem para toda interação desta interface:

1. **O dono é conferido em cada clique.** Um botão numa mensagem antiga
   continua existindo; sem isso, qualquer pessoa clicaria nele.
2. **A etapa é conferida em cada clique.** Se o jogador já passou da etapa,
   o botão velho não faz mais nada.
3. **A mensagem é editada, não duplicada.** Onde dá, `response.edit_message`
   ou `message.edit` — o canal não vira uma pilha de embeds.
"""
from __future__ import annotations

import asyncio

import discord

import provas_acesso as acesso
import provas_conteudo as conteudo
import provas_engine as motor

COR = 0x6A5ACD  # o roxo frio da Echidna


# ---------------------------------------------------------------------------
# Blocos visuais
# ---------------------------------------------------------------------------

def _limpar(texto, limite: int = 1024) -> str:
    """Corta um campo de embed sem estourar o limite do Discord."""
    valor = str(texto or "")
    if len(valor) <= limite:
        return valor
    return valor[: limite - 1].rstrip() + "…"


def stage_embed(stage_id: str, hints_abertas=()) -> discord.Embed:
    """O embed de uma etapa: enunciado, método escondido e dicas."""
    dados = conteudo.stage(stage_id)
    if not dados:
        return discord.Embed(
            title="Etapa desconhecida", color=COR,
            description="Essa etapa não existe.",
        )
    prova = conteudo.trial_title(dados.get("trial") or "")
    embed = discord.Embed(
        title=f"{prova.split(' — ')[0]} · {dados.get('title')}",
        color=COR,
    )
    embed.description = _limpar(dados.get("puzzle") or "", 3900)
    embed.add_field(
        name="Provação",
        value=_limpar(
            f"{prova}\n_{conteudo.trial_theme(dados.get('trial'))} · "
            f"etapa {dados.get('ordinal')} de 3_", 200),
        inline=False,
    )
    embed.set_footer(text=conteudo.progress_label(stage_id))
    if hints_abertas:
        embed.add_field(
            name="Dicas abertas",
            value=_limpar(
                "\n".join(
                    f"**{n}.** {conteudo.hint(stage_id, n)}"
                    for n in sorted(hints_abertas)
                ), 900),
            inline=False,
        )
    return embed


def _modal_embed() -> discord.Embed:
    embed = discord.Embed(
        title="A primeira previsão",
        description="Qual palavra está escondida nas coordenadas?",
        color=COR,
    )
    embed.set_footer(text="A palavra vai para o arquivo. Escreva com a sua mão.")
    return embed


def _sequence_embed(stage_id: str, clicada: str = "") -> discord.Embed:
    """O mapa da constelação: cinco estrelas, cinco intensidades."""
    embed = discord.Embed(
        title="A Constelação",
        description=(
            "Cinco estrelas. Cinco intensidades. Nenhuma ordem visível.\n\n"
            "```\n"
            "Estrela   Intensidade   Letra\n"
            "   A           3           A\n"
            "   B           5           C\n"
            "   C           1           E\n"
            "   D           4           H\n"
            "   E           2           V\n"
            "```\n"
            "_A posição no desenho não diz nada. A intensidade diz tudo._"
        ),
        color=COR,
    )
    embed.add_field(
        name="Sua sequência",
        value=f"`{clicada or '—'}`",
        inline=False,
    )
    embed.set_footer(text="Aperte os botões na ordem em que devem ser lidas.")
    return embed


def _finish_embed() -> discord.Embed:
    embed = discord.Embed(
        title="Desbravador da Ganância",
        description=conteudo.TITULO_DESCRICAO,
        color=COR,
    )
    embed.add_field(
        name="Origem",
        value=conteudo.TITULO_ORIGEM,
        inline=False,
    )
    embed.set_footer(text="Use /titulos para equipar. O título substitui o seu nome com os bots.")
    return embed


# ---------------------------------------------------------------------------
# Modal de F1
# ---------------------------------------------------------------------------

class ProvacaoModal(discord.ui.Modal):
    """O modal de F1: a palavra escrita pela mão do jogador."""

    def __init__(self, stage_id: str, dono_id: str, on_result=None):
        config = conteudo.modal_config(stage_id)
        super().__init__(
            title=str(config.get("title") or "A primeira previsão")[:45],
            timeout=900,
        )
        self.stage_id = str(stage_id).upper()
        self.dono_id = str(dono_id)
        self.on_result = on_result
        self.resposta = discord.ui.TextInput(
            label=str(config.get("field") or "Sua resposta")[:45],
            placeholder="Digite a palavra",
            max_length=64,
            required=True,
        )
        self.add_item(self.resposta)

    async def on_submit(self, interaction: discord.Interaction):
        # Duas checagens antes de qualquer coisa: é o dono? é a etapa dele?
        if str(interaction.user.id) != self.dono_id:
            await interaction.response.send_message(
                acesso.denied_message(), ephemeral=True
            )
            return
        if not acesso.is_allowed(interaction.user):
            await interaction.response.send_message(
                acesso.denied_message(), ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=False)
        resultado = await asyncio.to_thread(
            motor.submit_modal, self.dono_id, self.stage_id, str(self.resposta.value)
        )

        if resultado.get("kind") == "errado":
            # Errou o modal: reabre o botão para ele tentar de novo.
            await interaction.followup.send(
                resultado.get("text") or "Não é essa a palavra.",
                view=BotaoInserirResposta(self.stage_id, self.dono_id),
                ephemeral=False,
            )
            return

        if resultado.get("kind") == "bloqueado":
            await interaction.followup.send(
                resultado.get("text") or "Isso não está mais disponível.",
                ephemeral=True,
            )
            return

        await interaction.followup.send(
            resultado.get("text") or "Registrado.", ephemeral=False
        )
        if self.on_result:
            await self.on_result(interaction, resultado)


class BotaoInserirResposta(discord.ui.View):
    """O botão que abre o modal de F1 — só o dono e só na etapa dele."""

    def __init__(self, stage_id: str, dono_id: str):
        super().__init__(timeout=1800)
        self.stage_id = str(stage_id).upper()
        self.dono_id = str(dono_id)
        config = conteudo.modal_config(self.stage_id)
        self.inserir.label = str(config.get("button") or "Inserir resposta")[:80]

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        """A trava central: nem o dono errado nem a etapa errada passam."""
        if str(interaction.user.id) != self.dono_id:
            await interaction.response.send_message(
                acesso.denied_message(), ephemeral=True
            )
            return False
        if not acesso.is_allowed(interaction.user):
            await interaction.response.send_message(
                acesso.denied_message(), ephemeral=True
            )
            return False
        etapa_atual = await asyncio.to_thread(motor.current_stage, self.dono_id)
        if etapa_atual != self.stage_id:
            await interaction.response.send_message(
                "Essa etapa já passou. Você está em outra.", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="Inserir resposta", style=discord.ButtonStyle.primary)
    async def inserir(self, interaction: discord.Interaction,
                      button: discord.ui.Button):
        await interaction.response.send_modal(
            ProvacaoModal(self.stage_id, self.dono_id)
        )


# ---------------------------------------------------------------------------
# Sequência da constelação (F2)
# ---------------------------------------------------------------------------

class SequenciaView(discord.ui.View):
    """Os cinco botões A–E da constelação.

    Cada clique vai para o motor; o motor diz se a sequência continua válida,
    se fechou ou se reiniciou. A view só pinta o resultado.
    """

    def __init__(self, stage_id: str, dono_id: str, on_finish=None):
        super().__init__(timeout=3600)
        self.stage_id = str(stage_id).upper()
        self.dono_id = str(dono_id)
        self.on_finish = on_finish
        for letra in conteudo.sequence_of(self.stage_id):
            self.add_item(self._botao(letra))

    def _botao(self, letra: str) -> discord.ui.Button:
        botao = discord.ui.Button(
            label=letra, style=discord.ButtonStyle.secondary, row=0
        )

        async def callback(interaction: discord.Interaction):
            if str(interaction.user.id) != self.dono_id:
                await interaction.response.send_message(
                    acesso.denied_message(), ephemeral=True
                )
                return
            if not acesso.is_allowed(interaction.user):
                await interaction.response.send_message(
                    acesso.denied_message(), ephemeral=True
                )
                return

            await interaction.response.defer()
            resultado = await asyncio.to_thread(
                motor.click, self.dono_id, self.stage_id, letra
            )
            tipo = resultado.get("kind")

            if tipo == "bloqueado":
                await interaction.followup.send(
                    resultado.get("text") or "Essa etapa já passou.",
                    ephemeral=True,
                )
                return

            if tipo == "parcial":
                # Ainda no caminho: atualiza a mensagem com a sequência.
                try:
                    await interaction.message.edit(
                        embed=_sequence_embed(
                            self.stage_id, resultado.get("sequence") or ""
                        ),
                        view=self,
                    )
                except Exception as error:
                    print(f"[PROVAÇÃO] Falha ao atualizar sequência: {type(error).__name__}")
                return

            if tipo == "sequencia_errada":
                try:
                    await interaction.message.edit(
                        embed=_sequence_embed(
                            self.stage_id, resultado.get("sequence") or ""
                        ),
                        view=self,
                    )
                except Exception:
                    pass
                await interaction.followup.send(
                    resultado.get("text") or "Não.", ephemeral=False
                )
                return

            if tipo == "sequencia_certa":
                self.stop()
                try:
                    await interaction.message.edit(
                        embed=_sequence_embed(self.stage_id, resultado.get("sequence") or ""),
                        view=None,
                    )
                except Exception:
                    pass
                await interaction.followup.send(
                    resultado.get("text") or "CHAVE.", ephemeral=False
                )
                if self.on_finish:
                    await self.on_finish(interaction, resultado)

        botao.callback = callback
        return botao

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.dono_id:
            await interaction.response.send_message(
                acesso.denied_message(), ephemeral=True
            )
            return False
        etapa_atual = await asyncio.to_thread(motor.current_stage, self.dono_id)
        if etapa_atual != self.stage_id:
            await interaction.response.send_message(
                "Essa etapa já passou. Você está em outra.", ephemeral=True
            )
            return False
        return True


# ---------------------------------------------------------------------------
# Dicas
# ---------------------------------------------------------------------------

class DicasView(discord.ui.View):
    """Os dois botões de dica da etapa atual."""

    def __init__(self, stage_id: str, dono_id: str):
        super().__init__(timeout=3600)
        self.stage_id = str(stage_id).upper()
        self.dono_id = str(dono_id)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.dono_id:
            await interaction.response.send_message(
                acesso.denied_message(), ephemeral=True
            )
            return False
        if not acesso.is_allowed(interaction.user):
            await interaction.response.send_message(
                acesso.denied_message(), ephemeral=True
            )
            return False
        return True

    async def _pedir(self, interaction: discord.Interaction, numero: int):
        await interaction.response.defer(ephemeral=True)
        resultado = await asyncio.to_thread(
            motor.request_hint, self.dono_id, self.stage_id, numero
        )
        if resultado.get("kind") != "dica":
            await interaction.followup.send(
                "Não há mais nada aqui.", ephemeral=True
            )
            return
        texto = f"{resultado.get('intro')}\n\n**{resultado.get('text')}**"
        await interaction.followup.send(texto[:1900], ephemeral=True)

    @discord.ui.button(label="Dica 1", style=discord.ButtonStyle.secondary, emoji="\U0001F4A1")
    async def dica1(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._pedir(interaction, 1)

    @discord.ui.button(label="Dica 2", style=discord.ButtonStyle.secondary, emoji="\U0001F56F")
    async def dica2(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._pedir(interaction, 2)


# ---------------------------------------------------------------------------
# Views principais
# ---------------------------------------------------------------------------

def views_for(state: dict, dono_id: str, on_finish=None):
    """Monta as views que a etapa atual pede.

    Devolve (view_principal, view_dicas). Nenhuma das duas existe para etapa
    concluída — o que passou, passou.
    """
    etapa = str(state.get("stage") or "")
    if not etapa:
        return None, None

    dicas = DicasView(etapa, dono_id)
    if conteudo.has_sequence(etapa):
        sequencia = str((state.get("interaction") or {}).get("sequence") or "")
        principal = SequenciaView(etapa, dono_id, on_finish=on_finish)
        return principal, dicas
    if conteudo.has_modal(etapa):
        interacao = state.get("interaction") or {}
        if interacao.get("unlocked") and not interacao.get("modal_done"):
            return BotaoInserirResposta(etapa, dono_id), dicas
    return None, dicas


def intro_embed() -> discord.Embed:
    return discord.Embed(
        title="As Provações da Echidna",
        description=(
            "Três provações. Nove etapas. Nenhuma recompensa no meio do "
            "caminho.\n\n"
            "Use `/provacoes` para começar — ou para continuar de onde parou."
        ),
        color=COR,
    )


def finish_embed() -> discord.Embed:
    return _finish_embed()


def modal_embed() -> discord.Embed:
    return _modal_embed()


def sequence_embed(stage_id: str, clicada: str = "") -> discord.Embed:
    return _sequence_embed(stage_id, clicada)
