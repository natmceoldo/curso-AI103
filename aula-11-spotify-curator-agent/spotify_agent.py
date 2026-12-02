import os
import asyncio
from typing import Annotated, List
from dotenv import load_dotenv
from pydantic import Field
from pathlib import Path

# Importações do Microsoft Agent Framework & Azure
from agent_framework import tool, Agent
from agent_framework.foundry import FoundryChatClient
from azure.identity import AzureCliCredential

# Importações do Spotify (Spotipy)
import spotipy
from spotipy.oauth2 import SpotifyOAuth

# Carrega as variáveis de ambiente do arquivo .env
load_dotenv()

# ==============================================================================
# CONFIGURAÇÃO DO CLIENTE SPOTIFY (AUTENTICAÇÃO OAUTH2)
# ==============================================================================
# Escopos necessários para criar playlists públicas e privadas na conta do usuário
SPOTIFY_SCOPES = "playlist-modify-public playlist-modify-private"

def get_spotify_client() -> spotipy.Spotify:
    """
    Inicializa e retorna o cliente autenticado do Spotify.
    Na primeira execução, abrirá uma aba no navegador para você autorizar o acesso
    e salvará um arquivo oculto '.cache' com o token para os próximos usos.
    """
    auth_manager = SpotifyOAuth(
        client_id=os.getenv("SPOTIPY_CLIENT_ID"),
        client_secret=os.getenv("SPOTIPY_CLIENT_SECRET"),
        redirect_uri=os.getenv("SPOTIPY_REDIRECT_URI"),
        scope=SPOTIFY_SCOPES,
        open_browser=True
    )
    return spotipy.Spotify(auth_manager=auth_manager)

# Instancia o cliente globalmente para ser reutilizado pelas tools do agente
sp = get_spotify_client()


# ==============================================================================
# FERRAMENTAS (TOOLS) DO AGENTE
# ==============================================================================

@tool(approval_mode="never_require")
def buscar_musica_spotify(
    nome_musica: Annotated[str, Field(description="Nome exato ou aproximado da música")],
    artista: Annotated[str, Field(description="Nome do artista ou banda principal")]
) -> str:
    """
    Busca uma faixa real no catálogo do Spotify para verificar se ela existe
    e obter sua URI oficial (ex: spotify:track:4cOdK2wGLETKBW3PvgPWqT).
    """
    try:
        # Monta uma query estruturada para maior precisão na API do Spotify
        query = f"track:{nome_musica} artist:{artista}"
        resultado = sp.search(q=query, type="track", limit=1)
        itens = resultado.get("tracks", {}).get("items", [])

        # Fallback: se a busca estrita falhar, tenta uma busca aberta
        if not itens:
            resultado = sp.search(q=f"{nome_musica} {artista}", type="track", limit=1)
            itens = resultado.get("tracks", {}).get("items", [])

        if not itens:
            return f"NÃO ENCONTRADA: A música '{nome_musica}' de '{artista}' não foi localizada no Spotify."

        faixa = itens[0]
        nome_oficial = faixa["name"]
        artista_oficial = ", ".join([a["name"] for a in faixa["artists"]])
        uri = faixa["uri"]
        ano = faixa["album"]["release_date"][:4]

        return f"ENCONTRADA | Música: {nome_oficial} | Artista: {artista_oficial} | Ano: {ano} | URI: {uri}"

    except Exception as e:
        return f"Erro ao buscar música no Spotify: {str(e)}"


@tool(approval_mode="never_require")
def criar_playlist_spotify(
    nome_playlist: Annotated[str, Field(description="Título criativo para a playlist")],
    descricao: Annotated[str, Field(description="Descrição curta e envolvente da atmosfera da playlist")],
    track_uris: Annotated[List[str], Field(description="Lista ordenada de URIs reais do Spotify (ex: ['spotify:track:...'])")],
    publica: Annotated[bool, Field(description="Define se a playlist será pública (True) ou privada (False). Padrão: True")] = True
) -> str:
    """
    Cria efetivamente a playlist na conta do usuário no Spotify e adiciona todas as faixas.
    ATENÇÃO: Só deve ser chamada APÓS aprovação explícita do usuário.
    """
    try:
        # 1. Obtém o ID do usuário logado no Spotify
        usuario_atual = sp.current_user()
        user_id = usuario_atual["id"]

        # 2. Cria a playlist vazia na conta do usuário
        nova_playlist = sp.user_playlist_create(
            user=user_id,
            name=nome_playlist,
            public=publica,
            description=descricao
        )
        playlist_id = nova_playlist["id"]
        playlist_url = nova_playlist["external_urls"]["spotify"]

        # 3. Filtra apenas URIs válidas para evitar falhas na inserção
        uris_validas = [uri for uri in track_uris if uri.startswith("spotify:track:")]
        
        if not uris_validas:
            return "Erro: Nenhuma URI válida do Spotify foi fornecida para adicionar à playlist."

        # 4. Adiciona as músicas à playlist criada
        sp.playlist_add_items(playlist_id=playlist_id, items=uris_validas)

        return (
            f"SUCESSO! Playlist '{nome_playlist}' criada com {len(uris_validas)} faixas.\n"
            f"Link direto para ouvir: {playlist_url}"
        )

    except Exception as e:
        return f"Erro ao criar playlist no Spotify: {str(e)}"


# ==============================================================================
# INSTRUÇÕES DO AGENTE (SYSTEM PROMPT)
# ==============================================================================
# função que carrega instruções no agente que estão em arquivo separado
def carregar_instrucoes(caminho_relativo: str = "prompts/curador_spotify.md") -> str:
    """Lê o arquivo de instruções do agente a partir do diretório do script."""
    script_dir = Path(__file__).parent
    prompt_path = script_dir / caminho_relativo
    
    if not prompt_path.exists():
        raise FileNotFoundError(f"Arquivo de instruções não encontrado em: {prompt_path}")
        
    return prompt_path.read_text(encoding="utf-8")



# ==============================================================================
# LOOP PRINCIPAL DE EXECUÇÃO
# ==============================================================================

async def main():
    # Limpa o terminal
    os.system('cls' if os.name == 'nt' else 'clear')

    print("🎧 Inicializando Agente Curador Musical (Microsoft AI Foundry + Spotify)...")
    
    # Valida autenticação no Spotify antes de iniciar o chat
    try:
        user_info = sp.current_user()
        print(f"✅ Conectado ao Spotify como: {user_info['display_name']}\n")
    except Exception as e:
        print(f"❌ Erro ao autenticar no Spotify. Verifique seu .env: {e}")
        return

    # Cria o cliente do Microsoft AI Foundry usando credenciais do Azure CLI (`az login`)
    client = FoundryChatClient(
        project_endpoint=os.getenv("PROJECT_ENDPOINT"),
        model=os.getenv("MODEL_DEPLOYMENT_NAME"),
        credential=AzureCliCredential()
    )

    # Inicializa o agente registrando as duas ferramentas do Spotify
    async with Agent(
        client=client,
        name="CuradorSpotify",
        instructions=carregar_instrucoes(),
        tools=[buscar_musica_spotify, criar_playlist_spotify],
    ) as agent:
        
        # Cria uma thread (sessão) para manter o histórico da conversa entre turnos
        # Isso permite que o agente lembre das URIs buscadas quando você responder "Aprovado!"
        thread = agent.get_new_thread()

        print("🤖 Curador: Olá! Que tipo de playlist você quer criar hoje? (Digite 'sair' para encerrar)\n")

        while True:
            user_input = input("Você: ").strip()
            
            if not user_input:
                continue
            if user_input.lower() in ["sair", "exit", "quit"]:
                print("\nAté a próxima! Boas músicas! 🎶")
                break

            print("\n⏳ Processando (buscando faixas / pensando)...")
            try:
                # Executa o agente passando a mensagem atual e a thread com o histórico
                response = await agent.run(user_input, thread=thread)
                print(f"\n🤖 Curador:\n{response}\n")
                print("-" * 60 + "\n")
            except Exception as e:
                print(f"\n❌ Erro durante a execução do agente: {e}\n")


if __name__ == "__main__":
    asyncio.run(main())