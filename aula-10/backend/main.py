"""
Ponto de entrada da API web com FastAPI.

Este arquivo faz duas funções principais:
1. Expõe rotas JSON (`/api/...`) que o JavaScript do navegador chama para conversar com o agente.
2. Entrega os arquivos estáticos do frontend (`index.html`, CSS e JS) no mesmo endereço,
   evitando problemas de CORS durante o desenvolvimento local.
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

from backend.agent_service import (
    AgentConfigurationError,
    AgentInvocationError,
    FoundryAgentService,
)
from backend.config import get_settings

# Carrega as configurações do `.env` e instancia o serviço do agente uma única vez.
settings = get_settings()
agent_service = FoundryAgentService(settings)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """
    Gerencia o ciclo de vida do servidor FastAPI.
    Tudo antes do `yield` roda ao iniciar; tudo depois do `yield` roda ao desligar.
    """
    yield
    agent_service.close()


app = FastAPI(
    title="Curador Musical • Microsoft Foundry Agent",
    version="1.0.0",
    lifespan=lifespan,
)


# Modelos Pydantic validam automaticamente o JSON recebido e retornado pela API.
class ChatRequest(BaseModel):
    """Corpo esperado no POST `/api/chat`."""

    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    """Corpo retornado pelo POST `/api/chat`."""

    conversation_id: str
    reply: str
    agent_name: str


class ConversationResponse(BaseModel):
    """Corpo retornado ao criar uma conversa vazia no POST `/api/conversations`."""

    conversation_id: str


@app.get("/api/health")
async def health() -> dict:
    """
    Verifica se o `.env` está configurado e se o agente no Foundry responde.
    Usamos `asyncio.to_thread` porque o SDK da Azure é síncrono e não deve travar o event loop.
    """
    return await asyncio.to_thread(agent_service.health_check)


@app.get("/api/agent")
async def agent_metadata() -> dict:
    """Retorna informações básicas do agente e o conteúdo de `agentInstructions.md`."""
    return {
        "title": "Curador Musical & DJ Virtual",
        "subtitle": "Playlists com arco narrativo, descobertas e teoria musical",
        "agent_name": settings.agent_name or "curador-musical",
        "configured": settings.is_configured,
        "instructions": settings.load_instructions(),
    }


@app.post("/api/conversations", response_model=ConversationResponse)
async def create_conversation() -> ConversationResponse:
    """Cria uma nova sessão de conversa no Microsoft Foundry e devolve seu ID."""
    try:
        conversation_id = await asyncio.to_thread(agent_service.create_conversation)
        return ConversationResponse(conversation_id=conversation_id)
    except AgentConfigurationError as exc:
        # 503 (Service Unavailable): servidor funcionando, mas falta configurar o `.env`.
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AgentInvocationError as exc:
        # 502 (Bad Gateway): erro na comunicação com o serviço externo (Microsoft Foundry).
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do usuário, envia ao agente no Foundry e retorna a resposta."""
    cleaned_message = payload.message.strip()
    if not cleaned_message:
        # 422 (Unprocessable Entity): mensagem contendo apenas espaços em branco.
        raise HTTPException(status_code=422, detail="Message cannot be empty.")

    try:
        conversation_id, reply = await asyncio.to_thread(
            agent_service.send_message,
            cleaned_message,
            payload.conversation_id,
        )
        return ChatResponse(
            conversation_id=conversation_id,
            reply=reply,
            agent_name=settings.agent_name,
        )
    except AgentConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AgentInvocationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


# Publica as pastas `/css` e `/js` como arquivos estáticos acessíveis pelo navegador.
if settings.frontend_dir.exists():
    app.mount("/css", StaticFiles(directory=settings.frontend_dir / "css"), name="css")
    app.mount("/js", StaticFiles(directory=settings.frontend_dir / "js"), name="js")


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    """Entrega a página principal (`frontend/index.html`) quando o usuário acessa `/`."""
    index_path = settings.frontend_dir / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(index_path)


if __name__ == "__main__":
    # Permite iniciar o servidor executando diretamente `python -m backend.main`.
    uvicorn.run(
        "backend.main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
    )
