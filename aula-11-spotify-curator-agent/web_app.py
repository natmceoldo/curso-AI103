import asyncio
import json
import os
import re
import threading
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from azure.identity.aio import AzureCliCredential
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from spotify_agent import (
    _CACHE_PATH,
    create_curator_agent,
    get_spotify_auth_manager,
    get_spotify_status,
)

load_dotenv()

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"

_spotify_auth_lock = threading.Lock()
_spotify_auth_in_progress = False


def _parse_track_result(result_text: str) -> Optional[Dict[str, str]]:
    """Extrai metadados estruturados do retorno de buscar_musica_spotify."""
    if not result_text or not result_text.startswith("ENCONTRADA |"):
        return None

    fields: Dict[str, str] = {}
    for part in result_text.split(" | ")[1:]:
        if ": " in part:
            key, val = part.split(": ", 1)
            fields[key.strip()] = val.strip()

    uri = fields.get("URI", "")
    if not uri:
        return None

    return {
        "name": fields.get("Música", ""),
        "artist": fields.get("Artista", ""),
        "year": fields.get("Ano", ""),
        "album": fields.get("Álbum", ""),
        "uri": uri,
        "cover_url": fields.get("Capa", ""),
        "spotify_url": fields.get("Link", ""),
    }


def _parse_playlist_result(result_text: str) -> Optional[Dict[str, Any]]:
    """Extrai nome, quantidade de faixas e link do retorno de criar_playlist_spotify."""
    if not result_text or not result_text.startswith("SUCESSO!"):
        return None

    name_match = re.search(r"Playlist '(.+?)' criada com (\d+) faixas", result_text)
    url_match = re.search(r"https?://open\.spotify\.com/\S+", result_text)

    return {
        "name": name_match.group(1) if name_match else "Playlist criada",
        "track_count": int(name_match.group(2)) if name_match else 0,
        "url": url_match.group(0) if url_match else "",
    }


def _sse_event(event: str, data: Any) -> str:
    """Formata um evento Server-Sent Events (SSE)."""
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.agent = None
    app.state.credential = None
    app.state.agent_error = None
    app.state.sessions = {}

    credential = AzureCliCredential()
    try:
        agent, _ = create_curator_agent(credential=credential)
        await agent.open()
        app.state.agent = agent
        app.state.credential = credential
    except Exception as exc:
        await credential.close()
        app.state.agent_error = str(exc)

    try:
        yield
    finally:
        if app.state.agent is not None:
            await app.state.agent.close()
        if app.state.credential is not None:
            await app.state.credential.close()


app = FastAPI(
    title="Spotify Curator Agent",
    description="Interface web para o Agente Curador Musical com Microsoft Foundry e Spotify",
    lifespan=lifespan,
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str


class SpotifyExchangeRequest(BaseModel):
    callback_url_or_code: str


def _get_or_create_session(session_id: Optional[str]) -> tuple[str, Dict[str, Any]]:
    agent = app.state.agent
    if agent is None:
        raise HTTPException(
            status_code=503,
            detail=app.state.agent_error or "Agente não inicializado. Verifique as configurações do Foundry.",
        )

    sessions: Dict[str, Dict[str, Any]] = app.state.sessions
    if session_id and session_id in sessions:
        return session_id, sessions[session_id]

    new_id = session_id or uuid.uuid4().hex
    sessions[new_id] = {
        "session": agent.create_session(session_id=new_id),
        "lock": asyncio.Lock(),
        "tracks": [],
        "playlist": None,
    }
    return new_id, sessions[new_id]


@app.get("/")
async def index():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend não encontrado em static/index.html")
    return FileResponse(index_path)


@app.get("/api/status")
async def api_status():
    spotify_status = await asyncio.to_thread(get_spotify_status)
    endpoint = os.getenv("PROJECT_ENDPOINT") or ""
    model = os.getenv("MODEL_DEPLOYMENT_NAME") or ""

    return {
        "foundry": {
            "configured": bool(endpoint and model),
            "model": model or None,
            "agent_ready": app.state.agent is not None,
            "error": app.state.agent_error,
        },
        "spotify": spotify_status,
        "spotify_auth_in_progress": _spotify_auth_in_progress,
    }


@app.post("/api/spotify/connect")
async def api_spotify_connect():
    global _spotify_auth_in_progress

    try:
        auth_manager = get_spotify_auth_manager(open_browser=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    authorize_url = auth_manager.get_authorize_url()

    with _spotify_auth_lock:
        if not _spotify_auth_in_progress:
            _spotify_auth_in_progress = True

            def _run_oauth_flow():
                global _spotify_auth_in_progress
                try:
                    auth_manager.get_access_token(as_dict=True)
                except Exception:
                    pass
                finally:
                    with _spotify_auth_lock:
                        _spotify_auth_in_progress = False

            threading.Thread(target=_run_oauth_flow, daemon=True).start()

    return {
        "started": True,
        "authorize_url": authorize_url,
        "message": "Autorize o acesso ao Spotify na aba aberta ou usando o link fornecido.",
    }


@app.post("/api/spotify/exchange")
async def api_spotify_exchange(body: SpotifyExchangeRequest):
    raw = body.callback_url_or_code.strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Informe a URL de redirecionamento ou o código de autorização.")

    try:
        auth_manager = get_spotify_auth_manager(open_browser=False)
        code = auth_manager.parse_response_code(raw) if "code=" in raw else raw
        await asyncio.to_thread(auth_manager.get_access_token, code, True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Falha ao concluir autenticação do Spotify: {exc}")

    return await asyncio.to_thread(get_spotify_status)


@app.post("/api/spotify/disconnect")
async def api_spotify_disconnect():
    cache_file = Path(_CACHE_PATH)
    if cache_file.exists():
        cache_file.unlink()
    return await asyncio.to_thread(get_spotify_status)


@app.post("/api/sessions")
async def api_create_session():
    session_id, _ = _get_or_create_session(None)
    return {"session_id": session_id}


@app.post("/api/chat/stream")
async def api_chat_stream(body: ChatRequest):
    user_message = body.message.strip()
    if not user_message:
        raise HTTPException(status_code=400, detail="A mensagem não pode estar vazia.")

    session_id, session_entry = _get_or_create_session(body.session_id)
    agent = app.state.agent

    async def event_generator():
        yield _sse_event("session", {"session_id": session_id})

        async with session_entry["lock"]:
            call_names: Dict[str, str] = {}
            emitted_calls: set[str] = set()
            text_chunks: List[str] = []
            turn_tracks: List[Dict[str, str]] = []
            seen_uris = {t["uri"] for t in session_entry["tracks"]}
            turn_playlist: Optional[Dict[str, Any]] = None

            try:
                stream = agent.run(
                    user_message,
                    stream=True,
                    session=session_entry["session"],
                )

                async for update in stream:
                    for content in getattr(update, "contents", []) or []:
                        ctype = getattr(content, "type", None)

                        if ctype == "text" and getattr(content, "text", None):
                            chunk = content.text
                            text_chunks.append(chunk)
                            yield _sse_event("delta", {"text": chunk})

                        elif ctype == "function_call":
                            call_id = getattr(content, "call_id", None) or ""
                            name = getattr(content, "name", None) or ""
                            if call_id and name:
                                call_names[call_id] = name
                                if call_id not in emitted_calls:
                                    emitted_calls.add(call_id)
                                    yield _sse_event(
                                        "tool_call",
                                        {"call_id": call_id, "name": name},
                                    )

                        elif ctype == "function_result":
                            call_id = getattr(content, "call_id", None) or ""
                            tool_name = call_names.get(call_id, "")
                            raw_result = getattr(content, "result", None)
                            result_text = (
                                raw_result if isinstance(raw_result, str) else str(raw_result or "")
                            )

                            track = None
                            if tool_name == "buscar_musica_spotify" or result_text.startswith("ENCONTRADA |"):
                                track = _parse_track_result(result_text)
                                if track and track["uri"] not in seen_uris:
                                    seen_uris.add(track["uri"])
                                    turn_tracks.append(track)
                                    session_entry["tracks"].append(track)

                            playlist = None
                            if tool_name == "criar_playlist_spotify" or result_text.startswith("SUCESSO!"):
                                playlist = _parse_playlist_result(result_text)
                                if playlist:
                                    turn_playlist = playlist
                                    session_entry["playlist"] = playlist

                            yield _sse_event(
                                "tool_result",
                                {
                                    "call_id": call_id,
                                    "name": tool_name,
                                    "result": result_text,
                                    "track": track,
                                    "playlist": playlist,
                                },
                            )

                        elif ctype == "error":
                            err_msg = getattr(content, "message", None) or "Erro durante a resposta do agente."
                            yield _sse_event("error", {"message": err_msg})

                final_response = await stream.get_final_response()
                full_text = getattr(final_response, "text", None) or "".join(text_chunks)

                yield _sse_event(
                    "done",
                    {
                        "session_id": session_id,
                        "full_text": full_text,
                        "tracks": turn_tracks,
                        "playlist": turn_playlist,
                        "awaiting_approval": bool(turn_tracks) and turn_playlist is None,
                    },
                )

            except Exception as exc:
                yield _sse_event(
                    "error",
                    {"message": f"Erro ao executar o agente: {exc}"},
                )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("web_app:app", host="127.0.0.1", port=8000, reload=True)
