import discord
from discord import app_commands
from discord.ext import tasks
import json
import os
import sys
import difflib
import os
import math
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from json_manager import (
    ler_contas, salvar_contas, inicializar_json, 
    ler_tarefas, salvar_tarefas, adicionar_tarefa,
    ler_contas_mistas, salvar_contas_mistas,
    ler_contas_rebirth, salvar_contas_rebirth,
    ler_contas_evento, salvar_contas_evento
)
import emoji
import re
import time
import base64
import requests
import cloudscraper


# --- Constantes de Arquivos ---
BASE_DIR = os.path.dirname(os.path.dirname(__file__))  # Diretório raiz do projeto
CONFIG_FILE = os.path.join(BASE_DIR, "config", "config.json")
BRAINROTS_CONFIG_FILE = os.path.join(BASE_DIR, "config", "brainrots_config.json")
LUCKY_BLOCKS_CONFIG_FILE = os.path.join(BASE_DIR, "config", "lucky_blocks_config.json")
CORES_CONFIG_FILE = os.path.join(BASE_DIR, "config", "cores_config.json")
MUTATIONS_CONFIG_FILE = os.path.join(BASE_DIR, "config", "mutations_config.json")
RENDA_TIERS_CONFIG_FILE = os.path.join(BASE_DIR, "config", "renda_tiers_config.json")
EMBED_COLOR = discord.Color(0xFE7130)

# --- Dicionários para Cache de Configuração ---
# Guardam os dados dos JSONs para evitar leituras repetidas do disco.
CONFIG_DATA = {}
BRAINROTS_DATA = []
LUCKY_BLOCKS_DATA = []
CORES_DATA = []
MUTATIONS_DATA = []
RENDA_TIERS_DATA = []

# --- Variáveis para Sistema de Vendas GGMAX ---
GGMAX_TOKEN = None
GGMAX_TOKEN_EXP = 0

CANAL_VENDAS_ID = None  # Será definido pelo config.json

# --- Funções de Carregamento e Cache ---

def carregar_configs_globais():
    """Carrega todos os arquivos de configuração para a memória."""
    global CONFIG_DATA, BRAINROTS_DATA, LUCKY_BLOCKS_DATA, CORES_DATA, MUTATIONS_DATA, RENDA_TIERS_DATA, CANAL_VENDAS_ID
    
    # Carrega config.json
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                CONFIG_DATA = json.load(f)
                # Carrega o ID do canal de vendas
                CANAL_VENDAS_ID = CONFIG_DATA.get("CANAL_DESTINO_ID")
                if CANAL_VENDAS_ID:
                    CANAL_VENDAS_ID = int(CANAL_VENDAS_ID)
        except (json.JSONDecodeError, IOError) as e:
            print(f"[ERRO] Falha ao carregar {CONFIG_FILE}: {e}")
            CONFIG_DATA = {}

    # Carrega brainrots_config.json
    if os.path.exists(BRAINROTS_CONFIG_FILE):
        try:
            with open(BRAINROTS_CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
                part1 = config.get("brainrots_part1", [])
                part2 = config.get("brainrots_part2", [])
                BRAINROTS_DATA = part1 + part2 # Combina as duas listas
        except (json.JSONDecodeError, IOError) as e:
            print(f"[ERRO] Falha ao carregar {BRAINROTS_CONFIG_FILE}: {e}")
            BRAINROTS_DATA = []

    # Carrega lucky_blocks_config.json
    if os.path.exists(LUCKY_BLOCKS_CONFIG_FILE):
        try:
            with open(LUCKY_BLOCKS_CONFIG_FILE, "r", encoding="utf-8") as f:
                LUCKY_BLOCKS_DATA = json.load(f).get("lucky_blocks", [])
        except (json.JSONDecodeError, IOError):
            LUCKY_BLOCKS_DATA = []

    # Carrega cores_config.json
    if os.path.exists(CORES_CONFIG_FILE):
        try:
            with open(CORES_CONFIG_FILE, "r", encoding="utf-8") as f:
                CORES_DATA = json.load(f).get("cores", [])
        except (json.JSONDecodeError, IOError):
            CORES_DATA = []

    # Carrega mutations_config.json
    if os.path.exists(MUTATIONS_CONFIG_FILE):
        try:
            with open(MUTATIONS_CONFIG_FILE, "r", encoding="utf-8") as f:
                MUTATIONS_DATA = json.load(f).get("mutacoes", [])
        except (json.JSONDecodeError, IOError):
            MUTATIONS_DATA = []
            
    # Carrega renda_tiers_config.json
    if os.path.exists(RENDA_TIERS_CONFIG_FILE):
        try:
            with open(RENDA_TIERS_CONFIG_FILE, "r", encoding="utf-8") as f:
                RENDA_TIERS_DATA = json.load(f).get("tiers", [])
        except (json.JSONDecodeError, IOError):
            RENDA_TIERS_DATA = []

    print("[CONFIG] Configurações globais carregadas.")

# --- Funções de Autocomplete ---

async def nick_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    # Coleta nicks de contas normais
    data = ler_contas()
    nicks = [conta["nick"] for conta in data.get("contas", [])]
    
    # Adiciona nicks de contas rebirth
    data_rebirth = ler_contas_rebirth()
    nicks_rebirth = [conta["nick"] for conta in data_rebirth.get("contas_rebirth", [])]
    
    # Adiciona nicks de contas de evento
    data_evento = ler_contas_evento()
    nicks_evento = [conta["nick"] for conta in data_evento.get("contas_evento", [])]
    
    # Combina todas as listas de nicks
    todos_nicks = nicks + nicks_rebirth + nicks_evento
    
    return [
        app_commands.Choice(name=nick, value=nick)
        for nick in todos_nicks if current.lower() in nick.lower()
    ][:25]

async def brainrot_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    choices = []
    for b in BRAINROTS_DATA:
        if isinstance(b, dict) and isinstance(b.get('nome'), str):
            if current.lower() in b['nome'].lower():
                choices.append(app_commands.Choice(name=b['nome'], value=b['nome']))
    return choices[:25]

async def cor_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    choices = []
    for c in CORES_DATA:
        if isinstance(c, dict) and isinstance(c.get('nome'), str):
            if current.lower() in c['nome'].lower():
                choices.append(app_commands.Choice(name=c['nome'], value=c['nome']))
    return choices[:25]

async def mutacao_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    choices = []
    for m in MUTATIONS_DATA:
        if isinstance(m, dict) and isinstance(m.get('nome'), str):
            if current.lower() in m['nome'].lower():
                choices.append(app_commands.Choice(name=m['nome'], value=m['nome']))
    return choices[:25]

async def faixa_renda_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    """Autocomplete para as faixas de renda de contas mistas."""
    faixas = [tier['nome_faixa'] for tier in RENDA_TIERS_DATA if 'tipo' in tier and tier['tipo'] == 'misto']
    
    # Filtra as faixas baseadas no que o usuário digitou
    return [
        app_commands.Choice(name=faixa, value=faixa)
        for faixa in faixas if current.lower() in faixa.lower()
    ][:25]

async def nick_mista_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    """Autocomplete para nicks de contas mistas."""
    data = ler_contas_mistas()
    contas = data.get("contas_mistas", [])
    nicks = [conta["nick"] for conta in contas]
    
    return [
        app_commands.Choice(name=nick, value=nick)
        for nick in nicks if current.lower() in nick.lower()
    ][:25]

# --- Componentes de UI ---

def get_first_emoji(text: str) -> str:
    """Extrai o primeiro emoji de uma string, ou retorna um placeholder."""
    if not text or not isinstance(text, str):
        return '❓'
    
    emoji_list = emoji.emoji_list(text)
    if not emoji_list:
        return '❓'
        
    return emoji_list[0]['emoji']

class RemoveItemSelect(discord.ui.Select):
    """Menu de seleção para escolher um item a ser removido."""
    def __init__(self, items: list[dict]):
        options = []
        for i, item in enumerate(items):
            brainrot_emoji_text = next((b.get('emoji', '❓') for b in BRAINROTS_DATA if b.get('nome') == item.get('nome')), '❓')
            label = f"{item.get('nome', 'N/A')} ({item.get('cor', 'N/A')})"
            description = f"Quantidade: {item.get('quantidade', 0)}"
            options.append(discord.SelectOption(label=label, description=description, value=str(i), emoji=get_first_emoji(brainrot_emoji_text)))
        
        if not options:
            options.append(discord.SelectOption(label="Nenhum item encontrado", value="-1", default=True))

        super().__init__(placeholder="Selecione um item para remover...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()

class RemoveQuantityModal(discord.ui.Modal, title="Remover Quantidade de Item"):
    """Formulário para o usuário inserir a quantidade a ser removida."""
    quantity_input = discord.ui.TextInput(
        label="Quantidade a remover",
        placeholder="Digite um número ou 'tudo' para remover o item.",
        style=discord.TextStyle.short,
        required=True,
    )

    def __init__(self, nick_estoque: str, selected_item_index: int, item_info: dict):
        super().__init__()
        self.nick_estoque = nick_estoque
        self.selected_item_index = selected_item_index
        self.item_info = item_info

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        input_value = self.quantity_input.value.lower().strip()
        
        data = ler_contas()
        conta_encontrada = next((c for c in data.get("contas", []) if c["nick"].lower() == self.nick_estoque.lower()), None)

        if not conta_encontrada or len(conta_encontrada.get("brainrots", [])) <= self.selected_item_index:
            await interaction.followup.send("❌ Erro: O item ou a conta não existem mais.", ephemeral=True)
            return
        
        live_item = conta_encontrada["brainrots"][self.selected_item_index]
        quantidade_atual = live_item.get("quantidade", 0)
        
        try:
            if input_value == 'tudo':
                quantidade_a_remover = quantidade_atual
            else:
                quantidade_a_remover = int(input_value)
                if quantidade_a_remover <= 0:
                    await interaction.followup.send("❌ A quantidade deve ser um número positivo.", ephemeral=True)
                    return
                if quantidade_a_remover > quantidade_atual:
                    await interaction.followup.send(f"❌ Você só pode remover até {quantidade_atual} unidades.", ephemeral=True)
                    return
        except ValueError:
            await interaction.followup.send("❌ Entrada inválida. Use um número ou 'tudo'.", ephemeral=True)
            return

        live_item["quantidade"] -= quantidade_a_remover
        
        msg = ""
        if live_item["quantidade"] <= 0:
            conta_encontrada["brainrots"].pop(self.selected_item_index)
            msg = f"✅ Item `{live_item['nome']}` removido completamente do estoque."
        else:
            msg = f"✅ Removido {quantidade_a_remover} de `{live_item['nome']}`. Nova quantidade: {live_item['quantidade']}."

        # Envia a confirmação ANTES de modificar o canal para evitar erros
        await interaction.followup.send(msg, ephemeral=True)
        
        # Atualiza o canal e a mensagem correspondente no Discord
        if interaction.guild:
            await atualizar_canal_da_conta(interaction.guild, conta_encontrada)
            
        salvar_contas(data)


class RemoveItemView(discord.ui.View):
    """View que contém o menu de seleção e o botão de remoção."""
    def __init__(self, nick_estoque: str, items: list[dict]):
        super().__init__(timeout=180)
        self.nick_estoque = nick_estoque
        self.items = items
        self.select_menu = RemoveItemSelect(items)
        self.add_item(self.select_menu)

    @discord.ui.button(label="Remover Quantidade", style=discord.ButtonStyle.danger, row=1)
    async def remove_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.select_menu.values or self.select_menu.values[0] == "-1":
            await interaction.response.send_message("Você precisa selecionar um item válido.", ephemeral=True)
            return

        selected_index = int(self.select_menu.values[0])
        item_info = self.items[selected_index]

        modal = RemoveQuantityModal(
            nick_estoque=self.nick_estoque,
            selected_item_index=selected_index,
            item_info=item_info
        )
        await interaction.response.send_modal(modal)

class ConfirmRemoveAccountView(discord.ui.View):
    """View que pede confirmação para remover uma conta de estoque inteira."""
    def __init__(self, nick_estoque: str):
        super().__init__(timeout=60)
        self.nick_estoque = nick_estoque

    @discord.ui.button(label="Sim, remover conta", style=discord.ButtonStyle.danger)
    async def confirm_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        data = ler_contas()
        
        initial_count = len(data.get("contas", []))
        conta_a_remover = next((c for c in data.get("contas", []) if c["nick"].lower() == self.nick_estoque.lower()), None)
        
        if conta_a_remover:
            data["contas"] = [
                c for c in data.get("contas", []) if c["id"] != conta_a_remover["id"]
            ]
        
        if len(data.get("contas", [])) < initial_count:
            salvar_contas(data)
            # Deleta o canal associado, se houver
            if conta_a_remover:
                channel_id = conta_a_remover.get("discord_channel_id")
                if channel_id and interaction.guild:
                    channel = interaction.guild.get_channel(channel_id)
                    if channel:
                        try:
                            await channel.delete(reason="Conta de estoque removida pelo bot.")
                            print(f"[CANAL] Canal '{channel.name}' deletado com sucesso.")
                        except discord.Forbidden:
                            print(f"[ERRO DE PERMISSÃO] Bot sem permissão para deletar o canal '{channel.name}'.")
                        except Exception as e:
                            print(f"[ERRO INESPERADO] Falha ao deletar o canal '{channel.name}': {e}")

            await interaction.edit_original_response(content=f"✅ A conta de estoque `{self.nick_estoque}` e seu canal foram removidos.", view=None)
        else:
            await interaction.edit_original_response(content="❌ A conta não foi encontrada (pode ter sido removida por outra pessoa).", view=None)

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancel_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Operação cancelada.", view=None)

class SearchView(discord.ui.View):
    """View que contém os menus para buscar um item no estoque."""
    def __init__(self):
        super().__init__(timeout=300)

        # Menu para Brainrots (opcional)
        self.brainrot_select = SilentSelect(
            placeholder="Filtrar por Brainrot (opcional)...",
            options=[discord.SelectOption(label=b.get('nome', 'N/A'), value=b.get('nome'), emoji=get_first_emoji(b.get('emoji', '❓'))) for b in BRAINROTS_DATA],
            min_values=0,
            max_values=1
        )
        self.add_item(self.brainrot_select)

        # Menu para Cores (opcional)
        self.cor_select = SilentSelect(
            placeholder="Filtrar por Cor (opcional)...",
            options=[discord.SelectOption(label=c.get('nome', 'N/A'), value=c.get('nome'), emoji=get_first_emoji(c.get('emoji', '❓'))) for c in CORES_DATA],
            min_values=0,
            max_values=1
        )
        self.add_item(self.cor_select)
        
        # Menu para Mutações (opcional)
        self.mutacao_select = SilentSelect(
            placeholder="Filtrar por Mutação (opcional)...",
            options=[discord.SelectOption(label=m.get('nome', 'N/A'), value=m.get('nome'), emoji=get_first_emoji(m.get('emoji', '❓'))) for m in MUTATIONS_DATA],
            min_values=0,
            max_values=1
        )
        self.add_item(self.mutacao_select)

    @discord.ui.button(label="Buscar", style=discord.ButtonStyle.primary, row=4)
    async def search_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()

        # Pega os valores dos filtros (pode ser None se não selecionado)
        nome_brainrot = self.brainrot_select.values[0] if self.brainrot_select.values else None
        cor = self.cor_select.values[0] if self.cor_select.values else None
        mutacao = self.mutacao_select.values[0] if self.mutacao_select.values else None
        
        if not nome_brainrot and not cor and not mutacao:
            await interaction.edit_original_response(content="❌ Você precisa selecionar pelo menos um filtro para a busca.", view=None)
            return

        data = ler_contas()
        found_items = {}

        for conta in data.get("contas", []):
            matching_items = []
            for item in conta.get("brainrots", []):
                # Filtro por nome
                if nome_brainrot and nome_brainrot != item.get("nome"):
                    continue
                # Filtro por cor
                if cor and cor != item.get("cor"):
                    continue
                # Filtro por mutação
                if mutacao and mutacao not in item.get("mutacoes", []):
                    continue
                
                matching_items.append(item)
            
            if matching_items:
                found_items[conta["nick"]] = matching_items
                
        if not found_items:
            await interaction.edit_original_response(content="ℹ️ Nenhum item correspondente encontrado no estoque.", view=None)
            return

        embed = discord.Embed(title="Resultados da Busca no Estoque", color=EMBED_COLOR)
        for nick, items in found_items.items():
            itens_str = ""
            for item in items:
                brainrot_emoji = get_first_emoji(next((b.get('emoji', '') for b in BRAINROTS_DATA if b['nome'] == item['nome']), ''))
                cor_emoji = get_first_emoji(next((c.get('emoji', '') for c in CORES_DATA if c['nome'] == item['cor']), ''))
                mutacoes_selecionadas = item.get('mutacoes', [])
                mutacoes_emojis = "".join([get_first_emoji(next((m.get('emoji', '') for m in MUTATIONS_DATA if m['nome'] == mut_nome), '')) for mut_nome in mutacoes_selecionadas])
                mutacoes_str = ", ".join(mutacoes_selecionadas) or 'Nenhuma'
                renda_final = calcular_renda(item['nome'], item['cor'], mutacoes_selecionadas)
                itens_str += (f"- {brainrot_emoji} **{item['nome']}** | Qtd: `{item['quantidade']}` | "
                              f"  Cor: {cor_emoji} `{item['cor']}` | Mutações: `{mutacoes_emojis} {mutacoes_str}`\n"
                              f"  Renda/s: `${formatar_numero(renda_final)}`\n")
            embed.add_field(name=f"📦 Conta: {nick}", value=itens_str, inline=False)

        await interaction.edit_original_response(content=None, embed=embed, view=None)


class SilentSelect(discord.ui.Select):
    """Um Select que apenas confirma a interação para evitar a mensagem de 'falha'."""
    # Aceita kwargs para passar opções como min_values, max_values, etc.
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        # Esta confirmação é necessária para que o Discord não pense que o bot travou.
        await interaction.response.defer()

class AddBrainrotModal(discord.ui.Modal, title="Definir Quantidade"):
    """Formulário pop-up para o usuário inserir a quantidade de brainrot."""
    quantity_input = discord.ui.TextInput(
        label="Quantidade a ser adicionada",
        placeholder="Digite um número inteiro positivo.",
        style=discord.TextStyle.short,
        required=True,
    )

    def __init__(self, view: 'AddBrainrotView'):
        super().__init__()
        self.add_brainrot_view = view

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        
        try:
            quantidade = int(self.quantity_input.value)
            if quantidade <= 0:
                await interaction.followup.send("❌ A quantidade deve ser um número positivo.", ephemeral=True)
                return
        except ValueError:
            await interaction.followup.send("❌ Quantidade inválida. Por favor, insira um número.", ephemeral=True)
            return

        # Coleta os dados selecionados nos menus da View
        nick_estoque = self.add_brainrot_view.nick_estoque
        nome_brainrot = self.add_brainrot_view.selected_brainrot
        cor = self.add_brainrot_view.selected_cor
        mutacoes = self.add_brainrot_view.selected_mutacoes
        
        if not nome_brainrot or not cor:
            await interaction.followup.send("❌ Erro: Brainrot ou Cor não foram selecionados corretamente.", ephemeral=True)
            return
        
        data = ler_contas()
        conta_encontrada = next((c for c in data.get("contas", []) if c["nick"].lower() == nick_estoque.lower()), None)

        if not conta_encontrada:
            await interaction.followup.send(f"❌ A conta `{nick_estoque}` não foi encontrada.", ephemeral=True)
            return

        item_encontrado = next((i for i in conta_encontrada["brainrots"] if i["nome"] == nome_brainrot and i["cor"] == cor and sorted(i.get("mutacoes", [])) == sorted(mutacoes)), None)

        if item_encontrado:
            item_encontrado["quantidade"] += quantidade
            msg = f"✅ Quantidade de `{nome_brainrot}` atualizada para {item_encontrado['quantidade']}."
        else:
            novo_item = {"nome": nome_brainrot, "cor": cor, "mutacoes": mutacoes, "quantidade": quantidade}
            conta_encontrada["brainrots"].append(novo_item)
            msg = f"✅ Item `{nome_brainrot}` adicionado com sucesso."

        # Envia a confirmação ANTES de modificar o canal para evitar erros
        await interaction.followup.send(msg, ephemeral=True)

        # Atualiza o canal e a mensagem correspondente no Discord
        if interaction.guild:
            await atualizar_canal_da_conta(interaction.guild, conta_encontrada)

        salvar_contas(data)


class AddLuckyBlockModal(discord.ui.Modal, title="Definir Quantidade"):
    """Formulário pop-up para o usuário inserir a quantidade de Lucky Block."""
    quantity_input = discord.ui.TextInput(
        label="Quantidade a ser adicionada",
        placeholder="Digite um número inteiro positivo.",
        style=discord.TextStyle.short,
        required=True,
    )

    def __init__(self, view: 'AddLuckyBlockView'):
        super().__init__()
        self.add_lucky_block_view = view

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        
        try:
            quantidade = int(self.quantity_input.value)
            if quantidade <= 0:
                await interaction.followup.send("❌ A quantidade deve ser um número positivo.", ephemeral=True)
                return
        except ValueError:
            await interaction.followup.send("❌ Quantidade inválida. Por favor, insira um número.", ephemeral=True)
            return

        # Coleta os dados selecionados nos menus da View
        nick_estoque = self.add_lucky_block_view.nick_estoque
        nome_lucky_block = self.add_lucky_block_view.lucky_block_select.values[0] if self.add_lucky_block_view.lucky_block_select.values else None
        cor_selecionada = self.add_lucky_block_view.cor_select.values[0] if self.add_lucky_block_view.cor_select.values else None
        
        if not nome_lucky_block:
            await interaction.followup.send("❌ Erro interno: Lucky Block não selecionado.", ephemeral=True)
            return
            
        if not cor_selecionada:
            await interaction.followup.send("❌ Erro interno: Cor não selecionada.", ephemeral=True)
            return

        # Busca as informações do Lucky Block
        lucky_block_info = next((lb for lb in LUCKY_BLOCKS_DATA if lb['nome'] == nome_lucky_block), None)
        if not lucky_block_info:
            await interaction.followup.send("❌ Lucky Block não encontrado na configuração.", ephemeral=True)
            return

        # Encontra a conta no estoque
        data = ler_contas()
        conta_encontrada = next((c for c in data.get("contas", []) if c["nick"].lower() == nick_estoque.lower()), None)
        
        if not conta_encontrada:
            await interaction.followup.send("❌ Conta não encontrada.", ephemeral=True)
            return

        # Cria o item Lucky Block (com cor)
        novo_item = {
            "nome": nome_lucky_block,
            "tipo": lucky_block_info.get("tipo"),
            "cor": cor_selecionada,
            "quantidade": quantidade,
            "is_lucky_block": True  # Flag para identificar que é Lucky Block
        }

        # Adiciona o item à conta
        if "brainrots" not in conta_encontrada:
            conta_encontrada["brainrots"] = []
        
        # Verifica se já existe o mesmo Lucky Block com a mesma cor para somar as quantidades
        item_existente = next((item for item in conta_encontrada["brainrots"] 
                              if item.get("nome") == nome_lucky_block and 
                                 item.get("cor") == cor_selecionada and 
                                 item.get("is_lucky_block", False)), None)
        
        if item_existente:
            item_existente["quantidade"] += quantidade
            msg = f"✅ Adicionado {quantidade}x `{nome_lucky_block}` ({cor_selecionada}) ao estoque. Nova quantidade: {item_existente['quantidade']}."
        else:
            conta_encontrada["brainrots"].append(novo_item)
            msg = f"✅ Adicionado {quantidade}x `{nome_lucky_block}` ({cor_selecionada}) ao estoque."

        await interaction.followup.send(msg, ephemeral=True)

        # Atualiza o canal e a mensagem correspondente no Discord
        if interaction.guild:
            await atualizar_canal_da_conta(interaction.guild, conta_encontrada)

        salvar_contas(data)


class ItemTypeSelect(discord.ui.Select):
    def __init__(self, nick_estoque: str):
        self.nick_estoque = nick_estoque
        options = [
            discord.SelectOption(label="Brainrot", description="Adicionar um item com renda.", emoji="🧠"),
            discord.SelectOption(label="Lucky Block", description="Adicionar uma caixa surpresa .", emoji="📦"),
            discord.SelectOption(label="Rebirth", description="Adicionar conta para dar rebirth.", emoji="🔄")
        ]
        super().__init__(placeholder="Selecione o tipo de item para adicionar...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        selected_type = self.values[0]
        if selected_type == "Brainrot":
            view = AddBrainrotView(nick_estoque=self.nick_estoque)
            await interaction.response.edit_message(content=f"Adicionando **Brainrot** para **{self.nick_estoque}**:", view=view)
        elif selected_type == "Lucky Block":
            view = AddLuckyBlockView(nick_estoque=self.nick_estoque)
            await interaction.response.edit_message(content=f"Adicionando **Lucky Block** para **{self.nick_estoque}**:", view=view)
        elif selected_type == "Rebirth":
            await self.processar_conta_rebirth(interaction)

    async def processar_conta_rebirth(self, interaction: discord.Interaction):
        """Processa a adição de uma conta rebirth."""
        nick_estoque = self.nick_estoque
        
        # Primeiro, busca a conta nas contas normais
        data = ler_contas()
        conta_encontrada = next((c for c in data.get("contas", []) if c["nick"].lower() == nick_estoque.lower()), None)
        
        if not conta_encontrada:
            await interaction.response.edit_message(
                content=f"❌ Conta `{nick_estoque}` não encontrada no estoque normal.",
                view=None
            )
            return
        
        # Verifica se a conta já está no rebirth
        data_rebirth = ler_contas_rebirth()
        conta_rebirth_existente = next((c for c in data_rebirth.get("contas_rebirth", []) if c["nick"].lower() == nick_estoque.lower()), None)
        
        if conta_rebirth_existente:
            await interaction.response.edit_message(
                content=f"❌ A conta `{nick_estoque}` já está no sistema de rebirth.",
                view=None
            )
            return
        
        # Move a conta para o sistema rebirth
        conta_rebirth = {
            "id": max([c.get("id", 0) for c in data_rebirth.get("contas_rebirth", [])] + [0]) + 1,
            "nick": conta_encontrada["nick"],
            "senha": conta_encontrada["senha"],
            "email": conta_encontrada["email"],
            "tipo": "rebirth"
        }
        
        # Adiciona à lista de contas rebirth
        data_rebirth.get("contas_rebirth", []).append(conta_rebirth)
        salvar_contas_rebirth(data_rebirth)
        
        # Remove da lista de contas normais
        contas_atualizadas = [c for c in data.get("contas", []) if c.get("id") != conta_encontrada.get("id")]
        data["contas"] = contas_atualizadas
        salvar_contas(data)
        
        # Se existir canal Discord, agenda sua deleção
        if conta_encontrada.get("discord_channel_id"):
            adicionar_tarefa("deletar_canal", {"channel_id": conta_encontrada["discord_channel_id"]})
        
        # Cria novo canal Discord para a conta rebirth
        if interaction.guild:
            await atualizar_canal_conta_rebirth(interaction.guild, conta_rebirth)
            # Salva novamente para incluir os IDs do canal e mensagem
            data_rebirth["contas_rebirth"] = [c if c.get("id") != conta_rebirth["id"] else conta_rebirth for c in data_rebirth.get("contas_rebirth", [])]
            salvar_contas_rebirth(data_rebirth)
        
        await interaction.response.edit_message(
            content=f"✅ Conta `{nick_estoque}` movida para o sistema de **Rebirth**!\n"
                   f"🔄 Agora ela pode ser usada para vendas de rebirth.\n"
                   f"📺 Canal Discord criado automaticamente.",
            view=None
        )

class ItemTypeSelectView(discord.ui.View):
    """View inicial para selecionar entre Brainrot ou Lucky Block usando um dropdown."""
    def __init__(self, nick_estoque: str):
        super().__init__(timeout=300)
        self.add_item(ItemTypeSelect(nick_estoque))


class AddBrainrotView(discord.ui.View):
    """View que contém os menus para adicionar um brainrot, com paginação."""
    
    def __init__(self, nick_estoque: str):
        super().__init__(timeout=300)
        self.nick_estoque = nick_estoque
        self.current_page = 0
        self.items_per_page = 24

        # Guardar seleções
        self.selected_brainrot = None
        self.selected_cor = None
        self.selected_mutacoes = []

        # Componentes que não mudam
        self.cor_select = None
        self.mutacao_select = None

        # Inicializa a view
        self.update_view()

    def update_view(self):
        """Limpa e recria os componentes da view com base na página atual."""
        self.clear_items()

        # --- Paginação do Brainrot Select ---
        start_index = self.current_page * self.items_per_page
        end_index = start_index + self.items_per_page
        current_page_brainrots = BRAINROTS_DATA[start_index:end_index]
        total_pages = math.ceil(len(BRAINROTS_DATA) / self.items_per_page)

        # --- Recriar Componentes ---
        
        # 1. Brainrot Select (recriado a cada página)
        brainrot_options = [
            discord.SelectOption(label=b.get('nome', 'N/A'), value=b.get('nome'), emoji=get_first_emoji(b.get('emoji', '❓'))) 
            for b in current_page_brainrots
        ]
        self.brainrot_select = self.create_select(
            'brainrot', 
            brainrot_options, 
            f"1. Selecione o Brainrot (Pág. {self.current_page + 1}/{total_pages})...",
            self.selected_brainrot
        )
        self.add_item(self.brainrot_select)
        
        # 2. Cor Select (criado uma vez)
        if self.cor_select is None:
            cor_options = [
                discord.SelectOption(label=c.get('nome', 'N/A'), value=c.get('nome'), emoji=get_first_emoji(c.get('emoji', '❓'))) 
                for c in CORES_DATA
            ]
            self.cor_select = self.create_select('cor', cor_options, "2. Selecione a Cor...", self.selected_cor)
        self.add_item(self.cor_select)
        
        # 3. Mutação Select (criado uma vez, com multi-seleção)
        if self.mutacao_select is None:
            mutacao_options = [
                discord.SelectOption(label=m.get('nome', 'N/A'), value=m.get('nome'), emoji=get_first_emoji(m.get('emoji', '❓'))) 
                for m in MUTATIONS_DATA
            ]
            self.mutacao_select = self.create_select(
                'mutacao', 
                mutacao_options, 
                "3. Selecione as Mutações...", 
                self.selected_mutacoes,
                min_values=0,
                max_values=len(MUTATIONS_DATA)
            )
        self.add_item(self.mutacao_select)

        # 4. Botões de Paginação e Ação
        self.add_item(self.create_button("⬅️ Anterior", self.prev_page, row=3, disabled=(self.current_page == 0)))
        self.add_item(self.create_button("Próximo ➡️", self.next_page, row=3, disabled=(self.current_page >= total_pages - 1)))
        self.add_item(self.create_button("4. Definir Quantidade e Adicionar", self.add_button_callback, style=discord.ButtonStyle.success, row=4))

    def create_select(self, select_type, options, placeholder, current_value, min_values=1, max_values=1):
        """Cria um componente Select e atribui um callback para armazenar o valor."""
        s = discord.ui.Select(placeholder=placeholder, options=options, min_values=min_values, max_values=max_values)
        
        # Define valor padrão
        if current_value:
            if isinstance(current_value, list):
                s.values = current_value
            else:
                s.values = [current_value]

        async def select_callback(interaction: discord.Interaction):
            if select_type == "brainrot":
                self.selected_brainrot = s.values[0] if s.values else None
            elif select_type == "cor":
                self.selected_cor = s.values[0] if s.values else None
            elif select_type == "mutacao":
                self.selected_mutacoes = s.values
            await interaction.response.defer()
        
        s.callback = select_callback
        return s

    def create_button(self, label, callback, style=discord.ButtonStyle.secondary, row=0, disabled=False):
        """Cria um botão com um callback."""
        btn = discord.ui.Button(label=label, style=style, row=row, disabled=disabled)
        btn.callback = callback
        return btn

    async def prev_page(self, interaction: discord.Interaction):
        if self.current_page > 0:
            self.current_page -= 1
        self.update_view()
        await interaction.response.edit_message(view=self)

    async def next_page(self, interaction: discord.Interaction):
        total_pages = math.ceil(len(BRAINROTS_DATA) / self.items_per_page)
        if self.current_page < total_pages - 1:
            self.current_page += 1
        self.update_view()
        await interaction.response.edit_message(view=self)
        
    async def add_button_callback(self, interaction: discord.Interaction):
        if not self.selected_brainrot or not self.selected_cor:
            await interaction.response.send_message("Você precisa selecionar um Brainrot e uma Cor.", ephemeral=True, delete_after=10)
            return

        modal = AddBrainrotModal(view=self)
        await interaction.response.send_modal(modal)


class AddLuckyBlockView(discord.ui.View):
    """View que contém os menus para adicionar um Lucky Block."""
    def __init__(self, nick_estoque: str):
        super().__init__(timeout=300)
        self.nick_estoque = nick_estoque

        # Menu para Lucky Blocks
        self.lucky_block_select = SilentSelect(
            placeholder="1. Selecione o Lucky Block...",
            options=[discord.SelectOption(label=lb.get('nome', 'N/A'), value=lb.get('nome'), emoji=get_first_emoji(lb.get('emoji', '❓'))) for lb in LUCKY_BLOCKS_DATA]
        )
        self.add_item(self.lucky_block_select)

        # Menu para Cores
        self.cor_select = SilentSelect(
            placeholder="2. Selecione a Cor...",
            options=[discord.SelectOption(label=cor.get('nome', 'N/A'), value=cor.get('nome'), emoji=get_first_emoji(cor.get('emoji', '⚪'))) for cor in CORES_DATA]
        )
        self.add_item(self.cor_select)

    @discord.ui.button(label="3. Definir Quantidade e Adicionar", style=discord.ButtonStyle.success, row=4)
    async def add_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Validação: Garante que o Lucky Block e a cor foram selecionados
        if not self.lucky_block_select.values:
            await interaction.response.send_message("Você precisa selecionar um Lucky Block.", ephemeral=True, delete_after=10)
            return
        
        if not self.cor_select.values:
            await interaction.response.send_message("Você precisa selecionar uma Cor.", ephemeral=True, delete_after=10)
            return

        modal = AddLuckyBlockModal(view=self)
        await interaction.response.send_modal(modal)

# --- Funções de Cálculo ---

def formatar_numero(n, for_channel_name=False):
    """Formata números grandes para uma leitura mais fácil (ex: 1.5B, 250M, 120K)."""
    if n >= 1_000_000_000:
        text = f"{n / 1_000_000_000:.2f}B".replace(".00", "")
    elif n >= 1_000_000:
        text = f"{n / 1_000_000:.2f}M".replace(".00", "")
    elif n >= 1_000:
        text = f"{n / 1_000:.2f}K".replace(".00", "")
    else:
        text = str(n)
    
    if for_channel_name:
        return text.replace('.', 'ˌ')
    return text

def calcular_renda(nome_brainrot, nome_cor, nomes_mutacoes: list):
    renda_base = next((b.get('renda_base', 0) for b in BRAINROTS_DATA if b['nome'] == nome_brainrot), 0)
    mult_cor = next((c.get('multiplicador', 1) for c in CORES_DATA if c['nome'] == nome_cor), 1)
    
    mult_mutacao_total = 1.0
    for nome_mut in nomes_mutacoes:
        mult_mutacao_individual = next((m.get('multiplicador', 1) for m in MUTATIONS_DATA if m['nome'] == nome_mut), 1)
        mult_mutacao_total *= mult_mutacao_individual
        
    return renda_base * mult_cor * mult_mutacao_total

def calcular_renda_brainrot(nome_brainrot, cor, mutacoes):
    """Calcula a renda de um brainrot específico."""
    return calcular_renda(nome_brainrot, cor, mutacoes)

# --- Funções de Organização de Canais ---

def criar_embed_conta(conta: dict) -> discord.Embed:
    """Cria um embed com os detalhes completos de uma conta de estoque."""
    embed = discord.Embed(
        title="📦 Detalhes da Conta",
        color=EMBED_COLOR
    )

    # Organiza as credenciais em campos inline para um layout mais compacto
    embed.add_field(name="👤 Nick", value=f"`{conta['nick']}`", inline=True)
    embed.add_field(name="📧 Email", value=f"`{conta.get('email', 'N/A')}`", inline=True)
    embed.add_field(name="🔑 Senha", value=f"`{conta.get('senha', 'N/A')}`", inline=True)

    itens_na_conta = conta.get('brainrots', [])
    total_quantidade_geral = 0
    renda_total_conta = 0

    if not itens_na_conta:
        embed.add_field(name="\\u200b", value="\\u200b", inline=False)
        embed.add_field(name="🛒 Itens na Conta:", value="_Esta conta de estoque está vazia._", inline=False)
    else:
        # Adiciona um título para a seção de itens, quebrando a linha dos campos inline.
        embed.add_field(name="🛒 Itens na Conta:", value="\\u200b", inline=False)
        for item in itens_na_conta:
            # Coleta de dados do item
            nome_item = item['nome']
            quantidade = item.get('quantidade', 0)
            total_quantidade_geral += quantidade

            # Verifica se é um Lucky Block
            if item.get('is_lucky_block', False):
                # Lucky Block - busca emoji e tipo
                lucky_block_info = next((lb for lb in LUCKY_BLOCKS_DATA if lb.get('nome') == nome_item), {})
                item_emoji_text = lucky_block_info.get('emoji', '📦')
                tipo = item.get('tipo', 'Unknown')
                cor = item.get('cor', 'Normal')
                
                # Busca emoji da cor
                cor_emoji_text = next((c.get('emoji', '⚪') for c in CORES_DATA if c.get('nome') == cor), '⚪')
                
                field_value_lines = [
                    f"> **Quantidade:** `{quantidade}`",
                    f"> **Tipo:** `{tipo}`",
                    f"> **Cor:** {get_first_emoji(cor_emoji_text)} `{cor}`",
                    f"> **Renda Individual:** `N/A (Lucky Block)`"
                ]
                
                field_value = "\n".join(field_value_lines)
                
                # Adiciona campo para Lucky Block
                embed.add_field(
                    name=f"{get_first_emoji(item_emoji_text)} {nome_item}",
                    value=field_value,
                    inline=False
                )
            else:
                # Brainrot normal - lógica existente
                cor = item['cor']
                mutacoes = item.get('mutacoes', [])

                # Busca de emojis e formatação de texto
                brainrot_emoji_text = next((b.get('emoji', '❓') for b in BRAINROTS_DATA if b.get('nome') == nome_item), '❓')
                cor_emoji_text = next((c.get('emoji', '⚪') for c in CORES_DATA if c.get('nome') == cor), '⚪')
                mutacoes_selecionadas = item.get('mutacoes', [])
                mutacoes_emojis_text = [next((m.get('emoji', '') for m in MUTATIONS_DATA if m['nome'] == mut_nome), '') for mut_nome in mutacoes_selecionadas]
                mutacoes_emojis_str = "".join([get_first_emoji(e) for e in mutacoes_emojis_text if e])
                
                # Cálculos de renda
                renda_individual = calcular_renda_brainrot(nome_item, cor, mutacoes)
                renda_total_item = renda_individual * quantidade
                renda_total_conta += renda_total_item

                # Construção do valor do campo para este item
                field_value_lines = [
                    f"> **Quantidade:** `{quantidade}`",
                    f"> **Cor:** {get_first_emoji(cor_emoji_text)} `{cor}`"
                ]

                if mutacoes_selecionadas:
                    mutacoes_str = ", ".join(mutacoes_selecionadas)
                    field_value_lines.append(f"> **Mutações:** `{mutacoes_emojis_str} {mutacoes_str}`")
                
                field_value_lines.append(f"> **Renda Individual:** `${formatar_numero(renda_individual)}/s`")
                
                field_value = "\n".join(field_value_lines)

                # Adiciona um campo para cada tipo de item
                embed.add_field(
                        name=f"{get_first_emoji(brainrot_emoji_text)} {nome_item}",
                    value=field_value,
                    inline=False
                )
        
        # --- Bloco de Resumo ---
        
        # Adiciona um separador para o resumo
        embed.add_field(name="\\u200b", value="\\u200b", inline=False)
        summary_value = (
            f"> **Total de Itens na Conta:** `{total_quantidade_geral}`\n"
            f"> **Renda Total da Conta:** `${formatar_numero(renda_total_conta)}/s`"
        )
        embed.add_field(name="📈 Resumo da Conta", value=summary_value, inline=False)

    embed.set_footer(text=f"ID da Conta: {conta.get('id', 'N/A')}")
    return embed


class ManageAccountView(discord.ui.View):
    """View persistente com botões para gerenciar uma conta."""
    def __init__(self):
        super().__init__(timeout=None) # Garante que a view seja persistente

    async def find_conta_from_interaction(self, interaction: discord.Interaction) -> dict | None:
        """Encontra a conta correspondente ao canal da interação (específica, mista, rebirth ou evento)."""
        # Primeiro, tenta encontrar em contas específicas
        data = ler_contas()
        conta_encontrada = next((c for c in data.get("contas", []) if c.get("discord_channel_id") == interaction.channel_id), None)
        
        if conta_encontrada:
            conta_encontrada["_tipo"] = "especifica"  # Marca o tipo para uso posterior
            return conta_encontrada
        
        # Se não encontrou, tenta em contas mistas
        data_mistas = ler_contas_mistas()
        conta_mista = next((c for c in data_mistas.get("contas_mistas", []) if c.get("discord_channel_id") == interaction.channel_id), None)
        
        if conta_mista:
            conta_mista["_tipo"] = "mista"  # Marca o tipo para uso posterior
            return conta_mista
        
        # Se não encontrou, tenta em contas rebirth
        data_rebirth = ler_contas_rebirth()
        conta_rebirth = next((c for c in data_rebirth.get("contas_rebirth", []) if c.get("discord_channel_id") == interaction.channel_id), None)
        
        if conta_rebirth:
            conta_rebirth["_tipo"] = "rebirth"  # Marca o tipo para uso posterior
            return conta_rebirth
        
        # Se não encontrou, tenta em contas de evento
        data_evento = ler_contas_evento()
        conta_evento = next((c for c in data_evento.get("contas_evento", []) if c.get("discord_channel_id") == interaction.channel_id), None)
        
        if conta_evento:
            conta_evento["_tipo"] = "evento"  # Marca o tipo para uso posterior
            return conta_evento
            
        await interaction.response.send_message("❌ Não foi possível encontrar a conta associada a este canal. Talvez ela tenha sido removida.", ephemeral=True, delete_after=10)
        return None

    @discord.ui.button(label="Adicionar Item", style=discord.ButtonStyle.success, emoji="➕", custom_id="manage_account:add_item")
    async def add_item_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        conta = await self.find_conta_from_interaction(interaction)
        if not conta:
            return
        
        # Verifica se é uma conta mista
        if conta.get("_tipo") == "mista":
            await interaction.response.send_message(
                "ℹ️ **Esta é uma conta mista** - ela já contém brainrots pré-definidos conforme a faixa configurada.\n"
                "Para modificar contas mistas, use os comandos `/remove` ou `/add conta_mista`.", 
                ephemeral=True
            )
            return
        
        # Verifica se é uma conta rebirth
        if conta.get("_tipo") == "rebirth":
            await interaction.response.send_message(
                "ℹ️ **Esta é uma conta rebirth** - ela não precisa de itens adicionais.\n"
                "Contas rebirth são usadas diretamente para vendas de rebirth.\n"
                "Use `/remove conta` se quiser remover esta conta do sistema.", 
                ephemeral=True
            )
            return
        
        # Verifica se é uma conta de evento
        if conta.get("_tipo") == "evento":
            await interaction.response.send_message(
                "ℹ️ **Esta é uma conta de evento** - ela contém apenas Bombardiro Crocodilo.\n"
                "Contas de evento são pré-configuradas e não podem ser modificadas.\n"
                "Use `/remove conta` se quiser remover esta conta inteira do sistema.", 
                ephemeral=True
            )
            return
        
        view = ItemTypeSelectView(nick_estoque=conta["nick"])
        await interaction.response.send_message(f"Selecione o tipo de item para **{conta['nick']}**:", view=view, ephemeral=True)

    @discord.ui.button(label="Remover Item", style=discord.ButtonStyle.primary, emoji="➖", custom_id="manage_account:remove_item")
    async def remove_item_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        conta = await self.find_conta_from_interaction(interaction)
        if not conta:
            return
        
        # Verifica se é uma conta mista
        if conta.get("_tipo") == "mista":
            await interaction.response.send_message(
                "ℹ️ **Esta é uma conta mista** - ela já contém brainrots pré-definidos conforme a faixa configurada.\n"
                "Para remover contas mistas, use o comando `/remove conta` especificando o nick.", 
                ephemeral=True
            )
            return
        
        # Verifica se é uma conta rebirth
        if conta.get("_tipo") == "rebirth":
            await interaction.response.send_message(
                "ℹ️ **Esta é uma conta rebirth** - ela não possui itens individuais para remover.\n"
                "Use `/remove conta` se quiser remover esta conta inteira do sistema.", 
                ephemeral=True
            )
            return
        
        # Verifica se é uma conta de evento
        if conta.get("_tipo") == "evento":
            await interaction.response.send_message(
                "ℹ️ **Esta é uma conta de evento** - ela não possui itens individuais para remover.\n"
                "Use `/remove conta` se quiser remover esta conta inteira do sistema.", 
                ephemeral=True
            )
            return
        
        if not conta.get("brainrots"):
            await interaction.response.send_message(f"ℹ️ A conta `{conta['nick']}` não possui itens para remover.", ephemeral=True)
            return

        view = RemoveItemView(nick_estoque=conta["nick"], items=conta["brainrots"])
        await interaction.response.send_message("Selecione o item que deseja remover:", view=view, ephemeral=True)


def get_renda_tier(renda_total: int) -> dict | None:
    """Encontra a faixa de renda correspondente."""
    for tier in RENDA_TIERS_DATA:
        if tier["min"] <= renda_total <= tier["max"]:
            return tier
    return None

def slugify(text: str) -> str:
    """Converte uma string para um formato de nome de canal do Discord."""
    text = text.lower().replace(" ", "-")
    return "".join(c for c in text if c.isalnum() or c == "-")

async def atualizar_canal_da_conta(guild: discord.Guild, conta: dict):
    """Cria ou atualiza o canal e a mensagem de status de uma conta no Discord."""
    nick = conta.get("nick", "conta-desconhecida")
    itens = conta.get("brainrots", [])
    channel_id = conta.get("discord_channel_id")
    
    # --- 1. Determinar o estado desejado (Categoria e Nome do Canal) ---
    is_pure = len(itens) == 1 and not itens[0].get("mutacoes") if itens else False
    is_lucky_block_only = len(itens) == 1 and itens[0].get("is_lucky_block", False) if itens else False
    
    desired_category_name = ""
    desired_channel_name = ""
    desired_channel_topic = ""

    if is_lucky_block_only:
        # Conta pura com apenas Lucky Block
        item = itens[0]
        lucky_block_nome = item["nome"]
        tipo = item.get("tipo", "Unknown")
        
        lucky_block_info = next((lb for lb in LUCKY_BLOCKS_DATA if lb.get('nome') == lucky_block_nome), {})
        canal_emoji = lucky_block_info.get('canal_emoji', '📦🪽')
        
        desired_category_name = f"Lucky Block {tipo}"
        desired_channel_name = f"〔{canal_emoji}〕{slugify(nick)}"
        desired_channel_topic = f"Conta pura com {lucky_block_nome} ({tipo})."
    
    elif is_pure:
        # Conta pura com brainrot normal
        item = itens[0]
        brainrot_nome = item["nome"]
        cor_nome = item["cor"]
        
        brainrot_info = next((b for b in BRAINROTS_DATA if b.get('nome') == brainrot_nome), {})
        cor_info = next((c for c in CORES_DATA if c.get('nome') == cor_nome), {})
        
        brainrot_emoji = get_first_emoji(brainrot_info.get('emoji', '❓'))
        cor_emoji = get_first_emoji(cor_info.get('emoji', '⚪'))

        desired_category_name = brainrot_nome
        desired_channel_name = f"〔{brainrot_emoji}・{cor_emoji}〕{slugify(nick)}"
        desired_channel_topic = f"Conta pura com {brainrot_nome} ({cor_nome})."
    
    else: # Conta Mista (ou vazia)
        # Calcula renda total apenas para brainrots (Lucky Blocks não têm renda)
        renda_total = sum(calcular_renda(i['nome'], i['cor'], i.get('mutacoes', [])) * i.get('quantidade', 1) 
                         for i in itens if not i.get('is_lucky_block', False))
        
        desired_category_name = "Contas Mistas"
        
        # Nome do canal para contas mistas agora inclui a renda
        renda_formatada = formatar_numero(renda_total, for_channel_name=True)
        desired_channel_name = f"〔${renda_formatada}〕{slugify(nick)}"

        if not itens:
            desired_channel_topic = "Esta conta está vazia."
        else:
            tier = get_renda_tier(renda_total)
            if tier:
                # Tópico do canal agora contém a informação de renda
                desired_channel_topic = f"Faixa: {tier.get('nome_faixa')} | Renda Total: ${formatar_numero(renda_total)}/s"
            else:
                # Tópico padrão para contas mistas sem tier
                desired_channel_topic = "Renda total não se encaixa em nenhuma faixa."


    # --- 2. Preparar Embed e View ---
    embed = criar_embed_conta(conta)
    view = ManageAccountView()
    
    try:
        channel_id = conta.get("discord_channel_id")
        channel = guild.get_channel(channel_id) if channel_id else None

        # Garante que a categoria de destino exista
        target_category = discord.utils.get(guild.categories, name=desired_category_name)
        if not target_category:
            target_category = await guild.create_category(name=desired_category_name)
        
        # --- 3. Lógica de Recriação vs. Atualização ---
        # Para evitar rate limits, o canal é recriado se o nome ou a categoria mudarem.

        should_recreate = False
        if not channel or not isinstance(channel, discord.TextChannel):
            should_recreate = True # Canal não existe, precisa ser criado
        elif channel.name != desired_channel_name or channel.category_id != target_category.id:
            should_recreate = True # Canal precisa ser renomeado ou movido, então recriamos

        if should_recreate:
            # Se o canal antigo existe, deleta primeiro
            if channel:
                try:
                    await channel.delete(reason="Recriando canal com informações atualizadas.")
                    print(f"[CANAL] Canal antigo '{channel.name}' deletado para recriação.")
                except (discord.Forbidden, discord.NotFound) as e:
                    print(f"[AVISO] Não foi possível deletar o canal antigo '{channel.name}': {e}")
            
            # Cria o novo canal
            new_channel = await guild.create_text_channel(
                name=desired_channel_name, 
                category=target_category, 
                topic=desired_channel_topic
            )
            new_message = await new_channel.send(embed=embed, view=view)
            
            # Atualiza os IDs na conta
            conta["discord_channel_id"] = new_channel.id
            conta["discord_message_id"] = new_message.id
            print(f"[CANAL] Canal '{desired_channel_name}' recriado para a conta '{nick}'.")

        else: # O canal já existe e não precisa ser recriado
            # Garante que estamos lidando com um canal de texto antes de prosseguir
            if isinstance(channel, discord.TextChannel):
                # Apenas atualiza o tópico se necessário
                if channel.topic != desired_channel_topic:
                    await channel.edit(topic=desired_channel_topic)
                
                # E atualiza a mensagem
                message_id = conta.get("discord_message_id")
                if message_id:
                    try:
                        message = await channel.fetch_message(message_id)
                        await message.edit(embed=embed, view=view)
                    except discord.NotFound:
                        new_message = await channel.send(embed=embed, view=view)
                        conta["discord_message_id"] = new_message.id
                else:
                    new_message = await channel.send(embed=embed, view=view)
                    conta["discord_message_id"] = new_message.id

    except discord.Forbidden:
        print(f"[ERRO DE PERMISSÃO] O bot não tem permissão para gerenciar canais/mensagens no servidor '{guild.name}'.")
    except Exception as e:
        print(f"[ERRO INESPERADO] Falha ao atualizar canal para a conta {nick}: {e}")

async def atualizar_canal_conta_mista(guild: discord.Guild, conta_mista: dict):
    """Cria ou atualiza o canal de uma conta mista no Discord."""
    nick = conta_mista.get("nick", "conta-mista-desconhecida")
    produto = conta_mista.get("produto_misto", {})
    faixa = produto.get("faixa", "Faixa Desconhecida")
    quantidade = produto.get("quantidade", 0)
    channel_id = conta_mista.get("discord_channel_id")
    
    # Nome e configuração do canal para conta mista
    desired_category_name = "Contas Mistas"
    faixa_formatada = faixa.lower().replace('-', '˗')  # Usa hífen especial
    desired_channel_name = f"〔🎁〕{slugify(nick)}「{faixa_formatada}」"
    desired_channel_topic = f"Conta mista: {quantidade}x brainrots ({faixa})"
    
    # Embed específico para conta mista
    embed = discord.Embed(
        title="🎁 Conta Mista",
        color=0x3498db
    )
    
    embed.add_field(name="👤 Nick", value=f"`{conta_mista['nick']}`", inline=True)
    embed.add_field(name="📧 Email", value=f"`{conta_mista.get('email', 'N/A')}`", inline=True)
    embed.add_field(name="🔑 Senha", value=f"`{conta_mista.get('senha', 'N/A')}`", inline=True)
    
    embed.add_field(name="🎯 Faixa de Renda", value=f"`{faixa}`", inline=True)
    embed.add_field(name="🔢 Quantidade", value=f"`{quantidade} brainrots`", inline=True)
    embed.add_field(name="💰 Tipo", value="`Produtos Mistos`", inline=True)
    
    # View para gerenciamento (pode ser adaptada depois)
    view = ManageAccountView()
    
    try:
        channel = guild.get_channel(channel_id) if channel_id else None

        # Garante que a categoria de destino exista
        target_category = discord.utils.get(guild.categories, name=desired_category_name)
        if not target_category:
            target_category = await guild.create_category(name=desired_category_name)
        
        should_recreate = False
        if not channel or not isinstance(channel, discord.TextChannel):
            should_recreate = True
        elif channel.name != desired_channel_name or channel.category_id != target_category.id:
            should_recreate = True

        if should_recreate:
            # Deleta canal antigo se existir
            if channel:
                try:
                    await channel.delete(reason="Recriando canal de conta mista.")
                    print(f"[CANAL MISTO] Canal antigo '{channel.name}' deletado para recriação.")
                except (discord.Forbidden, discord.NotFound) as e:
                    print(f"[AVISO] Não foi possível deletar o canal antigo '{channel.name}': {e}")
            
            # Cria novo canal
            new_channel = await guild.create_text_channel(
                name=desired_channel_name, 
                category=target_category, 
                topic=desired_channel_topic
            )
            new_message = await new_channel.send(embed=embed, view=view)
            
            # Atualiza os IDs na conta mista
            conta_mista["discord_channel_id"] = new_channel.id
            conta_mista["discord_message_id"] = new_message.id
            print(f"[CANAL MISTO] Canal '{desired_channel_name}' criado para a conta mista '{nick}'.")

        else:
            # Atualiza canal existente
            if isinstance(channel, discord.TextChannel):
                if channel.topic != desired_channel_topic:
                    await channel.edit(topic=desired_channel_topic)
                
                message_id = conta_mista.get("discord_message_id")
                if message_id:
                    try:
                        message = await channel.fetch_message(message_id)
                        await message.edit(embed=embed, view=view)
                    except discord.NotFound:
                        new_message = await channel.send(embed=embed, view=view)
                        conta_mista["discord_message_id"] = new_message.id
                else:
                    new_message = await channel.send(embed=embed, view=view)
                    conta_mista["discord_message_id"] = new_message.id

    except discord.Forbidden:
        print(f"[ERRO DE PERMISSÃO] O bot não tem permissão para gerenciar canais no servidor '{guild.name}'.")
    except Exception as e:
        print(f"[ERRO INESPERADO] Falha ao atualizar canal para a conta mista {nick}: {e}")

async def atualizar_canal_conta_rebirth(guild: discord.Guild, conta_rebirth: dict):
    """Cria ou atualiza o canal de uma conta rebirth no Discord."""
    nick = conta_rebirth.get("nick", "conta-rebirth-desconhecida")
    channel_id = conta_rebirth.get("discord_channel_id")
    
    # Nome e configuração do canal para conta rebirth
    desired_category_name = "Contas Rebirth"
    desired_channel_name = f"〔🔄〕{slugify(nick)}"
    desired_channel_topic = f"Conta para rebirth - Nick: {nick}"
    
    # Embed específico para conta rebirth
    embed = discord.Embed(
        title="🔄 Conta Rebirth",
        color=0x3498db
    )
    
    embed.add_field(name="👤 Nick", value=f"`{conta_rebirth['nick']}`", inline=True)
    embed.add_field(name="📧 Email", value=f"`{conta_rebirth.get('email', 'N/A')}`", inline=True)
    embed.add_field(name="🔑 Senha", value=f"`{conta_rebirth.get('senha', 'N/A')}`", inline=True)
    
    # View sem botões para contas rebirth
    view = discord.ui.View(timeout=None)
    
    try:
        channel = guild.get_channel(channel_id) if channel_id else None

        # Garante que a categoria de destino exista
        target_category = discord.utils.get(guild.categories, name=desired_category_name)
        if not target_category:
            target_category = await guild.create_category(name=desired_category_name)
        
        should_recreate = False
        if not channel or not isinstance(channel, discord.TextChannel):
            should_recreate = True
        elif channel.name != desired_channel_name or channel.category_id != target_category.id:
            should_recreate = True

        if should_recreate:
            # Deleta canal antigo se existir
            if channel:
                try:
                    await channel.delete(reason="Recriando canal de conta rebirth.")
                    print(f"[CANAL REBIRTH] Canal antigo '{channel.name}' deletado para recriação.")
                except (discord.Forbidden, discord.NotFound) as e:
                    print(f"[AVISO] Não foi possível deletar o canal antigo '{channel.name}': {e}")
            
            # Cria novo canal
            new_channel = await guild.create_text_channel(
                name=desired_channel_name, 
                category=target_category, 
                topic=desired_channel_topic
            )
            new_message = await new_channel.send(embed=embed, view=view)
            
            # Atualiza os IDs na conta rebirth
            conta_rebirth["discord_channel_id"] = new_channel.id
            conta_rebirth["discord_message_id"] = new_message.id
            print(f"[CANAL REBIRTH] Canal '{desired_channel_name}' criado para a conta rebirth '{nick}'.")

        else:
            # Atualiza canal existente
            if isinstance(channel, discord.TextChannel):
                if channel.topic != desired_channel_topic:
                    await channel.edit(topic=desired_channel_topic)
                
                message_id = conta_rebirth.get("discord_message_id")
                if message_id:
                    try:
                        message = await channel.fetch_message(message_id)
                        await message.edit(embed=embed, view=view)
                    except discord.NotFound:
                        new_message = await channel.send(embed=embed, view=view)
                        conta_rebirth["discord_message_id"] = new_message.id
                else:
                    new_message = await channel.send(embed=embed, view=view)
                    conta_rebirth["discord_message_id"] = new_message.id

    except discord.Forbidden:
        print(f"[ERRO DE PERMISSÃO] O bot não tem permissão para gerenciar canais no servidor '{guild.name}'.")
    except Exception as e:
        print(f"[ERRO INESPERADO] Falha ao atualizar canal para a conta rebirth {nick}: {e}")

async def atualizar_canal_conta_evento(guild: discord.Guild, conta_evento: dict):
    """Cria ou atualiza o canal de uma conta de evento no Discord."""
    nick = conta_evento.get("nick", "conta-evento-desconhecida")
    channel_id = conta_evento.get("discord_channel_id")
    
    # Nome e configuração do canal para conta de evento
    desired_category_name = "Contas de Evento"
    desired_channel_name = f"〔🐊🎊〕{slugify(nick)}"
    desired_channel_topic = f"Conta de evento - Nick: {nick} | Bombardiro Crocodilo"
    
    # Embed específico para conta de evento
    embed = discord.Embed(
        title="🎊 Conta de Evento",
        color=0xFF6B35  # Cor laranja para eventos
    )
    
    embed.add_field(name="👤 Nick", value=f"`{conta_evento['nick']}`", inline=True)
    embed.add_field(name="📧 Email", value=f"`{conta_evento.get('email', 'N/A')}`", inline=True)
    embed.add_field(name="🔑 Senha", value=f"`{conta_evento.get('senha', 'N/A')}`", inline=True)
    
    # Informações sobre o brainrot de evento
    brainrot_evento = conta_evento.get("brainrot_evento", {})
    quantidade = brainrot_evento.get("quantidade", 0)
    
    embed.add_field(name="🐊 Brainrot de Evento", value="`Bombardiro Crocodilo`", inline=True)
    embed.add_field(name="🔢 Quantidade", value=f"`{quantidade}x`", inline=True)
    embed.add_field(name="🎊 Tipo", value="`EVENTO`", inline=True)
    
    # View para gerenciamento (sem botões para contas de evento)
    view = discord.ui.View(timeout=None)
    
    try:
        channel = guild.get_channel(channel_id) if channel_id else None

        # Garante que a categoria de destino exista
        target_category = discord.utils.get(guild.categories, name=desired_category_name)
        if not target_category:
            target_category = await guild.create_category(name=desired_category_name)
        
        should_recreate = False
        if not channel or not isinstance(channel, discord.TextChannel):
            should_recreate = True
        elif channel.name != desired_channel_name or channel.category_id != target_category.id:
            should_recreate = True

        if should_recreate:
            # Deleta canal antigo se existir
            if channel:
                try:
                    await channel.delete(reason="Recriando canal de conta de evento.")
                    print(f"[CANAL EVENTO] Canal antigo '{channel.name}' deletado para recriação.")
                except (discord.Forbidden, discord.NotFound) as e:
                    print(f"[AVISO] Não foi possível deletar o canal antigo '{channel.name}': {e}")
            
            # Cria novo canal
            new_channel = await guild.create_text_channel(
                name=desired_channel_name, 
                category=target_category, 
                topic=desired_channel_topic
            )
            new_message = await new_channel.send(embed=embed, view=view)
            
            # Atualiza os IDs na conta de evento
            conta_evento["discord_channel_id"] = new_channel.id
            conta_evento["discord_message_id"] = new_message.id
            print(f"[CANAL EVENTO] Canal '{desired_channel_name}' criado para a conta de evento '{nick}'.")

        else:
            # Atualiza canal existente
            if isinstance(channel, discord.TextChannel):
                if channel.topic != desired_channel_topic:
                    await channel.edit(topic=desired_channel_topic)
                
                message_id = conta_evento.get("discord_message_id")
                if message_id:
                    try:
                        message = await channel.fetch_message(message_id)
                        await message.edit(embed=embed, view=view)
                    except discord.NotFound:
                        new_message = await channel.send(embed=embed, view=view)
                        conta_evento["discord_message_id"] = new_message.id
                else:
                    new_message = await channel.send(embed=embed, view=view)
                    conta_evento["discord_message_id"] = new_message.id

    except discord.Forbidden:
        print(f"[ERRO DE PERMISSÃO] O bot não tem permissão para gerenciar canais no servidor '{guild.name}'.")
    except Exception as e:
        print(f"[ERRO INESPERADO] Falha ao atualizar canal para a conta de evento {nick}: {e}")

# --- Novo Processador de Tarefas ---

async def processar_tarefas_pendentes(client: discord.Client):
    """Verifica e processa tarefas da fila tarefas.json."""
    tarefas_data = ler_tarefas()
    tarefas_pendentes = tarefas_data.get("tarefas", [])

    if not tarefas_pendentes:
        return # Nenhuma tarefa a fazer

    print(f"[TAREFAS] Encontradas {len(tarefas_pendentes)} tarefas pendentes. Processando...")

    tarefas_restantes = []
    for tarefa in tarefas_pendentes:
        tipo = tarefa.get("tipo")
        dados = tarefa.get("dados")
        
        try:
            if tipo == "deletar_canal":
                channel_id = dados.get("channel_id")
                if channel_id:
                    # Usamos o client para encontrar o canal em qualquer servidor que o bot esteja
                    channel = client.get_channel(channel_id)
                    if channel:
                        canal_nome = channel.name
                        await channel.delete(reason="Canal de conta vendida deletado pelo gerenciador.")
                        print(f"[TAREFAS] ✅ Canal '{canal_nome}' (ID: {channel_id}) deletado com sucesso.")
                    else:
                        print(f"[TAREFAS] ⚠️ Aviso: Canal {channel_id} não encontrado. Pode já ter sido deletado.")
                else:
                    print("[TAREFAS] ❌ Erro: Tarefa 'deletar_canal' sem 'channel_id'.")
            
            # Se a tarefa foi processada com sucesso (ou era inválida), ela não é adicionada
            # à lista de tarefas restantes.
            
        except discord.Forbidden:
            print(f"[TAREFAS] ❌ Erro de permissão ao tentar deletar o canal {dados.get('channel_id')}. A tarefa será mantida para nova tentativa.")
            tarefas_restantes.append(tarefa) # Mantém a tarefa na fila se houver erro de permissão
        except Exception as e:
            print(f"[TAREFAS] ❌ Erro inesperado ao processar tarefa '{tipo}': {e}")
            # Dependendo do erro, você pode decidir se quer manter a tarefa ou não.
            # Por segurança, vamos mantê-la por enquanto.
            tarefas_restantes.append(tarefa)

    # Salva apenas as tarefas que falharam em serem processadas
    tarefas_data["tarefas"] = tarefas_restantes
    salvar_tarefas(tarefas_data)


# --- Funções do Sistema de Vendas GGMAX ---

async def renovar_access_token():
    """Renova o token de acesso da API da GGMAX."""
    global GGMAX_TOKEN, GGMAX_TOKEN_EXP
    
    refresh_token = CONFIG_DATA.get("GGMAX_REFRESH_TOKEN")
    if not refresh_token:
        print("[GGMAX] Token de refresh não encontrado no config.json")
        return False
    
    url = "https://ggmax.com.br/api/auth/refresh-token"
    payload = {"refresh_token": refresh_token}
    headers = {"Content-Type": "application/json"}
    
    try:
        scraper = cloudscraper.create_scraper()
        resp = scraper.post(url, json=payload, headers=headers)
        if resp.status_code == 200 and resp.json().get("success"):
            GGMAX_TOKEN = resp.json()["data"]["token"]
            payload_part = GGMAX_TOKEN.split(".")[1]
            payload_part += '=' * (-len(payload_part) % 4)
            GGMAX_TOKEN_EXP = json.loads(base64.urlsafe_b64decode(payload_part)).get("exp", 0)
            print(f"[GGMAX] ✅ Token de acesso renovado!")
            return True
        print(f"[GGMAX] ❌ Falha ao renovar token: {resp.status_code}")
        return False
    except Exception as e:
        print(f"[GGMAX] ❌ Erro ao renovar token: {e}")
        return False

async def token_esta_expirando():
    """Verifica se o token precisa ser renovado."""
    return GGMAX_TOKEN is None or (GGMAX_TOKEN_EXP - time.time() < 120)

async def enviar_mensagem_ggmax(order_code, mensagem):
    """Envia uma mensagem para o chat de um pedido na GGMAX."""
    if await token_esta_expirando():
        if not await renovar_access_token():
            return False
    
    url = f"https://ggmax.com.br/api/orders/{order_code}/chat-items"
    payload = {"temp_id": str(int(time.time() * 1000)), "content": mensagem}
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {GGMAX_TOKEN}"}
    
    try:
        scraper = cloudscraper.create_scraper()
        response = scraper.post(url, json=payload, headers=headers)
        print(f"[GGMAX API] Envio mensagem - Status: {response.status_code}")
        return response.status_code == 200
    except Exception as e:
        print(f"[GGMAX API] Erro ao enviar mensagem: {e}")
        return False

async def marcar_pedido_entregue(order_code):
    """Marca um pedido como entregue na GGMAX."""
    if await token_esta_expirando():
        if not await renovar_access_token():
            return False
    
    url = f"https://ggmax.com.br/api/orders/{order_code}/mark-as-delivered"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {GGMAX_TOKEN}"}
    
    try:
        scraper = cloudscraper.create_scraper()
        response = scraper.post(url, headers=headers)
        print(f"[GGMAX API] Marcar entregue - Status: {response.status_code}")
        return response.status_code == 200
    except Exception as e:
        print(f"[GGMAX API] Erro ao marcar como entregue: {e}")
        return False

async def avaliar_cliente(order_code):
    """Avalia o cliente positivamente na GGMAX."""
    if await token_esta_expirando():
        if not await renovar_access_token():
            return False
    
    url = f"https://ggmax.com.br/api/orders/{order_code}/user-reviews"
    payload = {
        "message": "🌟 Cliente nota 10! Obrigado por escolher a Porkin Store para seus Brainrots. Espero te atender novamente! 😄 ",
        "review_type": "positive"
    }
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {GGMAX_TOKEN}"}
    
    try:
        scraper = cloudscraper.create_scraper()
        response = scraper.post(url, json=payload, headers=headers)
        print(f"[GGMAX API] Avaliar cliente - Status: {response.status_code}")
        return response.status_code == 200
    except Exception as e:
        print(f"[GGMAX API] Erro ao avaliar cliente: {e}")
        return False

async def entregar_conta_especifica(codigo_pedido, item_nome_ggmax, cor_item, quantidade_total):
    """
    Processa a entrega de um ou mais itens específicos, buscando em várias contas se necessário.
    """
    print(f"[ENTREGA ESPECÍFICA] 🔍 Processando pedido {codigo_pedido} para '{item_nome_ggmax}' ({cor_item}) x{quantidade_total}...")
    
    data = ler_contas()
    contas = data.get("contas", [])
    
    # 1. Encontrar o nome do item no sistema por similaridade
    nomes_disponiveis = {b['nome'] for b in BRAINROTS_DATA}
    matches = difflib.get_close_matches(item_nome_ggmax, nomes_disponiveis, n=1, cutoff=0.8)
    
    nome_item_sistema = None
    if matches:
        nome_item_sistema = matches[0]
        if nome_item_sistema.lower() != item_nome_ggmax.lower():
            print(f"[ENTREGA ESPECÍFICA] ⚠️ Nome correspondido por similaridade: '{item_nome_ggmax}' -> '{nome_item_sistema}'")
    else:
        print(f"[ENTREGA ESPECÍFICA] ❌ Não foi encontrado um item similar a '{item_nome_ggmax}' no sistema.")
        # Mensagem para o cliente na GGMAX
        await enviar_mensagem_ggmax(codigo_pedido, f"Opa, vimos sua compra de {quantidade_total}x {item_nome_ggmax} ({cor_item}) e um vendedor já foi notificado!")
        return

    # 2. Encontrar contas que tenham o item até somar a quantidade necessária
    quantidade_restante = quantidade_total
    contas_para_entregar = []
    ids_contas_usadas = set()

    # Itera sobre as contas para encontrar o total necessário
    for conta in contas:
        if quantidade_restante <= 0:
            break
        
        for item in conta.get("brainrots", []):
            if (item.get("nome", "").lower() == nome_item_sistema.lower() and
                item.get("cor", "").lower() == cor_item.lower() and
                item.get("quantidade", 0) > 0 and
                conta.get("id") not in ids_contas_usadas):
                
                quantidade_a_usar = min(item["quantidade"], quantidade_restante)
                
                contas_para_entregar.append({
                    "id": conta["id"],
                    "nick": conta["nick"],
                    "senha": conta["senha"],
                    "email": conta["email"],
                    "quantidade_entregue": quantidade_a_usar,
                    "channel_id": conta.get("discord_channel_id")
                })
                
                quantidade_restante -= quantidade_a_usar
                ids_contas_usadas.add(conta["id"])
                
                # Se uma conta supriu todo o resto, paramos
                if quantidade_restante <= 0:
                    break
    
    # 3. Processar a entrega se o estoque for suficiente
    if quantidade_restante == 0:
        mensagem_entrega = f"Aqui estão os dados da sua conta:\n\n"
        for entrega in contas_para_entregar:
            mensagem_entrega += f"**CONTA ({entrega['quantidade_entregue']}x {nome_item_sistema}):**\n"
            mensagem_entrega += f"👤 Nick: {entrega['nick']}\n"
            mensagem_entrega += f"🔒 Senha: {entrega['senha']}\n"
            mensagem_entrega += f"📧 E-mail: {entrega['email']}\n\n"

        mensagem_entrega += "🌐 Site: mail.tm\nObs: O e-mail só será necessário se o Roblox pedir um código. A senha do e-mail é a mesma da conta.\n\nQualquer dúvida, só chamar! Deixe sua avaliação ⭐"

        sucesso_envio = await enviar_mensagem_ggmax(codigo_pedido, mensagem_entrega)

        if sucesso_envio:
            print(f"[ENTREGA] ✅ Mensagem de entrega para o pedido {codigo_pedido} enviada com sucesso!")
            
            # 4. Remover contas do estoque e agendar deleções
            contas_atualizadas = [c for c in contas if c.get("id") not in ids_contas_usadas]
            data["contas"] = contas_atualizadas
            salvar_contas(data)

            for entrega in contas_para_entregar:
                print(f"[ESTOQUE] ✅ Conta ID {entrega['id']} ('{entrega['nick']}') removida do estoque.")
                if entrega['channel_id']:
                    adicionar_tarefa("deletar_canal", {"channel_id": entrega['channel_id']})
                    print(f"[CANAL] 🗑️ Deleção do canal {entrega['channel_id']} agendada.")
            
            await marcar_pedido_entregue(codigo_pedido)
            await avaliar_cliente(codigo_pedido)
        else:
            print(f"[ENTREGA] ❌ Falha ao enviar mensagem de entrega para o pedido {codigo_pedido}.")
    else:
        print(f"[ENTREGA] ❌ Estoque insuficiente. Faltam {quantidade_restante} de '{nome_item_sistema}' ({cor_item})!")
        mensagem_sem_estoque = f"Opa, vimos sua compra de {quantidade_total}x {item_nome_ggmax} ({cor_item}) e um vendedor já foi notificado!"
        await enviar_mensagem_ggmax(codigo_pedido, mensagem_sem_estoque)

def encontrar_faixa_por_renda(renda_min, renda_max):
    """Encontra o nome da faixa no config que corresponde aos valores de renda."""
    for tier in RENDA_TIERS_DATA:
        if tier.get('min') == renda_min and tier.get('max') == renda_max:
            return tier.get('nome_faixa')
    return None

async def entregar_conta_mista(codigo_pedido, quantidade_brainrots, renda_min, renda_max):
    """Processa a entrega de uma conta mista para a GGMAX usando a nova estrutura."""
    print(f"[ENTREGA MISTA] 🎁 Processando pedido {codigo_pedido} para {quantidade_brainrots}x brainrots (${renda_min}-${renda_max})...")

    # 1. Encontrar o nome da faixa correspondente
    nome_faixa = encontrar_faixa_por_renda(renda_min, renda_max)
    if not nome_faixa:
        print(f"[ENTREGA MISTA] ❌ Nenhuma faixa configurada para {renda_min}-{renda_max}!")
        # Pode-se enviar uma notificação aqui, se desejado
        return

    # 2. Buscar conta compatível no estoque
    contas_data = ler_contas_mistas()
    conta_para_entregar = None
    for conta in contas_data.get("contas_mistas", []):
        produto = conta.get("produto_misto", {})
        if produto.get("faixa") == nome_faixa and produto.get("quantidade") == quantidade_brainrots:
            conta_para_entregar = conta
            break # Encontrou a primeira conta compatível

    if not conta_para_entregar:
        print(f"[ENTREGA MISTA] ❌ Nenhuma conta em estoque para a faixa '{nome_faixa}' com {quantidade_brainrots} brainrots!")
        # ... (código de mensagem de sem estoque)
        return

    # 3. Preparar e enviar a mensagem de entrega
    id_conta = conta_para_entregar.get("id")
    channel_id_para_deletar = conta_para_entregar.get("discord_channel_id")

    mensagem_entrega = f"""Aqui estão os dados da sua conta com brainrots mistos:

👤 Nick: {conta_para_entregar.get('nick')}
🔒 Senha: {conta_para_entregar.get('senha')}

📧 E-mail: {conta_para_entregar.get('email')}
🌐 Site: mail.tm

Obs: O e-mail só será necessário se o Roblox pedir um código ou bloquear a conta por detectar um acesso de local diferente.
A senha do e-mail é a mesma da conta.

Qualquer dúvida, só chamar! Deixe sua avaliação ⭐"""

    sucesso_envio = await enviar_mensagem_ggmax(codigo_pedido, mensagem_entrega)

    if sucesso_envio:
        print(f"[ENTREGA MISTA] ✅ Conta mista ID {id_conta} entregue ({quantidade_brainrots}x brainrots {nome_faixa})!")
        
        # Marca o pedido como entregue na GGMAX
        print(f"[ENTREGA MISTA] 📋 Marcando pedido {codigo_pedido} como entregue...")
        sucesso_entrega = await marcar_pedido_entregue(codigo_pedido)
        
        if sucesso_entrega:
            print(f"[ENTREGA MISTA] ✅ Pedido marcado como entregue!")
            
            # Avalia o cliente positivamente
            print(f"[ENTREGA MISTA] ⭐ Avaliando cliente...")
            sucesso_avaliacao = await avaliar_cliente(codigo_pedido)
            
            if sucesso_avaliacao:
                print(f"[ENTREGA MISTA] ✅ Cliente avaliado positivamente!")
            else:
                print(f"[ENTREGA MISTA] ⚠️ Falha ao avaliar cliente, mas entrega foi concluída.")
        else:
            print(f"[ENTREGA MISTA] ⚠️ Falha ao marcar como entregue, mas mensagem foi enviada.")
        
        # Remove a conta do estoque e agenda deleção do canal
        if channel_id_para_deletar:
            adicionar_tarefa("deletar_canal", {"channel_id": channel_id_para_deletar})
        
        contas_data["contas_mistas"] = [c for c in contas_data["contas_mistas"] if c.get("id") != id_conta]
        salvar_contas_mistas(contas_data)
        print(f"[ENTREGA MISTA] 🗑️ Conta mista removida do estoque.")
        
        print(f"[ENTREGA MISTA] 🎉 Processo de entrega mista completo para pedido {codigo_pedido}!")
    else:
        print(f"[ENTREGA MISTA] ❌ Falha ao entregar conta mista.")

async def processar_mensagem_venda(message):
    """Processa uma mensagem que pode conter uma venda GGMAX."""
    conteudo = message.content
    
    print(f"[PROCESSAR] 🔍 Analisando mensagem para venda GGMAX...")
    print(f"[PROCESSAR] Conteúdo completo:\n{conteudo}")
    
    # Regex patterns atualizados para o formato atual da GGMAX
    # Captura o código do pedido de dentro do link markdown (aceita "pedido" ou "pedidos")
    match_pedido = re.search(r"https://ggmax\.com\.br/conta/pedidos?/([a-zA-Z0-9]+)", conteudo)

    # NOVO: Regex para PACOTES de itens (quando a quantidade está fora e dentro dos colchetes)
    # Exemplo: 2 x [2x [🟥] Lucky Block — Mythic — (🌈RAINBOW)]
    match_pacote_lucky_block = re.search(r"(\d+)\s*x\s*\[(\d+)\s*x\s*\[.*?\]\s*(Lucky Block\s*—\s*.*?)\s*—\s*\(.*?(\w+)\)\]", conteudo)
    match_pacote_item_especifico = re.search(r"(\d+)\s*x\s*\[(\d+)\s*x\s*\[.*?\]\s*(.*?)\s*—\s*\$[\d.,]+[kKmM]?/s\s*—\s*\(.*?(\w+)\)\]", conteudo)
    match_pacote_item_especifico_duplo = re.search(r"(\d+)\s*x\s*\[(\d+)\s*x\s*\[.*?\]\s*(.*?)\s*—\s*\$[\d.,]+[kKmM]?/s\s*——\s*\(.*?(\w+)\)\]", conteudo)
    match_pacote_item_especifico_simples = re.search(r"(\d+)\s*x\s*\[(\d+)\s*x\s*\[.*?\]\s*(.*?)\s*—\s*\$[\d.,]+[kKmM]?/s\s*\(.*?(\w+)\)\]", conteudo)
    match_pacote_item_especifico_antigo = re.search(r"(\d+)\s*x\s*\[(\d+)\s*x\s*\[.*?\]\s*(.*?)\s*-.*?-\s*\(.*?\s*(\w+)\)\]", conteudo)
    
    # Regex para contas rebirth (formato tradicional)
    # Exemplo: "1x [🔄] Conta com Brainrots para dar Rebirth do 5 ao 12"
    match_rebirth = re.search(r"(\d+)x\s*\[🔄\]\s*(.*?(?:pra|para)\s+dar\s+Rebirth.*?do\s*(\d+)\s*ao\s*(\d+))", conteudo)
    
    # Regex para contas rebirth (formato MAX)
    # Exemplo: "1x [👤] Conta com 13 Rebirths [MAX]"
    match_rebirth_max = re.search(r"(\d+)x\s*\[👤\]\s*(.*?(\d+)\s*Rebirths\s*\[MAX\])", conteudo)
    
    # Regex para Lucky Blocks (formato atual com travessão)
    # Exemplo: "1x [⬛] Lucky Block — Secret — (⚪NORMAL)"
    match_lucky_block = re.search(r"(\d+)x\s*\[.*?\]\s*(Lucky Block\s*—\s*.*?)\s*—\s*\(.*?(\w+)\)", conteudo)
    
    # Regex para produtos mistos (formato atualizado com emoji)
    # Exemplo: "3x [🎁] Aleatórios — $10K/s a $50K/s CADA — (🎲MISTOS)"
    match_item_misto = re.search(r"(\d+)x\s*\[.*?\]\s*(.*?)\s*—\s*\$(\d+(?:\.\d+)?)([KkMm])?/s\s*a\s*\$(\d+(?:\.\d+)?)([KkMm])?/s\s*CADA\s*—\s*\(.*?🎲MISTOS\)", conteudo)
    
    # Regex para produtos específicos (formato atual com travessão simples)
    # Exemplo: "1x [🎀] Las Tralaleritas — $812.5k/s — (🟡GOLD)"
    match_item_especifico = re.search(r"(\d+)x\s*\[.*?\]\s*(.*?)\s*—\s*\$[\d.,]+[kKmM]?/s\s*—\s*\(.*?(\w+)\)", conteudo)
    
    # Regex para produtos específicos (formato com travessão duplo)
    # Exemplo: "3x [🍊] Odin Din Din Dun — $93.75K/s —— (🟡GOLD)"
    match_item_especifico_duplo = re.search(r"(\d+)x\s*\[.*?\]\s*(.*?)\s*—\s*\$[\d.,]+[kKmM]?/s\s*——\s*\(.*?(\w+)\)", conteudo)
    
    # Regex para produtos específicos (formato sem último separador)
    # Exemplo: "3x [🧔] Matteo — $200k/s (🟣CANDY)"
    match_item_especifico_simples = re.search(r"(\d+)x\s*\[.*?\]\s*(.*?)\s*—\s*\$[\d.,]+[kKmM]?/s\s*\(.*?(\w+)\)", conteudo)
    
    # Regex para produtos específicos (formato original - para compatibilidade)
    # Exemplo: "1 x [4x [🦒🍉] Girafa Celestre - $20k/s - (⚪ NORMAL)]"
    match_item_especifico_antigo = re.search(r"(\d+)\s*x\s*\[(\d+)x\s*\[.*?\]\s*(.*?)\s*-.*?-\s*\(.*?\s*(\w+)\)", conteudo)
    
    # Regex para Lucky Blocks (formato antigo - para compatibilidade)
    # Exemplo: "5x [🟦🪽] Lucky Block - Brainrot God - (⚪ NORMAL)"
    match_lucky_block_antigo = re.search(r"(\d+)\s*x\s*\[.*?\]\s*(Lucky Block\s*-\s*.*?)\s*-\s*\(.*?\s*(\w+)\)", conteudo)
    
    # Regex para Lucky Blocks (formato GGMAX com colchetes - para compatibilidade)
    # Exemplo: "1 x [2x Lucky Block [Brainrot God] 🟦🪽]"
    match_lucky_block_ggmax = re.search(r"(\d+)\s*x\s*\[(\d+)x\s*Lucky Block\s*\[(.*?)\]\s*🟦🪽\]", conteudo)
    
    # Regex para Contas de Evento (formato GGMAX)
    # Exemplo: "1 x [6x [🐊] Bombardiro Crocodilo - (🎊 EVENTO)]"
    match_conta_evento = re.search(r"(\d+)\s*x\s*\[(\d+)x\s*\[🐊\]\s*Bombardiro Crocodilo\s*-\s*\(🎊\s*EVENTO\)\]", conteudo)
    
    print(f"[PROCESSAR] 🔍 Resultados das regex:")
    print(f"[PROCESSAR]   Match pedido: {match_pedido is not None}")
    if match_pedido:
        print(f"[PROCESSAR]   Código pedido: {match_pedido.group(1)}")
    print(f"[PROCESSAR]   Match pacote Lucky Block: {match_pacote_lucky_block is not None}")
    print(f"[PROCESSAR]   Match pacote Item Específico: {match_pacote_item_especifico is not None}")
    print(f"[PROCESSAR]   Match pacote Item Específico (duplo): {match_pacote_item_especifico_duplo is not None}")
    print(f"[PROCESSAR]   Match pacote Item Específico (simples): {match_pacote_item_especifico_simples is not None}")
    print(f"[PROCESSAR]   Match pacote Item Específico (antigo): {match_pacote_item_especifico_antigo is not None}")
    print(f"[PROCESSAR]   Match rebirth: {match_rebirth is not None}")
    print(f"[PROCESSAR]   Match rebirth MAX: {match_rebirth_max is not None}")
    print(f"[PROCESSAR]   Match lucky block: {match_lucky_block is not None}")
    print(f"[PROCESSAR]   Match item misto: {match_item_misto is not None}")
    print(f"[PROCESSAR]   Match item específico: {match_item_especifico is not None}")
    print(f"[PROCESSAR]   Match item específico (duplo): {match_item_especifico_duplo is not None}")
    print(f"[PROCESSAR]   Match item específico (simples): {match_item_especifico_simples is not None}")
    print(f"[PROCESSAR]   Match item específico (antigo): {match_item_especifico_antigo is not None}")
    print(f"[PROCESSAR]   Match lucky block (antigo): {match_lucky_block_antigo is not None}")
    print(f"[PROCESSAR]   Match lucky block (GGMAX): {match_lucky_block_ggmax is not None}")
    print(f"[PROCESSAR]   Match conta evento: {match_conta_evento is not None}")
    
    if match_pedido:
        codigo_pedido = match_pedido.group(1)
        
        # --- LÓGICA DE PACOTES (MAIOR PRIORIDADE) ---
        if match_pacote_lucky_block:
            quantidade_pacotes = int(match_pacote_lucky_block.group(1))
            quantidade_item = int(match_pacote_lucky_block.group(2))
            quantidade_total = quantidade_pacotes * quantidade_item
            nome_item = match_pacote_lucky_block.group(3).strip()
            cor_item = match_pacote_lucky_block.group(4).strip()
            
            print(f"[VENDA] 📦 Venda de PACOTE DE LUCKY BLOCK detectada: {codigo_pedido}")
            print(f"[DETALHES] Pacotes: {quantidade_pacotes} | Itens/Pacote: {quantidade_item} | Total: {quantidade_total}")
            print(f"[DETALHES] Item: {nome_item} | Cor: {cor_item}")
            
            await entregar_lucky_block(codigo_pedido, nome_item, cor_item, quantidade_total)

        elif match_pacote_item_especifico or match_pacote_item_especifico_duplo or match_pacote_item_especifico_simples or match_pacote_item_especifico_antigo:
            match_atual = None
            formato_usado = ""
            if match_pacote_item_especifico:
                match_atual = match_pacote_item_especifico
                formato_usado = "travessão simples"
            elif match_pacote_item_especifico_duplo:
                match_atual = match_pacote_item_especifico_duplo
                formato_usado = "travessão duplo"
            elif match_pacote_item_especifico_simples:
                match_atual = match_pacote_item_especifico_simples
                formato_usado = "simples"
            else:
                match_atual = match_pacote_item_especifico_antigo
                formato_usado = "antigo"

            quantidade_pacotes = int(match_atual.group(1))
            quantidade_item = int(match_atual.group(2))
            quantidade_total = quantidade_pacotes * quantidade_item
            nome_item = match_atual.group(3).strip()
            cor_item = match_atual.group(4).strip()
            
            print(f"[VENDA] 🛒 Venda de PACOTE DE ITEM ESPECÍFICO detectada: {codigo_pedido}")
            print(f"[DETALHES] Pacotes: {quantidade_pacotes} | Itens/Pacote: {quantidade_item} | Total: {quantidade_total}")
            print(f"[DETALHES] Item: {nome_item} | Cor: {cor_item} | Formato: {formato_usado}")
            
            await entregar_conta_especifica(codigo_pedido, nome_item, cor_item, quantidade_total)
            
        # --- LÓGICA DE ITENS ÚNICOS (PRIORIDADE MENOR) ---
        # Verifica PRIMEIRO se é uma conta rebirth (tem maior prioridade)
        elif match_rebirth:
            print(f"[PROCESSAR]   Grupos rebirth: {match_rebirth.groups()}")
            quantidade_contas = int(match_rebirth.group(1))
            descricao_rebirth = match_rebirth.group(2).strip()
            nivel_min = int(match_rebirth.group(3))
            nivel_max = int(match_rebirth.group(4))
            
            print(f"[VENDA] 🔄 Venda REBIRTH detectada: {codigo_pedido}")
            print(f"[DETALHES] Descrição: {descricao_rebirth} | Quantidade: {quantidade_contas} | Níveis: {nivel_min}-{nivel_max}")
            
            await entregar_conta_rebirth(codigo_pedido, quantidade_contas, descricao_rebirth, nivel_min, nivel_max)
        
        # Verifica se é uma conta rebirth MAX
        elif match_rebirth_max:
            print(f"[PROCESSAR]   Grupos rebirth MAX: {match_rebirth_max.groups()}")
            quantidade_contas = int(match_rebirth_max.group(1))
            descricao_rebirth = match_rebirth_max.group(2).strip()
            quantidade_rebirths = int(match_rebirth_max.group(3))
            
            print(f"[VENDA] 👤 Venda REBIRTH MAX detectada: {codigo_pedido}")
            print(f"[DETALHES] Descrição: {descricao_rebirth} | Quantidade: {quantidade_contas} | Rebirths: {quantidade_rebirths}")
            
            # Para contas MAX, usamos níveis fictícios altos para distinguir
            await entregar_conta_rebirth(codigo_pedido, quantidade_contas, descricao_rebirth, quantidade_rebirths, quantidade_rebirths)
        
        # Verifica se é uma conta de evento (tem prioridade alta)
        elif match_conta_evento:
            print(f"[PROCESSAR]   Grupos conta evento: {match_conta_evento.groups()}")
            quantidade_pedido = int(match_conta_evento.group(1))
            quantidade_brainrot = int(match_conta_evento.group(2))
            quantidade_total = quantidade_pedido * quantidade_brainrot
            
            print(f"[VENDA] 🎊 Venda de CONTA DE EVENTO detectada: {codigo_pedido}")
            print(f"[DETALHES] Bombardiro Crocodilo | Quantidade: {quantidade_total}x")
            
            await entregar_conta_evento(codigo_pedido, quantidade_total)
            
        # Verifica se é um produto misto
        elif match_item_misto:
            print(f"[PROCESSAR]   Grupos item misto: {match_item_misto.groups()}")
            quantidade_brainrots = int(match_item_misto.group(1))
            nome_produto = match_item_misto.group(2).strip()
            
            # Processa valor mínimo com unidade
            valor_min = int(match_item_misto.group(3))
            unidade_min = match_item_misto.group(4) or 'K'  # Default para K se não especificado
            if unidade_min.upper() == 'M':
                renda_min = valor_min * 1000000  # Milhões
            else:
                renda_min = valor_min * 1000     # Milhares
            
            # Processa valor máximo com unidade
            valor_max = int(match_item_misto.group(5))
            unidade_max = match_item_misto.group(6) or 'K'  # Default para K se não especificado
            if unidade_max.upper() == 'M':
                renda_max = valor_max * 1000000  # Milhões
            else:
                renda_max = valor_max * 1000     # Milhares
            
            print(f"[VENDA] 🎁 Venda MISTA detectada: {codigo_pedido}")
            print(f"[DETALHES] Produto: {nome_produto} | Quantidade: {quantidade_brainrots} | Faixa: ${renda_min:,} - ${renda_max:,}")
            
            await entregar_conta_mista(codigo_pedido, quantidade_brainrots, renda_min, renda_max)
            
        # Verifica se é um Lucky Block (tem prioridade sobre específico)
        elif match_lucky_block:
            print(f"[PROCESSAR]   Grupos lucky block: {match_lucky_block.groups()}")
            quantidade_total = int(match_lucky_block.group(1))
            nome_item = match_lucky_block.group(2).strip()
            cor_item = match_lucky_block.group(3).strip()

            print(f"[VENDA] 📦 Venda de LUCKY BLOCK detectada: {codigo_pedido}")
            print(f"[DETALHES] Item: {nome_item} | Cor: {cor_item} | Quantidade: {quantidade_total}")

            await entregar_lucky_block(codigo_pedido, nome_item, cor_item, quantidade_total)
            
        elif match_lucky_block_antigo:
            print(f"[PROCESSAR]   Grupos lucky block (antigo): {match_lucky_block_antigo.groups()}")
            quantidade_total = int(match_lucky_block_antigo.group(1))
            nome_item = match_lucky_block_antigo.group(2).strip()
            cor_item = match_lucky_block_antigo.group(3).strip()

            print(f"[VENDA] 📦 Venda de LUCKY BLOCK detectada: {codigo_pedido}")
            print(f"[DETALHES] Item: {nome_item} | Cor: {cor_item} | Quantidade: {quantidade_total}")

            await entregar_lucky_block(codigo_pedido, nome_item, cor_item, quantidade_total)
            
        elif match_lucky_block_ggmax:
            print(f"[PROCESSAR]   Grupos lucky block (GGMAX): {match_lucky_block_ggmax.groups()}")
            quantidade_pedido = int(match_lucky_block_ggmax.group(1))
            quantidade_item = int(match_lucky_block_ggmax.group(2))
            quantidade_total = quantidade_pedido * quantidade_item
            nome_item_bruto = match_lucky_block_ggmax.group(3).strip()
            nome_item = f"Lucky Block — {nome_item_bruto}"
            cor_item = "NORMAL"  # Default para formato GGMAX que não especifica cor

            print(f"[VENDA] 📦 Venda de LUCKY BLOCK detectada: {codigo_pedido}")
            print(f"[DETALHES] Item: {nome_item} | Cor: {cor_item} | Quantidade: {quantidade_total}")

            await entregar_lucky_block(codigo_pedido, nome_item, cor_item, quantidade_total)

        # Verifica se é um produto específico (apenas se NÃO for misto ou lucky block)
        elif match_item_especifico or match_item_especifico_duplo or match_item_especifico_simples or match_item_especifico_antigo:
            # Determina qual formato foi encontrado
            match_atual = None
            formato_usado = ""
            
            if match_item_especifico:
                match_atual = match_item_especifico
                formato_usado = "travessão simples"
            elif match_item_especifico_duplo:
                match_atual = match_item_especifico_duplo
                formato_usado = "travessão duplo"
            elif match_item_especifico_simples:
                match_atual = match_item_especifico_simples
                formato_usado = "sem separador final"
            else:
                match_atual = match_item_especifico_antigo
                formato_usado = "antigo"
            
            print(f"[PROCESSAR]   Grupos item específico ({formato_usado}): {match_atual.groups()}")
            
            if match_item_especifico_antigo and match_atual == match_item_especifico_antigo:
                # Formato antigo: "1 x [4x [🦒🍉] Girafa Celestre - $20k/s - (⚪ NORMAL)]"
                quantidade_pedido = int(match_atual.group(1))
                quantidade_item = int(match_atual.group(2))
                nome_item = match_atual.group(3).strip()
                cor_item = match_atual.group(4).strip()
                quantidade_total = quantidade_pedido * quantidade_item
            else:
                # Formatos novos: "1x [🎀] Las Tralaleritas — $812.5k/s — (🟡GOLD)"
                quantidade_total = int(match_atual.group(1))
                nome_item = match_atual.group(2).strip()
                cor_item = match_atual.group(3).strip()
            
            print(f"[VENDA] 🛒 Venda ESPECÍFICA detectada: {codigo_pedido}")
            print(f"[DETALHES] Item: {nome_item} | Cor: {cor_item} | Quantidade: {quantidade_total} | Formato: {formato_usado}")
            
            await entregar_conta_especifica(codigo_pedido, nome_item, cor_item, quantidade_total)
            
        else:
            print(f"[MONITOR] 📝 Mensagem com pedido mas sem formato reconhecido: {conteudo[:50]}...")
    else:
        print(f"[MONITOR] 📝 Mensagem não é uma venda GGMAX: {conteudo[:50]}...")
        # Debug: mostrar o que foi capturado
        if match_rebirth:
            print(f"[DEBUG] Item rebirth capturado: {match_rebirth.groups()}")
        elif match_rebirth_max:
            print(f"[DEBUG] Item rebirth MAX capturado: {match_rebirth_max.groups()}")
        elif match_lucky_block:
            print(f"[DEBUG] Item lucky block capturado: {match_lucky_block.groups()}")
        elif match_lucky_block_antigo:
            print(f"[DEBUG] Item lucky block (antigo) capturado: {match_lucky_block_antigo.groups()}")
        elif match_lucky_block_ggmax:
            print(f"[DEBUG] Item lucky block (GGMAX) capturado: {match_lucky_block_ggmax.groups()}")
        elif match_item_misto:
            print(f"[DEBUG] Item misto capturado: {match_item_misto.groups()}")
        elif match_item_especifico:
            print(f"[DEBUG] Item específico capturado: {match_item_especifico.groups()}")
        elif match_item_especifico_duplo:
            print(f"[DEBUG] Item específico (duplo) capturado: {match_item_especifico_duplo.groups()}")
        elif match_item_especifico_simples:
            print(f"[DEBUG] Item específico (simples) capturado: {match_item_especifico_simples.groups()}")
        elif match_item_especifico_antigo:
            print(f"[DEBUG] Item específico (antigo) capturado: {match_item_especifico_antigo.groups()}")
        elif match_conta_evento:
            print(f"[DEBUG] Conta evento capturada: {match_conta_evento.groups()}")
        else:
            print(f"[DEBUG] ❌ Nenhum item capturado")

async def entregar_lucky_block(codigo_pedido, item_nome_ggmax, cor_item, quantidade_total):
    """
    Processa a entrega de um ou mais Lucky Blocks, buscando em várias contas se necessário.
    """
    print(f"[ENTREGA LUCKY BLOCK] 🔍 Processando pedido {codigo_pedido} para '{item_nome_ggmax}' ({cor_item}) x{quantidade_total}...")
    
    data = ler_contas()
    contas = data.get("contas", [])
    
    # 1. Encontrar o nome do Lucky Block no sistema por similaridade
    nomes_disponiveis = {lb['nome'] for lb in LUCKY_BLOCKS_DATA}
    matches = difflib.get_close_matches(item_nome_ggmax, nomes_disponiveis, n=1, cutoff=0.8)
    
    nome_item_sistema = None
    if matches:
        nome_item_sistema = matches[0]
        if nome_item_sistema.lower() != item_nome_ggmax.lower():
            print(f"[ENTREGA LUCKY BLOCK] ⚠️ Nome correspondido por similaridade: '{item_nome_ggmax}' -> '{nome_item_sistema}'")
    else:
        print(f"[ENTREGA LUCKY BLOCK] ❌ Não foi encontrado um Lucky Block similar a '{item_nome_ggmax}' no sistema.")
        await enviar_mensagem_ggmax(codigo_pedido, f"❌ Erro interno: Não foi possível encontrar um item compatível com '{item_nome_ggmax}' no sistema de configuração. Por favor, contate o suporte.")
        return

    # 2. Encontrar contas que tenham o item até somar a quantidade necessária
    quantidade_restante = quantidade_total
    contas_encontradas_info = []

    contas_elegiveis = []
    for i, conta in enumerate(contas):
        if conta.get("estoque_removido", False):
            continue
        for item in conta.get("itens", []):
            if item.get("tipo") == "Lucky Block" and item.get("nome") == nome_item_sistema and item.get("cor") == cor_item and item.get("quantidade", 0) > 0:
                contas_elegiveis.append({"conta": conta, "item": item, "index": i})

    contas_elegiveis.sort(key=lambda x: x['item']['quantidade'])

    for info in contas_elegiveis:
        if quantidade_restante <= 0:
            break

        quantidade_disponivel = info["item"].get("quantidade", 0)
        quantidade_a_remover = min(quantidade_disponivel, quantidade_restante)
        
        contas_encontradas_info.append({
            "conta": info["conta"],
            "item": info["item"],
            "quantidade_a_remover": quantidade_a_remover
        })
        quantidade_restante -= quantidade_a_remover

    # 3. Processar a entrega se o estoque for suficiente
    if quantidade_restante == 0:
        mensagem_entrega = f"✅ Pedido {codigo_pedido} entregue!\n"
        mensagem_entrega += f"📦 Você recebeu {quantidade_total}x '{nome_item_sistema} ({cor_item})' distribuídos da seguinte forma:\n\n"

        for info in contas_encontradas_info:
            conta = info["conta"]
            item = info["item"]
            quantidade_removida = info["quantidade_a_remover"]

            item["quantidade"] -= quantidade_removida
            
            mensagem_entrega += (
                f"--- CONTA ---\n"
                f"🎮 Nick: {conta['nick']}\n"
                f"🔒 Senha: {conta['senha']}\n"
                f"📧 Email: {conta['email']}\n"
                f"🎁 Itens entregues desta conta: {quantidade_removida}\n\n"
            )

        salvar_contas(data)
        mensagem_entrega += "⭐ Obrigado pela preferência!"
        
        print(f"[ENTREGA LUCKY BLOCK] ✔️ Estoque suficiente encontrado. Preparando para enviar {len(contas_encontradas_info)} conta(s).")
        await enviar_mensagem_ggmax(codigo_pedido, mensagem_entrega)
        await marcar_pedido_entregue(codigo_pedido)
        await avaliar_cliente(codigo_pedido)
    else:
        print(f"[ENTREGA LUCKY BLOCK] ❌ Estoque insuficiente. Faltam {quantidade_restante} itens.")
        await enviar_mensagem_ggmax(codigo_pedido, f"❌ Estoque insuficiente para '{item_nome_ggmax} ({cor_item})'. Faltam {quantidade_restante} unidades. Por favor, contate o suporte.")

async def entregar_conta_rebirth(codigo_pedido, quantidade_contas, descricao_rebirth, nivel_min, nivel_max):
    """
    Processa a entrega de uma conta rebirth para a GGMAX.
    """
    print(f"[ENTREGA REBIRTH] 🔄 Processando pedido {codigo_pedido} para {quantidade_contas}x conta(s) rebirth...")
    
    # Verifica se temos contas rebirth disponíveis
    data_rebirth = ler_contas_rebirth()
    contas_rebirth = data_rebirth.get("contas_rebirth", [])
    
    if len(contas_rebirth) < quantidade_contas:
        print(f"[ENTREGA REBIRTH] ❌ Estoque insuficiente! Solicitado: {quantidade_contas}, Disponível: {len(contas_rebirth)}")
        mensagem_sem_estoque = f"Opa, vimos sua compra de {quantidade_contas}x conta(s) para rebirth e um vendedor já foi notificado!"
        await enviar_mensagem_ggmax(codigo_pedido, mensagem_sem_estoque)
        return
    
    # Pega as primeiras contas disponíveis
    contas_para_entregar = contas_rebirth[:quantidade_contas]
    
    # Prepara a mensagem de entrega
    if quantidade_contas == 1:
        # Entrega de uma conta
        conta = contas_para_entregar[0]
        mensagem_entrega = f"""Aqui estão os dados da sua conta para rebirth:

👤 Nick: {conta.get('nick')}
🔒 Senha: {conta.get('senha')}

📧 E-mail: {conta.get('email')}
🌐 Site: mail.tm

🔄 Esta conta contém brainrots adequados para dar rebirth do nível {nivel_min} ao {nivel_max}.

Obs: O e-mail só será necessário se o Roblox pedir um código ou bloquear a conta por detectar um acesso de local diferente.
A senha do e-mail é a mesma da conta.

Qualquer dúvida, só chamar! Deixe sua avaliação ⭐"""
    else:
        # Entrega múltipla
        mensagem_entrega = f"Aqui estão os dados das suas {quantidade_contas} contas para rebirth:\n\n"
        
        for i, conta in enumerate(contas_para_entregar, 1):
            mensagem_entrega += f"""**CONTA {i}:**
👤 Nick: {conta.get('nick')}
🔒 Senha: {conta.get('senha')}
📧 E-mail: {conta.get('email')}

"""
        
        mensagem_entrega += f"""🌐 Site dos e-mails: mail.tm

🔄 Estas contas contêm brainrots adequados para dar rebirth do nível {nivel_min} ao {nivel_max}.

Obs: O e-mail só será necessário se o Roblox pedir um código ou bloquear a conta por detectar um acesso de local diferente.
A senha do e-mail é a mesma da conta.

Qualquer dúvida, só chamar! Deixe sua avaliação ⭐"""
    
    # Envia a mensagem
    sucesso_envio = await enviar_mensagem_ggmax(codigo_pedido, mensagem_entrega)
    
    if sucesso_envio:
        print(f"[ENTREGA REBIRTH] ✅ Mensagem de entrega para o pedido {codigo_pedido} enviada com sucesso!")
        
        # Remove as contas entregues do estoque
        contas_restantes = contas_rebirth[quantidade_contas:]
        data_rebirth["contas_rebirth"] = contas_restantes
        salvar_contas_rebirth(data_rebirth)
        
        # Log das contas removidas e agenda deleção dos canais Discord
        for conta in contas_para_entregar:
            print(f"[ESTOQUE REBIRTH] ✅ Conta '{conta.get('nick')}' removida do estoque rebirth.")
            
            # Agenda deleção do canal Discord, se houver
            channel_id = conta.get("discord_channel_id")
            if channel_id:
                adicionar_tarefa("deletar_canal", {"channel_id": channel_id})
                print(f"[CANAL] 🗑️ Deleção do canal {channel_id} agendada para conta rebirth '{conta.get('nick')}'.")
        
        # Marcar pedido como entregue na GGMAX
        await marcar_pedido_entregue(codigo_pedido)
        
        # Avaliar o cliente positivamente
        await avaliar_cliente(codigo_pedido)
        
    else:
        print(f"[ENTREGA REBIRTH] ❌ Falha ao enviar mensagem de entrega para o pedido {codigo_pedido}.")

async def entregar_conta_evento(codigo_pedido, quantidade_total):
    """
    Processa a entrega de uma conta de evento para a GGMAX.
    """
    print(f"[ENTREGA EVENTO] 🎊 Processando pedido {codigo_pedido} para {quantidade_total}x Bombardiro Crocodilo (EVENTO)...")
    
    # Verifica se temos contas de evento disponíveis
    data_evento = ler_contas_evento()
    contas_evento = data_evento.get("contas_evento", [])
    
    # Encontrar uma conta que corresponda à quantidade
    conta_para_entregar = None
    for conta in contas_evento:
        brainrot = conta.get("brainrot_evento", {})
        if brainrot.get("quantidade") == quantidade_total:
            conta_para_entregar = conta
            break
            
    if not conta_para_entregar:
        print(f"[ENTREGA EVENTO] ❌ Estoque insuficiente! Nenhuma conta com exatamente {quantidade_total}x Bombardiro Crocodilo encontrada.")
        mensagem_sem_estoque = f"Opa, vimos sua compra de {quantidade_total}x Bombardiro Crocodilo e um vendedor já foi notificado!"
        await enviar_mensagem_ggmax(codigo_pedido, mensagem_sem_estoque)
        return
    
    # Pega a conta encontrada
    id_conta = conta_para_entregar.get("id")
    channel_id_para_deletar = conta_para_entregar.get("discord_channel_id")
    
    # Prepara a mensagem de entrega
    mensagem_entrega = f"""Aqui estão os dados da sua conta de evento:

👤 Nick: {conta_para_entregar.get('nick')}
🔒 Senha: {conta_para_entregar.get('senha')}

📧 E-mail: {conta_para_entregar.get('email')}
🌐 Site: mail.tm

Obs: O e-mail só será necessário se o Roblox pedir um código ou bloquear a conta por detectar um acesso de local diferente.
A senha do e-mail é a mesma da conta.

Qualquer dúvida, só chamar! Deixe sua avaliação ⭐"""
    
    # Envia a mensagem
    sucesso_envio = await enviar_mensagem_ggmax(codigo_pedido, mensagem_entrega)
    
    if sucesso_envio:
        print(f"[ENTREGA EVENTO] ✅ Mensagem de entrega para o pedido {codigo_pedido} enviada com sucesso!")
        
        # Remove a conta entregue do estoque
        contas_restantes = [c for c in contas_evento if c.get("id") != id_conta]
        data_evento["contas_evento"] = contas_restantes
        salvar_contas_evento(data_evento)
        
        print(f"[ESTOQUE EVENTO] ✅ Conta '{conta_para_entregar.get('nick')}' removida do estoque de evento.")
        
        # Agenda deleção do canal Discord, se houver
        if channel_id_para_deletar:
            adicionar_tarefa("deletar_canal", {"channel_id": channel_id_para_deletar})
            print(f"[CANAL] 🗑️ Deleção do canal {channel_id_para_deletar} agendada para conta de evento '{conta_para_entregar.get('nick')}'.")
        
        # Marcar pedido como entregue na GGMAX
        await marcar_pedido_entregue(codigo_pedido)
        
        # Avaliar o cliente positivamente
        await avaliar_cliente(codigo_pedido)
        
    else:
        print(f"[ENTREGA EVENTO] ❌ Falha ao enviar mensagem de entrega para o pedido {codigo_pedido}.")


# --- Estrutura Principal do Bot ---

class AccountManagerClient(discord.Client):
    def __init__(self, *, intents: discord.Intents):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        # Recarrega a view persistente apenas uma vez.
        self.add_view(ManageAccountView())

        # Inicia a tarefa de processamento em loop.
        self.task_processor.start()

        # Sincroniza os comandos com o Discord.
        await self.tree.sync()

    @tasks.loop(seconds=15)
    async def task_processor(self):
        await processar_tarefas_pendentes(self)

    @task_processor.before_loop
    async def before_task_processor(self):
        await self.wait_until_ready() # Espera o bot estar pronto antes de iniciar o loop

# --- Instância e Eventos do Bot ---

intents = discord.Intents.default()
intents.messages = True
intents.message_content = True
intents.guilds = True
client = AccountManagerClient(intents=intents)

@client.event
async def on_ready():
    print(f'Bot logado como {client.user} (ID: {client.user.id})')
    print('------')
    
    # Carrega as configurações ao iniciar
    carregar_configs_globais()
    
    # Inicializa os arquivos JSON se não existirem
    inicializar_json(ler_contas, salvar_contas, "contas", [])
    inicializar_json(ler_contas_mistas, salvar_contas_mistas, "contas_mistas", [])
    inicializar_json(ler_contas_rebirth, salvar_contas_rebirth, "contas_rebirth", [])
    inicializar_json(ler_contas_evento, salvar_contas_evento, "contas_evento", [])
    inicializar_json(ler_tarefas, salvar_tarefas, "tarefas", [])
    
    # Inicia a verificação de renovação de token
    if not await token_esta_expirando():
        await renovar_access_token()
    
    print("[BOT] Bot pronto e configurações carregadas.")

@client.event
async def on_message(message):
    # Ignora mensagens do próprio bot
    if message.author == client.user:
        return

    # Verifica se a mensagem está no canal de vendas configurado
    if message.channel.id == CANAL_VENDAS_ID:
        print(f"[MONITOR] 📩 Mensagem recebida no canal de vendas #{message.channel.name}")
        await processar_mensagem_venda(message)
    else:
        # Debug: informa que a mensagem foi ignorada e por quê
        if CANAL_VENDAS_ID:
             # print(f"[DEBUG] Mensagem ignorada. Canal da mensagem: {message.channel.id}, Canal de Vendas: {CANAL_VENDAS_ID}")
             pass
        else:
            print("[DEBUG] CANAL_VENDAS_ID não configurado. Nenhuma mensagem será processada.")


# --- Funções para Salvar Configurações (exemplo) ---
# Você precisará de funções para salvar CADA tipo de config

def salvar_config_global():
    """Salva as configurações gerais no arquivo config.json."""
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(CONFIG_DATA, f, indent=2)
        print("[CONFIG] ✅ Configurações globais salvas com sucesso!")
        return True
    except IOError as e:
        print(f"[CONFIG] ❌ Erro ao salvar configurações globais: {e}")
        return False

def salvar_brainrots_config():
    """Salva as configurações de brainrots no arquivo brainrots_config.json."""
    # Como os dados são divididos na leitura, precisamos reconstruir o objeto
    data_to_save = {
        "brainrots_part1": BRAINROTS_DATA[:25], # Exemplo, ajuste conforme necessário
        "brainrots_part2": BRAINROTS_DATA[25:]
    }
    try:
        with open(BRAINROTS_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data_to_save, f, indent=2, ensure_ascii=False)
    except IOError:
        pass # Tratar erro

def salvar_cores_config():
    """Salva as configurações de cores no arquivo cores_config.json."""
    data_to_save = {"cores": CORES_DATA}
    try:
        with open(CORES_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data_to_save, f, indent=2, ensure_ascii=False)
    except IOError:
        pass

def salvar_mutations_config():
    """Salva as configurações de mutações no arquivo mutations_config.json."""
    data_to_save = {"mutacoes": MUTATIONS_DATA}
    try:
        with open(MUTATIONS_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data_to_save, f, indent=2, ensure_ascii=False)
    except IOError:
        pass

# --- Grupos de Comandos ---
config_group = app_commands.Group(name="config", description="Comandos para configurar o bot.")
add_group = app_commands.Group(name="add", description="Comandos para adicionar contas e itens.")
remove_group = app_commands.Group(name="remove", description="Comandos para remover contas e itens.")
search_group = app_commands.Group(name="search", description="Comandos para buscar itens no estoque.")

# --- Comandos de Configuração (/config) ---

@config_group.command(name="ggmax_token", description="Atualiza o token de refresh da GGMAX.")
@app_commands.describe(
    novo_token="O novo GGMAX_REFRESH_TOKEN a ser configurado."
)
async def config_ggmax_token(interaction: discord.Interaction, novo_token: str):
    """Atualiza o GGMAX_REFRESH_TOKEN no config.json."""
    # Garante que as configurações estejam carregadas
    if not CONFIG_DATA:
        carregar_configs_globais()

    CONFIG_DATA["GGMAX_REFRESH_TOKEN"] = novo_token
    
    if salvar_config_global():
        await interaction.response.send_message("✅ Token de refresh da GGMAX atualizado com sucesso!", ephemeral=True)
        # Tenta renovar o token imediatamente
        if await renovar_access_token():
            await interaction.followup.send("✅ Token de acesso renovado com sucesso!", ephemeral=True)
        else:
            await interaction.followup.send("⚠️ Não foi possível renovar o token de acesso imediatamente. Verifique o token de refresh.", ephemeral=True)
    else:
        await interaction.response.send_message("❌ Falha ao salvar a configuração. Verifique os logs.", ephemeral=True)

@config_group.command(name="canal_vendas", description="Define o canal para monitorar vendas da GGMAX.")
@app_commands.describe(
    canal="O canal de texto onde as notificações de venda são enviadas."
)
async def config_canal_vendas(interaction: discord.Interaction, canal: discord.TextChannel):
    """Define o CANAL_DESTINO_ID no config.json."""
    global CANAL_VENDAS_ID
    
    if not CONFIG_DATA:
        carregar_configs_globais()

    CONFIG_DATA["CANAL_DESTINO_ID"] = str(canal.id)
    CANAL_VENDAS_ID = canal.id
    
    if salvar_config_global():
        await interaction.response.send_message(f"✅ Canal de vendas definido para {canal.mention}!", ephemeral=True)
    else:
        await interaction.response.send_message("❌ Falha ao salvar a configuração. Verifique os logs.", ephemeral=True)

@config_group.command(name="adicionar_cor", description="Adiciona uma nova cor ao sistema.")
@app_commands.describe(
    nome="Nome da nova cor",
    multiplicador="Multiplicador da cor (ex: 1.5)",
    emoji="Emoji representativo da cor"
)
async def config_adicionar_cor(interaction: discord.Interaction, nome: str, multiplicador: float, emoji: str):
    nova_cor = {
        "nome": nome,
        "multiplicador": multiplicador,
        "emoji": emoji
    }
    
    # Verifica se já existe uma cor com o mesmo nome
    if any(c['nome'].lower() == nome.lower() for c in CORES_DATA):
        await interaction.response.send_message(f"❌ A cor `{nome}` já existe no sistema.", ephemeral=True)
        return
        
    CORES_DATA.append(nova_cor)
    salvar_cores_config() # Esta função precisa ser criada
    
    # Recarrega as configurações para que os autocompletes funcionem com o novo item
    carregar_configs_globais()
    
    embed = discord.Embed(
        title="🎨 Nova Cor Adicionada",
        description=f"A cor **{nome}** foi adicionada com sucesso!",
        color=EMBED_COLOR
    )
    embed.add_field(name="Multiplicador", value=f"`{multiplicador}x`", inline=True)
    embed.add_field(name="Emoji", value=f"{emoji}", inline=True)
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

@config_group.command(name="adicionar_brainrot", description="Adiciona um novo brainrot ao sistema.")
@app_commands.describe(
    nome="Nome do novo brainrot",
    renda_base="Renda base do brainrot (número inteiro)",
    emoji="Emoji representativo do brainrot"
)
async def config_adicionar_brainrot(interaction: discord.Interaction, nome: str, renda_base: int, emoji: str):
    novo_brainrot = {
        "nome": nome,
        "renda_base": renda_base,
        "emoji": emoji
    }
    
    if any(b['nome'].lower() == nome.lower() for b in BRAINROTS_DATA):
        await interaction.response.send_message(f"❌ O brainrot `{nome}` já existe no sistema.", ephemeral=True)
        return

    BRAINROTS_DATA.append(novo_brainrot)
    # Ordena a lista novamente para manter a consistência
    BRAINROTS_DATA.sort(key=lambda x: x.get('renda_base', 0))
    salvar_brainrots_config() # Precisa ser criada
    
    # Recarrega as configs
    carregar_configs_globais()
    
    embed = discord.Embed(
        title="🧠 Novo Brainrot Adicionado",
        description=f"O brainrot **{nome}** foi adicionado com sucesso!",
        color=EMBED_COLOR
    )
    embed.add_field(name="Renda Base", value=f"`${formatar_numero(renda_base)}/s`", inline=True)
    embed.add_field(name="Emoji", value=f"{emoji}", inline=True)
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

@config_group.command(name="adicionar_mutacao", description="Adiciona uma nova mutação ao sistema.")
@app_commands.describe(
    nome="Nome da nova mutação",
    multiplicador="Multiplicador da mutação (ex: 4.5)",
    descricao="Descrição da mutação",
    emoji="Emoji representativo da mutação"
)
async def config_adicionar_mutacao(interaction: discord.Interaction, nome: str, multiplicador: float, descricao: str, emoji: str):
    nova_mutacao = {
        "nome": nome,
        "multiplicador": multiplicador,
        "descricao": descricao,
        "emoji": emoji
    }

    if any(m['nome'].lower() == nome.lower() for m in MUTATIONS_DATA):
        await interaction.response.send_message(f"❌ A mutação `{nome}` já existe no sistema.", ephemeral=True)
        return

    MUTATIONS_DATA.append(nova_mutacao)
    salvar_mutations_config() # Precisa ser criada

    # Recarrega as configs
    carregar_configs_globais()

    embed = discord.Embed(
        title="✨ Nova Mutação Adicionada",
        description=f"A mutação **{nome}** foi adicionada com sucesso!",
        color=EMBED_COLOR
    )
    embed.add_field(name="Multiplicador", value=f"`{multiplicador}x`", inline=True)
    embed.add_field(name="Emoji", value=f"{emoji}", inline=True)
    embed.add_field(name="Descrição", value=descricao, inline=False)

    await interaction.response.send_message(embed=embed, ephemeral=True)

@config_group.command(name="recarregar", description="Recarrega todas as configurações dos arquivos JSON.")
async def config_recarregar(interaction: discord.Interaction):
    """Recarrega os arquivos de configuração do disco para a memória."""
    await interaction.response.defer(ephemeral=True)
    
    print("[CONFIG] 🔄 Recarregando configurações manualmente...")
    
    # Salva o estado atual do CANAL_VENDAS_ID
    temp_canal_id = CANAL_VENDAS_ID
    
    carregar_configs_globais()
    
    # Restaura o ID do canal se ele não foi carregado do arquivo (evita resetar se o arquivo for salvo sem ele)
    if CANAL_VENDAS_ID is None and temp_canal_id is not None:
        CANAL_VENDAS_ID = temp_canal_id
        print(f"[CONFIG] ⚠️ ID do canal de vendas restaurado para {CANAL_VENDAS_ID} pois não foi encontrado no arquivo.")
        
    await interaction.followup.send("✅ Todas as configurações foram recarregadas a partir dos arquivos JSON!", ephemeral=True)

# --- Comandos de Adição (/add) ---

@add_group.command(name="conta", description="Adiciona uma nova conta específica e abre o menu de itens.")
@app_commands.describe(
    nick="O nick da conta.", 
    senha="A senha da conta (máximo 10 caracteres)", 
    email="O email associado à conta."
)
async def add_conta(interaction: discord.Interaction, nick: str, senha: str, email: str):
    await interaction.response.defer(ephemeral=True)

    data = ler_contas()
    contas = data.get("contas", [])
    
    if any(c["nick"].lower() == nick.lower() for c in contas):
        await interaction.followup.send(f"❌ Uma conta com o nick `{nick}` já existe.", ephemeral=True)
        return

    novo_id = max([c.get("id", 0) for c in contas] + [0]) + 1
    
    nova_conta = {
        "id": novo_id,
        "nick": nick,
        "senha": senha,
        "email": email,
        "brainrots": [],
        "discord_channel_id": None,
        "discord_message_id": None
    }
    contas.append(nova_conta)
    salvar_contas(data)

    if interaction.guild:
        await atualizar_canal_da_conta(interaction.guild, nova_conta)
        # Salva novamente para registrar os IDs do canal/mensagem
        salvar_contas(data)

    # Abre automaticamente o menu para adicionar itens
    view = ItemTypeSelectView(nick_estoque=nick)
    await interaction.followup.send(f"✅ Conta `{nick}` adicionada! Selecione o tipo de item para adicionar:", view=view, ephemeral=True)

@add_group.command(name="conta_mista", description="Adiciona uma nova conta para produtos mistos.")
@app_commands.describe(
    nick="O nick da conta.",
    senha="A senha da conta.",
    email="O email da conta.",
    faixa="A faixa de renda dos brainrots nesta conta.",
    quantidade="O número de brainrots que esta conta contém."
)
@app_commands.autocomplete(faixa=faixa_renda_autocomplete)
async def add_conta_mista(interaction: discord.Interaction, nick: str, senha: str, email: str, faixa: str, quantidade: int):
    await interaction.response.defer(ephemeral=True)

    data = ler_contas_mistas()
    contas_mistas = data.get("contas_mistas", [])
    
    if any(c["nick"].lower() == nick.lower() for c in contas_mistas):
        await interaction.followup.send(f"❌ Uma conta mista com o nick `{nick}` já existe.", ephemeral=True)
        return

    novo_id = max([c.get("id", 0) for c in contas_mistas] + [0]) + 1
    
    nova_conta = {
        "id": novo_id,
        "nick": nick,
        "senha": senha,
        "email": email,
        "produto_misto": {
            "faixa": faixa,
            "quantidade": quantidade
        },
        "discord_channel_id": None,
        "discord_message_id": None
    }
    contas_mistas.append(nova_conta)
    salvar_contas_mistas(data)

    if interaction.guild:
        await atualizar_canal_conta_mista(interaction.guild, nova_conta)
        # Salva novamente para registrar os IDs
        salvar_contas_mistas(data)

    await interaction.followup.send(
        f"✅ Conta mista `{nick}` adicionada com `{quantidade}x` brainrots da faixa `{faixa}`!\n"
        "O canal foi criado na categoria de contas mistas.", 
        ephemeral=True
    )

@add_group.command(name="conta_evento", description="Adiciona uma nova conta de evento com Bombardiro Crocodilo.")
@app_commands.describe(
    nick="O nick da conta.",
    senha="A senha da conta.",
    email="O email da conta.",
    entrada_brainrot="Entrada no formato: 6x [🐊] Bombardiro Crocodilo - (🎊 EVENTO)"
)
async def add_conta_evento(interaction: discord.Interaction, nick: str, senha: str, email: str, entrada_brainrot: str):
    await interaction.response.defer(ephemeral=True)

    # --- Validação da Entrada ---
    # Regex para extrair a quantidade: "6x [...]"
    match = re.search(r"(\d+)x\s*\[🐊\]\s*Bombardiro Crocodilo\s*-\s*\(🎊\s*EVENTO\)", entrada_brainrot, re.IGNORECASE)
    
    if not match:
        await interaction.followup.send(
            "❌ **Formato de entrada inválido!**\n"
            "Use o formato exato: `6x [🐊] Bombardiro Crocodilo - (🎊 EVENTO)`\n"
            "(O número `6` pode ser qualquer quantidade).",
            ephemeral=True
        )
        return

    quantidade_crocodilo = int(match.group(1))

    # --- Lógica de Adição ---
    data = ler_contas_evento()
    contas_evento = data.get("contas_evento", [])
    
    if any(c["nick"].lower() == nick.lower() for c in contas_evento):
        await interaction.followup.send(f"❌ Uma conta de evento com o nick `{nick}` já existe.", ephemeral=True)
        return

    novo_id = max([c.get("id", 0) for c in contas_evento] + [0]) + 1
    
    nova_conta = {
        "id": novo_id,
        "nick": nick,
        "senha": senha,
        "email": email,
        "brainrot_evento": {
            "nome": "Bombardiro Crocodilo",
            "quantidade": quantidade_crocodilo
        },
        "discord_channel_id": None,
        "discord_message_id": None
    }
    
    contas_evento.append(nova_conta)
    salvar_contas_evento(data)

    if interaction.guild:
        await atualizar_canal_conta_evento(interaction.guild, nova_conta)
        # Salva novamente para registrar os IDs
        salvar_contas_evento(data)

    await interaction.followup.send(
        f"✅ Conta de evento `{nick}` adicionada com `{quantidade_crocodilo}x` Bombardiro Crocodilo!\n"
        "O canal foi criado na categoria de contas de evento.", 
        ephemeral=True
    )

# --- Comandos de Remoção (/remove) ---

@remove_group.command(name="conta", description="Remove uma conta inteira (ação imediata).")
@app_commands.autocomplete(nick_estoque=nick_autocomplete)
@app_commands.describe(nick_estoque="O nick da conta a ser removida.")
async def remove_conta(interaction: discord.Interaction, nick_estoque: str):
    """Remove uma conta de qualquer tipo (específica, rebirth ou evento)."""
    await interaction.response.defer(ephemeral=True)
    
    # 1. Procura em contas específicas
    data_contas = ler_contas()
    contas = data_contas.get("contas", [])
    conta_encontrada = next((c for c in contas if c["nick"].lower() == nick_estoque.lower()), None)
    if conta_encontrada:
        contas_atualizadas = [c for c in contas if c.get("id") != conta_encontrada.get("id")]
        data_contas["contas"] = contas_atualizadas
        salvar_contas(data_contas)
        
        # Agenda a deleção do canal
        if conta_encontrada.get("discord_channel_id"):
            adicionar_tarefa("deletar_canal", {"channel_id": conta_encontrada.get("discord_channel_id")})
            
        await interaction.followup.send(f"✅ Conta de estoque `{nick_estoque}` removida e seu canal agendado para deleção.", ephemeral=True)
        return

    # 2. Procura em contas rebirth
    data_rebirth = ler_contas_rebirth()
    contas_rebirth = data_rebirth.get("contas_rebirth", [])
    conta_encontrada = next((c for c in contas_rebirth if c["nick"].lower() == nick_estoque.lower()), None)
    if conta_encontrada:
        contas_atualizadas = [c for c in contas_rebirth if c.get("id") != conta_encontrada.get("id")]
        data_rebirth["contas_rebirth"] = contas_atualizadas
        salvar_contas_rebirth(data_rebirth)
        
        if conta_encontrada.get("discord_channel_id"):
            adicionar_tarefa("deletar_canal", {"channel_id": conta_encontrada.get("discord_channel_id")})
            
        await interaction.followup.send(f"✅ Conta de rebirth `{nick_estoque}` removida e seu canal agendado para deleção.", ephemeral=True)
        return

    # 3. Procura em contas de evento
    data_evento = ler_contas_evento()
    contas_evento = data_evento.get("contas_evento", [])
    conta_encontrada = next((c for c in contas_evento if c["nick"].lower() == nick_estoque.lower()), None)
    if conta_encontrada:
        contas_atualizadas = [c for c in contas_evento if c.get("id") != conta_encontrada.get("id")]
        data_evento["contas_evento"] = contas_atualizadas
        salvar_contas_evento(data_evento)
        
        if conta_encontrada.get("discord_channel_id"):
            adicionar_tarefa("deletar_canal", {"channel_id": conta_encontrada.get("discord_channel_id")})
            
        await interaction.followup.send(f"✅ Conta de evento `{nick_estoque}` removida e seu canal agendado para deleção.", ephemeral=True)
        return

    # 4. Se não encontrou em nenhum lugar
    await interaction.followup.send(f"❌ Nenhuma conta com o nick `{nick_estoque}` foi encontrada em nenhum dos estoques.", ephemeral=True)


@remove_group.command(name="conta_mista", description="Remove uma conta mista inteira (ação imediata).")
@app_commands.autocomplete(nick_estoque=nick_mista_autocomplete)
@app_commands.describe(nick_estoque="O nick da conta mista a ser removida.")
async def remove_conta_mista(interaction: discord.Interaction, nick_estoque: str):
    await interaction.response.defer(ephemeral=True)
    
    data = ler_contas_mistas()
    contas_mistas = data.get("contas_mistas", [])
    conta_a_remover = next((c for c in contas_mistas if c["nick"].lower() == nick_estoque.lower()), None)

    if not conta_a_remover:
        await interaction.followup.send(f"❌ Conta mista `{nick_estoque}` não encontrada.", ephemeral=True)
        return

    contas_mistas = [c for c in contas_mistas if c.get("id") != conta_a_remover.get("id")]
    data["contas_mistas"] = contas_mistas
    salvar_contas_mistas(data)

    if conta_a_remover.get("discord_channel_id"):
        adicionar_tarefa("deletar_canal", {"channel_id": conta_a_remover.get("discord_channel_id")})
        msg = f"✅ Conta mista `{nick_estoque}` removida e seu canal agendado para deleção."
    else:
        msg = f"✅ Conta mista `{nick_estoque}` removida."

    await interaction.followup.send(msg, ephemeral=True)

@remove_group.command(name="item", description="Remove um item de uma conta.")
@app_commands.autocomplete(nick_estoque=nick_autocomplete)
@app_commands.describe(nick_estoque="O nick da conta da qual o item será removido.")
async def remove_item(interaction: discord.Interaction, nick_estoque: str):
    await interaction.response.defer(ephemeral=True)
    
    data = ler_contas()
    conta = next((c for c in data.get("contas", []) if c["nick"].lower() == nick_estoque.lower()), None)

    if not conta:
        await interaction.followup.send(f"❌ A conta `{nick_estoque}` não foi encontrada.", ephemeral=True)
        return
    
    if not conta.get("brainrots"):
        await interaction.followup.send(f"ℹ️ A conta `{nick_estoque}` não possui itens para remover.", ephemeral=True)
        return

    view = RemoveItemView(nick_estoque=nick_estoque, items=conta["brainrots"])
    await interaction.followup.send("Selecione o item que deseja remover:", view=view, ephemeral=True)

# --- Comandos de Busca (/search) ---

@search_group.command(name="contas", description="Abre uma interface para buscar itens nas contas.")
async def search_contas(interaction: discord.Interaction):
    view = SearchView()
    await interaction.response.send_message("Selecione os filtros para a busca:", view=view, ephemeral=True)

# --- Adiciona os grupos à árvore de comandos ---
client.tree.add_command(config_group)
client.tree.add_command(add_group)
client.tree.add_command(remove_group)
client.tree.add_command(search_group)

# --- Execução do Bot ---
if __name__ == "__main__":
    TOKEN = os.getenv("DISCORD_TOKEN")
    if not TOKEN:
        # Tenta carregar do config.json se não for variável de ambiente
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    TOKEN = json.load(f).get("DISCORD_TOKEN")
            except (json.JSONDecodeError, IOError):
                pass
    
    if TOKEN:
        client.run(TOKEN)
    else:
        print("Erro: O DISCORD_TOKEN não foi encontrado. Defina-o como uma variável de ambiente ou no config/config.json.")
