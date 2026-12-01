"""
Serviço de integração com o agente hospedado no Microsoft Foundry.

Este módulo isola toda a comunicação com os SDKs da Azure (`azure-identity` e
`azure-ai-projects`) para que o restante da aplicação (rotas FastAPI) não precise
conhecer detalhes de autenticação, threads de conversa ou formato de resposta da API.
"""

import logging
from threading import Lock
from typing import Any

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

from backend.config import Settings

logger = logging.getLogger(__name__)


class AgentConfigurationError(RuntimeError):
    """Erro lançado quando faltam variáveis obrigatórias no `.env` (HTTP 503 na API)."""


class AgentInvocationError(RuntimeError):
    """Erro lançado quando ocorre falha de conexão, autenticação ou resposta do Foundry (HTTP 502)."""


class FoundryAgentService:
    """
    Gerencia a conexão com o Microsoft Foundry, criação de conversas e envio de mensagens.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        # `Lock()` garante que duas requisições simultâneas não criem o cliente ao mesmo tempo.
        self._lock = Lock()
        # Os clientes abaixo começam como `None` (inicialização preguiçosa / lazy loading):
        # assim o servidor web sobe mesmo antes de o usuário configurar o `.env`.
        self._credential: DefaultAzureCredential | None = None
        self._project_client: AIProjectClient | None = None
        self._openai_client: Any = None
        self._agent: Any = None

    def _ensure_client(self) -> tuple[Any, Any]:
        """
        Garante que o cliente OpenAI do projeto e a referência do agente já estão conectados.
        Se já estiverem em memória, reaproveita sem reconectar a cada mensagem.
        """
        if not self._settings.is_configured:
            raise AgentConfigurationError(
                "Microsoft Foundry environment variables are not configured. "
                "Update PROJECT_ENDPOINT and AGENT_NAME in aula-10/.env."
            )

        with self._lock:
            if self._openai_client is not None and self._agent is not None:
                return self._openai_client, self._agent

            try:
                # `DefaultAzureCredential` tenta autenticar automaticamente usando seu login local
                # (ex.: `az login` no Azure CLI, VS Code ou Managed Identity em produção).
                credential = DefaultAzureCredential()
                project_client = AIProjectClient(
                    endpoint=self._settings.project_endpoint,
                    credential=credential,
                )
                # O `AIProjectClient` fornece um cliente compatível com a Responses API da OpenAI.
                openai_client = project_client.get_openai_client()
                # Busca os metadados (nome, id) do agente já publicado no portal do Microsoft Foundry.
                agent = project_client.agents.get(agent_name=self._settings.agent_name)
            except Exception as exc:
                # Limpa referências parciais se algo falhar no meio da conexão.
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
        """
        Monta o dicionário `agent_reference` exigido pela Responses API do Foundry
        para saber qual agente hospedado deve responder à conversa.
        """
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
        """
        Verifica o estado atual da configuração e da conexão com o agente.
        Usado pelo endpoint `GET /api/health` para atualizar o selo de status na tela.
        """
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
        """Cria uma nova conversa (thread com histórico persistido no Foundry) e retorna seu ID."""
        openai_client, _ = self._ensure_client()
        try:
            conversation = openai_client.conversations.create(items=[])
            return conversation.id
        except Exception as exc:
            raise AgentInvocationError(f"Failed to create conversation: {exc}") from exc

    def send_message(self, user_message: str, conversation_id: str | None = None) -> tuple[str, str]:
        """
        Envia uma mensagem do usuário para o agente e devolve `(conversation_id, texto_resposta)`.

        Fluxo na API do Microsoft Foundry:
        1. Garante que existe um `conversation_id` (cria um novo na primeira mensagem).
        2. Adiciona a mensagem do usuário ao histórico da conversa (`conversations.items.create`).
        3. Pede ao agente para gerar a próxima resposta (`responses.create` com `agent_reference`).
        4. Extrai o texto final da resposta retornada.
        """
        openai_client, agent = self._ensure_client()

        active_conversation_id = conversation_id or self.create_conversation()

        try:
            # 1. Registra a pergunta do usuário dentro da conversa no Foundry.
            openai_client.conversations.items.create(
                conversation_id=active_conversation_id,
                items=[{"type": "message", "role": "user", "content": user_message}],
            )

            # 2. Executa o agente sobre o histórico acumulado dessa conversa.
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
        """
        Extrai o texto da resposta do agente percorrendo `response.output`.
        A Responses API pode retornar uma lista de blocos (`message` -> `content` -> `output_text`).
        Se não encontrar blocos estruturados, usa `response.output_text` como alternativa.
        """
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
        """Fecha os clientes SDK abertos para liberar conexões ao desligar o servidor."""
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
