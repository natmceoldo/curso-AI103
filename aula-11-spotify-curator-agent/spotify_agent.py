import os
import asyncio
from pathlib import Path
from typing import Annotated, Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from pydantic import Field

# Importações do Microsoft Agent Framework & Azure
from agent_framework import Agent, tool
from agent_framework.foundry import FoundryChatClient
from azure.identity.aio import AzureCliCredential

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
_CACHE_PATH = str(Path(__file__).parent / ".cache")
_ALLOW_BROWSER_AUTH = False


def get_spotify_auth_manager(open_browser: bool = False) -> SpotifyOAuth:
    """Cria e retorna o gerenciador OAuth2 do Spotify."""
    client_id = os.getenv("SPOTIPY_CLIENT_ID")
    client_secret = os.getenv("SPOTIPY_CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI")

    if not client_id or not client_secret or not redirect_uri:
        raise RuntimeError(
            "Credenciais do Spotify não configuradas. "
            "Verifique SPOTIPY_CLIENT_ID, SPOTIPY_CLIENT_SECRET e SPOTIPY_REDIRECT_URI no .env."
        )

    return SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=SPOTIFY_SCOPES,
        cache_path=_CACHE_PATH,
        open_browser=open_browser,
    )


def get_spotify_client(open_browser: bool = False) -> spotipy.Spotify:
    """Inicializa e retorna o cliente autenticado do Spotify."""
    auth_manager = get_spotify_auth_manager(open_browser=open_browser)
    if not open_browser:
        token_info = auth_manager.validate_token(auth_manager.cache_handler.get_cached_token())
        if not token_info:
            raise RuntimeError(
                "Spotify não autenticado. Conecte sua conta do Spotify antes de usar as ferramentas."
            )
    return spotipy.Spotify(auth_manager=auth_manager)


def get_spotify_status() -> Dict[str, Any]:
    """Verifica o status atual da conexão com o Spotify sem abrir o navegador."""
    try:
        auth_manager = get_spotify_auth_manager(open_browser=False)
    except Exception as exc:
        return {
            "configured": False,
            "connected": False,
            "user": None,
            "authorize_url": None,
            "error": str(exc),
        }

    try:
        token_info = auth_manager.validate_token(auth_manager.cache_handler.get_cached_token())
        if not token_info:
            return {
                "configured": True,
                "connected": False,
                "user": None,
                "authorize_url": auth_manager.get_authorize_url(),
                "error": None,
            }

        client = spotipy.Spotify(auth_manager=auth_manager)
        profile = client.current_user()
        images = profile.get("images") or []
        return {
            "configured": True,
            "connected": True,
            "user": {
                "id": profile.get("id"),
                "display_name": profile.get("display_name") or profile.get("id"),
                "image_url": images[0].get("url") if images else None,
                "profile_url": (profile.get("external_urls") or {}).get("spotify"),
            },
            "authorize_url": None,
            "error": None,
        }
    except Exception as exc:
        return {
            "configured": True,
            "connected": False,
            "user": None,
            "authorize_url": auth_manager.get_authorize_url(),
            "error": str(exc),
        }


# ==============================================================================
# FERRAMENTAS (TOOLS) DO AGENTE
# ==============================================================================

@tool(approval_mode="never_require")
def buscar_musica_spotify(
    nome_musica: Annotated[str, Field(description="Nome exato ou aproximado da música")],
    artista: Annotated[str, Field(description="Nome do artista ou banda principal")],
) -> str:
    """
    Busca uma faixa real no catálogo do Spotify para verificar se ela existe
    e obter sua URI oficial (ex: spotify:track:4cOdK2wGLETKBW3PvgPWqT).
    """
    try:
        sp = get_spotify_client(open_browser=_ALLOW_BROWSER_AUTH)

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
        nome_oficial = faixa.get("name", nome_musica)
        artista_oficial = ", ".join(a.get("name", "") for a in faixa.get("artists", []))
        uri = faixa.get("uri", "")
        album = faixa.get("album") or {}
        album_nome = album.get("name", "")
        ano = (album.get("release_date") or "")[:4]
        imagens = album.get("images") or []
        capa_url = imagens[0].get("url", "") if imagens else ""
        track_url = (faixa.get("external_urls") or {}).get("spotify", "")

        return (
            f"ENCONTRADA | Música: {nome_oficial} | Artista: {artista_oficial} | "
            f"Ano: {ano} | Álbum: {album_nome} | URI: {uri} | Capa: {capa_url} | Link: {track_url}"
        )

    except Exception as e:
        return f"Erro ao buscar música no Spotify: {str(e)}"


@tool(approval_mode="never_require")
def criar_playlist_spotify(
    nome_playlist: Annotated[str, Field(description="Título criativo para a playlist")],
    descricao: Annotated[str, Field(description="Descrição curta e envolvente da atmosfera da playlist")],
    track_uris: Annotated[List[str], Field(description="Lista ordenada de URIs reais do Spotify (ex: ['spotify:track:...'])")],
    publica: Annotated[bool, Field(description="Define se a playlist será pública (True) ou privada (False). Padrão: True")] = True,
) -> str:
    """
    Cria efetivamente a playlist na conta do usuário no Spotify e adiciona todas as faixas.
    ATENÇÃO: Só deve ser chamada APÓS aprovação explícita do usuário.
    """
    try:
        sp = get_spotify_client(open_browser=_ALLOW_BROWSER_AUTH)

        # 1. Filtra apenas URIs válidas antes de criar a playlist
        uris_validas = [
            uri for uri in track_uris
            if isinstance(uri, str) and uri.startswith("spotify:track:")
        ]
        if not uris_validas:
            return "Erro: Nenhuma URI válida do Spotify foi fornecida para adicionar à playlist."

        # 2. Cria a playlist vazia na conta do usuário autenticado (POST /v1/me/playlists)
        nova_playlist = sp.current_user_playlist_create(
            name=nome_playlist,
            public=publica,
            description=descricao,
        )
        playlist_id = nova_playlist["id"]
        playlist_url = (nova_playlist.get("external_urls") or {}).get("spotify", "")

        # 3. Adiciona as músicas em lotes de até 100 faixas (limite da API do Spotify)
        for i in range(0, len(uris_validas), 100):
            sp.playlist_add_items(playlist_id=playlist_id, items=uris_validas[i : i + 100])

        return (
            f"SUCESSO! Playlist '{nome_playlist}' criada com {len(uris_validas)} faixas.\n"
            f"Link direto para ouvir: {playlist_url}"
        )

    except Exception as e:
        return f"Erro ao criar playlist no Spotify: {str(e)}"


# ==============================================================================
# INSTRUÇÕES DO AGENTE (SYSTEM PROMPT)
# ==============================================================================
def carregar_instrucoes(caminho_relativo: str = "prompts/curator_spotify.md") -> str:
    """Lê o arquivo de instruções do agente a partir do diretório do script."""
    script_dir = Path(__file__).parent
    prompt_path = script_dir / caminho_relativo

    if not prompt_path.exists():
        raise FileNotFoundError(f"Arquivo de instruções não encontrado em: {prompt_path}")

    return prompt_path.read_text(encoding="utf-8")


def create_curator_agent(
    credential: Optional[AzureCliCredential] = None,
) -> Tuple[Agent, FoundryChatClient]:
    """Cria e retorna uma instância configurada do agente CuradorSpotify."""
    project_endpoint = os.getenv("PROJECT_ENDPOINT")
    model_name = os.getenv("MODEL_DEPLOYMENT_NAME")

    if not project_endpoint or not model_name:
        raise RuntimeError(
            "Configurações do Microsoft AI Foundry ausentes. "
            "Verifique PROJECT_ENDPOINT e MODEL_DEPLOYMENT_NAME no .env."
        )

    cred = credential or AzureCliCredential()
    client = FoundryChatClient(
        project_endpoint=project_endpoint,
        model=model_name,
        credential=cred,
    )

    agent = Agent(
        client=client,
        name="CuradorSpotify",
        instructions=carregar_instrucoes(),
        tools=[buscar_musica_spotify, criar_playlist_spotify],
    )
    return agent, client


# ==============================================================================
# LOOP PRINCIPAL DE EXECUÇÃO (CLI)
# ==============================================================================

async def main():
    global _ALLOW_BROWSER_AUTH
    _ALLOW_BROWSER_AUTH = True

    os.system("cls" if os.name == "nt" else "clear")
    print("🎧 Inicializando Agente Curador Musical (Microsoft AI Foundry + Spotify)...")

    # Valida autenticação no Spotify antes de iniciar o chat
    try:
        sp = get_spotify_client(open_browser=True)
        user_info = sp.current_user()
        print(f"✅ Conectado ao Spotify como: {user_info['display_name']}\n")
    except Exception as e:
        print(f"❌ Erro ao autenticar no Spotify. Verifique seu .env: {e}")
        return

    async with AzureCliCredential() as credential:
        agent, _ = create_curator_agent(credential=credential)
        async with agent:
            # Cria uma sessão para manter o histórico da conversa entre turnos
            session = agent.create_session()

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
                    response = await agent.run(user_input, session=session)
                    print(f"\n🤖 Curador:\n{response.text}\n")
                    print("-" * 60 + "\n")
                except Exception as e:
                    print(f"\n❌ Erro durante a execução do agente: {e}\n")


if __name__ == "__main__":
    asyncio.run(main())
