"""Painel privado para gerenciar memórias canônicas de Rem e Ram no Discord."""
from __future__ import annotations

import asyncio
import re

import discord

PANEL_COLOR = discord.Color.from_rgb(142, 110, 190)


def _user_display(target_user, target_id: str) -> str:
    """Nome legível do alvo, com o ID entre parênteses.

    Sem o objeto do usuário (ex.: alguém que saiu do servidor), mostra só o
    ID para não inventar um nome.
    """
    if target_user is None:
        return f"`{target_id}`"
    name = getattr(target_user, "display_name", None) or getattr(target_user, "name", None)
    if not name:
        return f"`{target_id}`"
    return f"**{name}** (`{target_id}`)"


def _apply_avatar(embed: discord.Embed, target_user) -> discord.Embed:
    """Coloca a foto do alvo como thumbnail; sem usuário, deixa o embed como está."""
    if target_user is None:
        return embed
    try:
        avatar = getattr(target_user, "display_avatar", None) or getattr(target_user, "avatar", None)
        if avatar is not None:
            embed.set_thumbnail(url=avatar.url)
    except Exception:
        pass
    return embed


def _panel_embed(character: str, target_id: str, target_user=None) -> discord.Embed:
    embed = discord.Embed(
        title="Painel administrativo de memórias",
        description=(
            "As lembranças adicionadas aqui passam a fazer parte da continuidade da personagem. "
            "Ela deve tratá-las como acontecimentos que viveu e recordar em primeira pessoa, "
            "sem mencionar o painel ou o administrador.\n\n"
            "**1. Personagem:** escolha Rem ou Ram no seletor.\n"
            "**2. Usuário:** por padrão, é você; use `Definir usuário` para marcar outra pessoa.\n"
            "**3. Memórias:** adicione novas lembranças ou liste, edite e exclua as existentes."
        ),
        color=PANEL_COLOR,
    )
    embed.add_field(name="Personagem selecionada", value=character.title(), inline=True)
    embed.add_field(name="Usuário-alvo", value=_user_display(target_user, target_id), inline=True)
    embed.set_footer(text="Acesso exclusivo ao proprietário • respostas do painel são privadas")
    return _apply_avatar(embed, target_user)


def _memory_list_embed(character: str, target_id: str, rows, target_user=None) -> discord.Embed:
    embed = discord.Embed(
        title=f"Memórias de {character.title()}",
        description=f"Usuário: {_user_display(target_user, target_id)}",
        color=PANEL_COLOR,
    )
    _apply_avatar(embed, target_user)
    if not rows:
        embed.description += "\n\nNenhuma memória administrativa cadastrada para este usuário."
        return embed
    for index, row in enumerate(rows[:25], 1):
        value = str(row.get("memory_value") or "").strip()
        embed.add_field(
            name=f"Memória {index}",
            value=(value[:900] + ("…" if len(value) > 900 else "")),
            inline=False,
        )
    embed.set_footer(text="Selecione uma lembrança abaixo para editar ou excluir.")
    return embed


class _OwnerOnlyView(discord.ui.View):
    def __init__(self, owner_id: int, *, timeout: float = 600):
        super().__init__(timeout=timeout)
        self.owner_id = int(owner_id)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if int(interaction.user.id) != self.owner_id:
            await interaction.response.send_message(
                "Este painel é privado e pertence a outro usuário.", ephemeral=True
            )
            return False
        return True


class _CharacterSelect(discord.ui.Select):
    def __init__(self, panel: "AdminMemoryPanelView"):
        self.panel = panel
        super().__init__(
            placeholder="Escolha a personagem cujas memórias serão alteradas",
            min_values=1,
            max_values=1,
            row=0,
            options=[
                discord.SelectOption(label="Rem", value="rem", default=True),
                discord.SelectOption(label="Ram", value="ram"),
            ],
        )

    async def callback(self, interaction: discord.Interaction):
        self.panel.character = self.values[0]
        for option in self.options:
            option.default = option.value == self.panel.character
        await interaction.response.edit_message(
            embed=self.panel.make_embed(), view=self.panel
        )


class _TargetModal(discord.ui.Modal, title="Definir usuário das memórias"):
    target_input = discord.ui.TextInput(
        label="Usuário (menção, nome ou ID)",
        placeholder="Ex.: @pietro ou 928304614594449459",
        min_length=2,
        max_length=100,
        required=True,
    )

    def __init__(self, panel: "AdminMemoryPanelView"):
        super().__init__(timeout=180)
        self.panel = panel
        self.target_input.default = panel.target_id

    async def on_submit(self, interaction: discord.Interaction):
        if int(interaction.user.id) != self.panel.owner_id:
            await interaction.response.send_message("Acesso negado.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)

        raw = str(self.target_input.value).strip()
        guild = getattr(interaction, "guild", None)
        target = None

        # 1. ID numérico puro.
        digits = re.sub(r"[<@!>\s]", "", raw)
        if digits.isdigit() and 15 <= len(digits) <= 22:
            try:
                target = await interaction.client.fetch_user(int(digits))
            except Exception:
                target = None
            self.panel.target_id = digits
        else:
            # 2. Nome ou apelido: procura no servidor.
            if guild is not None:
                needle = raw.lstrip("@").casefold()
                for member in getattr(guild, "members", []) or []:
                    names = {
                        str(getattr(member, "display_name", "") or "").casefold(),
                        str(getattr(member, "name", "") or "").casefold(),
                        f"{str(getattr(member, 'name', '') or '').casefold()}",
                    }
                    if needle in names:
                        target = member
                        break
            if target is None:
                await interaction.followup.send(
                    f"Não encontrei **{raw}** no servidor. Use a menção (@pessoa) "
                    "ou o ID numérico.",
                    ephemeral=True,
                )
                return
            self.panel.target_id = str(target.id)

        self.panel.target_user = target
        await interaction.followup.send(
            f"Usuário-alvo alterado para {_user_display(target, self.panel.target_id)}.",
            ephemeral=True,
        )


class _AddMemoryModal(discord.ui.Modal, title="Adicionar lembrança"):
    memory_input = discord.ui.TextInput(
        label="O que a personagem deve lembrar?",
        placeholder="Descreva um acontecimento como uma lembrança concreta...",
        style=discord.TextStyle.paragraph,
        min_length=3,
        max_length=700,
        required=True,
    )

    def __init__(self, panel: "AdminMemoryPanelView"):
        super().__init__(timeout=300)
        self.panel = panel

    async def on_submit(self, interaction: discord.Interaction):
        if int(interaction.user.id) != self.panel.owner_id:
            await interaction.response.send_message("Acesso negado.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        try:
            row = await asyncio.to_thread(
                self.panel.memory_module.add_admin_user_memory,
                self.panel.character,
                self.panel.target_id,
                self.memory_input.value,
            )
            await interaction.followup.send(
                f"Memória registrada para **{self.panel.character.title()}** sobre "
                f"{_user_display(self.panel.target_user, self.panel.target_id)}.\n"
                f"> {row['memory_value'][:900]}\n\n"
                "A personagem receberá esse registro como parte de sua história vivida.",
                ephemeral=True,
            )
        except Exception as error:
            await interaction.followup.send(
                f"Não consegui salvar no Supabase: `{type(error).__name__}: {str(error)[:250]}`",
                ephemeral=True,
            )


class _EditMemoryModal(discord.ui.Modal, title="Editar lembrança"):
    memory_input = discord.ui.TextInput(
        label="Texto atualizado da lembrança",
        style=discord.TextStyle.paragraph,
        min_length=3,
        max_length=700,
        required=True,
    )

    def __init__(self, panel: "AdminMemoryItemsView", row: dict):
        super().__init__(timeout=300)
        self.panel = panel
        self.row = row
        self.memory_input.default = str(row.get("memory_value") or "")[:700]

    async def on_submit(self, interaction: discord.Interaction):
        if int(interaction.user.id) != self.panel.owner_id:
            await interaction.response.send_message("Acesso negado.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        try:
            await asyncio.to_thread(
                self.panel.memory_module.update_admin_user_memory,
                self.panel.character,
                self.panel.target_id,
                self.row["memory_key"],
                self.memory_input.value,
            )
            await interaction.followup.send(
                f"Memória atualizada para **{self.panel.character.title()}**.",
                ephemeral=True,
            )
        except Exception as error:
            await interaction.followup.send(
                f"Não consegui atualizar: `{type(error).__name__}: {str(error)[:250]}`",
                ephemeral=True,
            )


class AdminMemoryItemsView(_OwnerOnlyView):
    def __init__(self, owner_id: int, memory_module, character: str, target_id: str, rows):
        super().__init__(owner_id, timeout=600)
        self.memory_module = memory_module
        self.character = character
        self.target_id = target_id
        self.rows = list(rows or [])[:25]
        self.selected_key = self.rows[0]["memory_key"] if self.rows else None

        if self.rows:
            options = []
            for index, row in enumerate(self.rows):
                description = str(row.get("memory_value") or "").replace("\n", " ").strip()
                options.append(discord.SelectOption(
                    label=f"Memória {index + 1}",
                    description=description[:100] or "Sem descrição",
                    value=row["memory_key"],
                    default=index == 0,
                ))
            self.entry_select = discord.ui.Select(
                placeholder="Selecione a memória para editar ou excluir",
                min_values=1,
                max_values=1,
                options=options,
                row=0,
            )
            self.entry_select.callback = self._select_callback
            self.add_item(self.entry_select)

    async def _select_callback(self, interaction: discord.Interaction):
        self.selected_key = self.entry_select.values[0]
        for option in self.entry_select.options:
            option.default = option.value == self.selected_key
        await interaction.response.edit_message(
            embed=_memory_list_embed(self.character, self.target_id, self.rows),
            view=self,
        )

    def _selected_row(self):
        return next(
            (row for row in self.rows if row.get("memory_key") == self.selected_key),
            None,
        )

    @discord.ui.button(label="Editar selecionada", style=discord.ButtonStyle.primary, row=1)
    async def edit_selected(self, interaction: discord.Interaction, button: discord.ui.Button):
        row = self._selected_row()
        if not row:
            await interaction.response.send_message("Selecione uma lembrança primeiro.", ephemeral=True)
            return
        await interaction.response.send_modal(_EditMemoryModal(self, row))

    @discord.ui.button(label="Excluir selecionada", style=discord.ButtonStyle.danger, row=1)
    async def delete_selected(self, interaction: discord.Interaction, button: discord.ui.Button):
        row = self._selected_row()
        if not row:
            await interaction.response.send_message("Selecione uma lembrança primeiro.", ephemeral=True)
            return
        await interaction.response.defer()
        try:
            await asyncio.to_thread(
                self.memory_module.delete_admin_user_memory,
                self.character,
                self.target_id,
                row["memory_key"],
            )
            self.rows = await asyncio.to_thread(
                self.memory_module.get_admin_user_memories,
                self.character,
                self.target_id,
                25,
            )
            self.selected_key = self.rows[0]["memory_key"] if self.rows else None
            if self.rows:
                options = []
                for index, item in enumerate(self.rows):
                    description = str(item.get("memory_value") or "").replace("\n", " ").strip()
                    options.append(discord.SelectOption(
                        label=f"Memória {index + 1}",
                        description=description[:100] or "Sem descrição",
                        value=item["memory_key"],
                        default=index == 0,
                    ))
                self.entry_select.options = options
                await interaction.message.edit(
                    embed=_memory_list_embed(self.character, self.target_id, self.rows),
                    view=self,
                )
            else:
                await interaction.message.edit(
                    embed=_memory_list_embed(self.character, self.target_id, []),
                    view=None,
                )
        except Exception as error:
            await interaction.followup.send(
                f"Não consegui excluir: `{type(error).__name__}: {str(error)[:250]}`",
                ephemeral=True,
            )


class AdminMemoryPanelView(_OwnerOnlyView):
    def __init__(self, owner_id: int, memory_module, target_user=None):
        super().__init__(owner_id, timeout=900)
        self.memory_module = memory_module
        self.character = "rem"
        self.target_id = str(owner_id)
        # O alvo começa sendo quem abriu o painel; nome e foto vêm daqui.
        self.target_user = target_user
        self.add_item(_CharacterSelect(self))

    def make_embed(self):
        return _panel_embed(self.character, self.target_id, self.target_user)

    @discord.ui.button(label="Definir usuário", style=discord.ButtonStyle.secondary, row=1)
    async def set_target(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(_TargetModal(self))

    @discord.ui.button(label="Adicionar memória", style=discord.ButtonStyle.success, row=1)
    async def add_memory(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(_AddMemoryModal(self))

    @discord.ui.button(label="Listar / editar / excluir", style=discord.ButtonStyle.primary, row=1)
    async def list_memories(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        try:
            rows = await asyncio.to_thread(
                self.memory_module.get_admin_user_memories,
                self.character,
                self.target_id,
                25,
            )
            await interaction.followup.send(
                embed=_memory_list_embed(self.character, self.target_id, rows, self.target_user),
                view=AdminMemoryItemsView(
                    self.owner_id, self.memory_module, self.character, self.target_id, rows
                ) if rows else None,
                ephemeral=True,
            )
        except Exception as error:
            await interaction.followup.send(
                f"Não consegui consultar o Supabase: `{type(error).__name__}: {str(error)[:250]}`",
                ephemeral=True,
            )


def create_admin_memory_panel(owner_id: int, memory_module, target_user=None):
    """Cria os componentes reutilizados pelo comando de texto e pelo slash command."""
    view = AdminMemoryPanelView(owner_id, memory_module, target_user)
    return view.make_embed(), view


async def send_admin_memory_panel(message, memory_module):
    """Envia o painel por DM; usa o canal como fallback com respostas efêmeras."""
    embed, view = create_admin_memory_panel(
        message.author.id, memory_module, getattr(message, "author", None)
    )
    try:
        await message.author.send(embed=embed, view=view)
        await message.reply(
            "Enviei o painel administrativo de memórias por mensagem direta. As consultas e alterações ficam privadas.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
    except discord.Forbidden:
        await message.reply(
            "Não consegui enviar uma DM. Vou abrir o painel neste canal; as respostas das interações continuam privadas.",
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        await message.channel.send(embed=embed, view=view)
