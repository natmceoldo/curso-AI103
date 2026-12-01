"""Microsoft Foundry Agent Service client wrapper."""

import logging
from threading import Lock
from typing import Any

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

from backend.config import Settings

logger = logging.getLogger(__name__)


class AgentConfigurationError(RuntimeError):
    """Raised when required Microsoft Foundry environment variables are missing."""


class AgentInvocationError(RuntimeError):
    """Raised when the Microsoft Foundry agent fails to respond."""


class FoundryAgentService:
    """Manages connection, conversations, and responses for a Foundry-hosted agent."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = Lock()
        self._credential: DefaultAzureCredential | None = None
        self._project_client: AIProjectClient | None = None
        self._openai_client: Any = None
        self._agent: Any = None

    def _ensure_client(self) -> tuple[Any, Any]:
        """Lazily initialize the Foundry project client, OpenAI client, and agent handle."""
        if not self._settings.is_configured:
            raise AgentConfigurationError(
                "Microsoft Foundry environment variables are not configured. "
                "Update PROJECT_ENDPOINT and AGENT_NAME in aula-10/.env."
            )

        with self._lock:
            if self._openai_client is not None and self._agent is not None:
                return self._openai_client, self._agent

            try:
                credential = DefaultAzureCredential()
                project_client = AIProjectClient(
                    endpoint=self._settings.project_endpoint,
                    credential=credential,
                )
                openai_client = project_client.get_openai_client()
                agent = project_client.agents.get(agent_name=self._settings.agent_name)
            except Exception as exc:
                self.close()
                logger.exception("Failed to connect to Microsoft Foundry agent '%s'", self._settings.agent_name)
                hint = ""
                if "DefaultAzureCredential" in str(exc):
                    hint = " Execute 'az login' no terminal e verifique suas credenciais."
                raise AgentInvocationError(
                    f"Não foi possível conectar ao agente '{self._settings.agent_name}' no Microsoft Foundry.{hint}"
                ) from exc

            self._credential = credential
            self._project_client = project_client
            self._openai_client = openai_client
            self._agent = agent
            return self._openai_client, self._agent

    def _agent_reference(self, agent: Any) -> dict[str, str]:
        """Build the agent_reference payload required by the Foundry Responses API."""
        ref: dict[str, str] = {
            "name": agent.name,
            "type": "agent_reference",
        }
        if getattr(agent, "id", None):
            ref["id"] = agent.id
        if self._settings.agent_version:
            ref["version"] = self._settings.agent_version
        return ref

    def health_check(self) -> dict[str, Any]:
        """Check configuration and connectivity to the hosted Foundry agent."""
        if not self._settings.is_configured:
            return {
                "status": "unconfigured",
                "configured": False,
                "agent_name": self._settings.agent_name or None,
                "agent_id": None,
                "message": "Set PROJECT_ENDPOINT and AGENT_NAME in aula-10/.env to connect.",
            }

        try:
            _, agent = self._ensure_client()
            return {
                "status": "ready",
                "configured": True,
                "agent_name": agent.name,
                "agent_id": getattr(agent, "id", None),
                "message": f"Connected to Microsoft Foundry agent '{agent.name}'.",
            }
        except Exception as exc:
            return {
                "status": "error",
                "configured": True,
                "agent_name": self._settings.agent_name,
                "agent_id": None,
                "message": str(exc),
            }

    def create_conversation(self) -> str:
        """Create a new stateful conversation in Microsoft Foundry."""
        openai_client, _ = self._ensure_client()
        try:
            conversation = openai_client.conversations.create(items=[])
            return conversation.id
        except Exception as exc:
            raise AgentInvocationError(f"Failed to create conversation: {exc}") from exc

    def send_message(self, user_message: str, conversation_id: str | None = None) -> tuple[str, str]:
        """Send a user message to the Foundry-hosted agent and return (conversation_id, reply)."""
        openai_client, agent = self._ensure_client()

        active_conversation_id = conversation_id or self.create_conversation()

        try:
            openai_client.conversations.items.create(
                conversation_id=active_conversation_id,
                items=[{"type": "message", "role": "user", "content": user_message}],
            )

            response = openai_client.responses.create(
                conversation=active_conversation_id,
                extra_body={"agent_reference": self._agent_reference(agent)},
                input="",
            )
        except Exception as exc:
            raise AgentInvocationError(f"Error communicating with Microsoft Foundry: {exc}") from exc

        if getattr(response, "status", None) == "failed":
            raise AgentInvocationError(f"Agent response failed: {getattr(response, 'error', 'Unknown error')}")

        reply_text = self._extract_response_text(response)
        if not reply_text:
            raise AgentInvocationError("The agent returned an empty response.")

        return active_conversation_id, reply_text

    @staticmethod
    def _extract_response_text(response: Any) -> str:
        """Extract assistant text from a Foundry Responses API payload."""
        chunks: list[str] = []

        for item in getattr(response, "output", None) or []:
            item_type = getattr(item, "type", "")
            if item_type == "message" and getattr(item, "content", None):
                for content_item in item.content:
                    if getattr(content_item, "type", "") == "output_text" and getattr(content_item, "text", None):
                        chunks.append(content_item.text)
            elif getattr(item, "text", None):
                chunks.append(item.text)

        if chunks:
            return "\n\n".join(chunks).strip()

        return (getattr(response, "output_text", None) or "").strip()

    def close(self) -> None:
        """Release underlying SDK clients."""
        if self._project_client is not None:
            try:
                self._project_client.close()
            except Exception:
                pass
        if self._credential is not None:
            try:
                self._credential.close()
            except Exception:
                pass
        self._project_client = None
        self._openai_client = None
        self._agent = None
        self._credential = None

