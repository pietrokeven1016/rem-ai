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
import provas_mapa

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


def _sequence_embed(stage_id: str, clicada: str = "", hints_abertas=()) -> discord.Embed:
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
    embed.set_image(url="attachment://constelacao.png")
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
        elif resultado.get("kind") == "modal_certo":
            await send_stage_prompt(interaction.followup.send, self.dono_id)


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
                else:
                    await send_stage_prompt(interaction.followup.send, self.dono_id)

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


def build_stage_payload(state: dict, dono_id: str, on_finish=None):
    """Monta (embed, file, view_principal, view_dicas) para a etapa atual."""
    etapa = str(state.get("stage") or "")
    if not etapa:
        return None, None, None, None

    hints = state.get("hints") or ()
    interacao = state.get("interaction") or {}
    if conteudo.has_sequence(etapa):
        sequencia = str(interacao.get("sequence") or "")
        embed = _sequence_embed(etapa, sequencia, hints)
        arquivo = discord.File(provas_mapa.constellation_buffer(), filename="constelacao.png")
    else:
        embed = stage_embed(etapa, hints)
        arquivo = None

    principal, dicas = views_for(state, dono_id, on_finish=on_finish)
    return embed, arquivo, principal, dicas


async def send_stage_prompt(send_fn, dono_id: str, intro_text: str = "") -> None:
    """Envia a etapa atual (ou o card de conclusão) usando `send_fn`."""
    estado = await asyncio.to_thread(motor.state, str(dono_id))
    texto = str(intro_text or "")[:1900]

    if estado.get("kind") == "concluido":
        await send_fn(content=texto or None, embed=_finish_embed())
        return

    embed, arquivo, principal, dicas = build_stage_payload(estado, str(dono_id))
    views = [v for v in (principal, dicas) if v is not None]
    kwargs = {"embed": embed}
    if texto:
        kwargs["content"] = texto
    if arquivo is not None:
        kwargs["file"] = arquivo
    if views:
        kwargs["view"] = views[0]

    await send_fn(**kwargs)
    if len(views) > 1:
        await send_fn(
            content="_As dicas estão aqui embaixo. Nenhuma delas tira nada do seu progresso._",
            view=views[1],
        )


def sequence_embed(stage_id: str, clicada: str = "", hints_abertas=()) -> discord.Embed:
    return _sequence_embed(stage_id, clicada, hints_abertas)


# ---------------------------------------------------------------------------
# Painel interativo de Títulos (/titulos)
# ---------------------------------------------------------------------------

def _titles_data(user_id: str, lista_titulos=None, catalogo=None):
    import provas_memoria as memoria
    import titulos

    itens = lista_titulos if lista_titulos is not None else titulos.list_titles(user_id)
    cat = catalogo if catalogo is not None else memoria.get_catalog()
    return itens, cat


def titulos_panel_embed(
    user_id: str,
    nome: str = "",
    modo: str = "listar",
    lista_titulos=None,
    catalogo=None,
    selected_slug: str = "",
    notice: str = "",
) -> discord.Embed:
    """Embed de cada painel do /titulos: listar, equipar, desequipar ou detalhes."""
    itens, cat = _titles_data(user_id, lista_titulos=lista_titulos, catalogo=catalogo)
    equipado = next((t for t in itens if t.get("equipped")), None)
    titulo_atual = equipado.get("name") if equipado else "Nenhum (usando seu nome)"
    modo_norm = str(modo or "listar").casefold()

    prefixo = f"{notice}\n\n" if notice else ""

    if modo_norm == "equipar":
        embed = discord.Embed(
            title=f"Equipar Título · {nome or 'você'}",
            description=f"{prefixo}**Equipado agora:** {titulo_atual}",
            color=COR,
        )
        if not itens:
            embed.add_field(
                name="Nenhum título disponível",
                value="Conclua as Provações da Echidna em `/provacoes` para desbloquear.",
                inline=False,
            )
        else:
            nomes = "\n".join(
                f"• **{t.get('name')}**" + (" ⭐" if t.get("equipped") else "")
                for t in itens[:15]
            )
            embed.add_field(name="Disponíveis para equipar", value=_limpar(nomes, 1024), inline=False)
        embed.set_footer(text="Escolha um título no menu abaixo para equipar na hora.")
        return embed

    if modo_norm == "desequipar":
        embed = discord.Embed(
            title=f"Desequipar Título · {nome or 'você'}",
            description=f"{prefixo}**Equipado agora:** {titulo_atual}",
            color=COR,
        )
        if equipado:
            embed.add_field(
                name="Ao desequipar",
                value=f"Rem, Ram e Echidna voltarão a chamar você de **{nome or 'seu nome'}**.",
                inline=False,
            )
        else:
            embed.add_field(
                name="Nada equipado",
                value="Você já está usando seu nome normal com todas as personagens.",
                inline=False,
            )
        embed.set_footer(text="Clique em Desequipar título para remover o título atual.")
        return embed

    if modo_norm == "detalhes":
        desbloqueados = {str(t.get("slug") or ""): t for t in itens}
        alvo_slug = str(selected_slug or "")
        alvo = next((t for t in cat if t.get("slug") == alvo_slug), None)
        if alvo is None and cat:
            alvo = cat[0]
        if alvo is None:
            embed = discord.Embed(
                title="Detalhes de Títulos",
                description=f"{prefixo}Nenhum título cadastrado no catálogo ainda.",
                color=COR,
            )
            return embed

        slug = str(alvo.get("slug") or "")
        em_posse = desbloqueados.get(slug)
        if em_posse and em_posse.get("equipped"):
            status = "Desbloqueado ⭐ (equipado)"
        elif em_posse:
            status = "Desbloqueado"
        else:
            status = "Bloqueado"

        embed = discord.Embed(
            title=f"Detalhes · {alvo.get('name')}",
            description=f"{prefixo}_{alvo.get('description') or 'Sem descrição.'}_",
            color=COR,
        )
        embed.add_field(name="Origem", value=str(alvo.get("origin") or "—"), inline=True)
        embed.add_field(name="Status", value=status, inline=True)
        embed.set_footer(text="Use o menu abaixo para ver os detalhes de outro título.")
        return embed

    # modo == "listar"
    embed = discord.Embed(
        title=f"Títulos de {nome or 'você'}",
        description=f"{prefixo}**Equipado agora:** {titulo_atual}",
        color=COR,
    )
    if not itens:
        embed.add_field(
            name="Desbloqueados (0)",
            value=(
                "Nenhum título ainda. Conclua as Provações da Echidna em "
                "`/provacoes` para conquistar o primeiro."
            ),
            inline=False,
        )
        embed.set_footer(text="Use os botões acima para alternar entre Listar, Equipar, Desequipar e Detalhes.")
        return embed

    linhas = []
    for item in itens[:15]:
        marca = " ⭐ **(equipado)**" if item.get("equipped") else ""
        origem = str(item.get("origin") or "").strip()
        bloco = f"**{item.get('name')}**{marca}"
        if origem:
            bloco += f" — _{origem}_"
        linhas.append(bloco)

    embed.add_field(
        name=f"Desbloqueados ({len(itens)})",
        value=_limpar("\n".join(linhas), 1024),
        inline=False,
    )
    embed.set_footer(text="Use os botões para abrir Equipar, Desequipar ou Detalhes.")
    return embed


class TitulosView(discord.ui.View):
    """Painel interativo com abas para Listar, Equipar, Desequipar e Detalhes."""

    def __init__(
        self,
        dono_id: str,
        nome: str = "",
        modo: str = "listar",
        lista_titulos=None,
        catalogo=None,
        selected_slug: str = "",
    ):
        super().__init__(timeout=600)
        self.dono_id = str(dono_id)
        self.nome = str(nome or "")
        self.modo = str(modo or "listar").casefold()
        self.selected_slug = str(selected_slug or "")
        self._rebuild_items(lista_titulos=lista_titulos, catalogo=catalogo)

    def _add_mode_buttons(self) -> None:
        modos = (
            ("listar", "Listar"),
            ("equipar", "Equipar"),
            ("desequipar", "Desequipar"),
            ("detalhes", "Detalhes"),
        )
        for chave, rotulo in modos:
            estilo = (
                discord.ButtonStyle.primary
                if self.modo == chave
                else discord.ButtonStyle.secondary
            )
            btn = discord.ui.Button(label=rotulo, style=estilo, row=0)
            btn.callback = self._make_mode_callback(chave)
            self.add_item(btn)

    def _make_mode_callback(self, alvo_modo: str):
        async def callback(interaction: discord.Interaction) -> None:
            self.modo = alvo_modo
            await self._render_update(interaction)

        return callback

    def _rebuild_items(self, lista_titulos=None, catalogo=None) -> None:
        self.clear_items()
        self._add_mode_buttons()
        itens, cat = _titles_data(
            self.dono_id, lista_titulos=lista_titulos, catalogo=catalogo
        )
        equipado = any(t.get("equipped") for t in itens)

        if self.modo == "listar":
            btn_atualizar = discord.ui.Button(
                label="Atualizar",
                style=discord.ButtonStyle.secondary,
                row=1,
            )
            btn_atualizar.callback = self._on_refresh
            self.add_item(btn_atualizar)
            return

        if self.modo == "equipar":
            opcoes = [
                discord.SelectOption(
                    label=str(t.get("name") or t.get("slug"))[:100],
                    value=str(t.get("slug") or "")[:100],
                    description=str(t.get("origin") or "Título desbloqueado")[:100],
                    default=bool(t.get("equipped")),
                )
                for t in itens[:25]
                if t.get("slug")
            ]
            if opcoes:
                select = discord.ui.Select(
                    placeholder="Escolha um título para equipar...",
                    options=opcoes,
                    row=1,
                )
                select.callback = self._on_select_equip
                self.add_item(select)
            return

        if self.modo == "desequipar":
            btn_desequipar = discord.ui.Button(
                label="Desequipar título",
                style=discord.ButtonStyle.danger if equipado else discord.ButtonStyle.secondary,
                disabled=not equipado,
                row=1,
            )
            btn_desequipar.callback = self._on_unequip
            self.add_item(btn_desequipar)
            return

        if self.modo == "detalhes":
            alvo_atual = self.selected_slug or (
                str(cat[0].get("slug") or "") if cat else ""
            )
            self.selected_slug = alvo_atual
            opcoes = [
                discord.SelectOption(
                    label=str(t.get("name") or t.get("slug"))[:100],
                    value=str(t.get("slug") or "")[:100],
                    description=str(t.get("origin") or "Catálogo de títulos")[:100],
                    default=(str(t.get("slug") or "") == alvo_atual),
                )
                for t in cat[:25]
                if t.get("slug")
            ]
            if opcoes:
                select = discord.ui.Select(
                    placeholder="Escolha um título para ver detalhes...",
                    options=opcoes,
                    row=1,
                )
                select.callback = self._on_select_details
                self.add_item(select)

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

    async def _render_update(
        self, interaction: discord.Interaction, notice: str = ""
    ) -> None:
        itens, cat = await asyncio.to_thread(_titles_data, self.dono_id)
        self._rebuild_items(lista_titulos=itens, catalogo=cat)
        embed = titulos_panel_embed(
            self.dono_id,
            self.nome,
            modo=self.modo,
            lista_titulos=itens,
            catalogo=cat,
            selected_slug=self.selected_slug,
            notice=notice,
        )
        await interaction.response.edit_message(embed=embed, view=self)

    async def _on_select_equip(self, interaction: discord.Interaction) -> None:
        import titulos

        valores = (interaction.data or {}).get("values") or []
        slug = str(valores[0]) if valores else ""
        if not slug:
            await interaction.response.send_message(
                "Nenhum título selecionado.", ephemeral=True
            )
            return
        equipou = await asyncio.to_thread(titulos.equip, self.dono_id, slug)
        if not equipou:
            await interaction.response.send_message(
                "Não foi possível equipar esse título.", ephemeral=True
            )
            return
        await self._render_update(
            interaction, notice="✅ Título equipado. Rem, Ram e Echidna já vão usá-lo."
        )

    async def _on_unequip(self, interaction: discord.Interaction) -> None:
        import titulos

        await asyncio.to_thread(titulos.unequip, self.dono_id)
        await self._render_update(
            interaction, notice="Título desequipado. Você voltou ao seu nome normal."
        )

    async def _on_select_details(self, interaction: discord.Interaction) -> None:
        valores = (interaction.data or {}).get("values") or []
        slug = str(valores[0]) if valores else ""
        if slug:
            self.selected_slug = slug
        await self._render_update(interaction)

    async def _on_refresh(self, interaction: discord.Interaction) -> None:
        await self._render_update(interaction)
