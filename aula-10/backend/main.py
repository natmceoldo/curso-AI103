"""FastAPI application serving the API and static frontend."""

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

settings = get_settings()
agent_service = FoundryAgentService(settings)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure Foundry SDK resources are cleaned up on shutdown."""
    yield
    agent_service.close()


app = FastAPI(
    title="Curador Musical • Microsoft Foundry Agent",
    version="1.0.0",
    lifespan=lifespan,
)


class ChatRequest(BaseModel):
    """Incoming chat message payload."""

    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    """Agent reply payload."""

    conversation_id: str
    reply: str
    agent_name: str


class ConversationResponse(BaseModel):
    """Newly created conversation identifier."""

    conversation_id: str


@app.get("/api/health")
async def health() -> dict:
    """Return agent connectivity and configuration status."""
    return await asyncio.to_thread(agent_service.health_check)


@app.get("/api/agent")
async def agent_metadata() -> dict:
    """Return agent profile and instructions from agentInstructions.md."""
    return {
        "title": "Curador Musical & DJ Virtual",
        "subtitle": "Playlists com arco narrativo, descobertas e teoria musical",
        "agent_name": settings.agent_name or "curador-musical",
        "configured": settings.is_configured,
        "instructions": settings.load_instructions(),
    }


@app.post("/api/conversations", response_model=ConversationResponse)
async def create_conversation() -> ConversationResponse:
    """Start a fresh conversation thread on Microsoft Foundry."""
    try:
        conversation_id = await asyncio.to_thread(agent_service.create_conversation)
        return ConversationResponse(conversation_id=conversation_id)
    except AgentConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AgentInvocationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest) -> ChatResponse:
    """Forward a user prompt to the Microsoft Foundry agent and return its reply."""
    cleaned_message = payload.message.strip()
    if not cleaned_message:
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


if settings.frontend_dir.exists():
    app.mount("/css", StaticFiles(directory=settings.frontend_dir / "css"), name="css")
    app.mount("/js", StaticFiles(directory=settings.frontend_dir / "js"), name="js")


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    """Serve the main single-page web interface."""
    index_path = settings.frontend_dir / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(index_path)


if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
    )

