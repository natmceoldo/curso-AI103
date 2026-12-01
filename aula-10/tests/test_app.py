"""
Testes automatizados do backend e da estrutura do frontend.

Usamos `unittest.mock` (objetos simulados) para testar toda a lógica sem precisar
de acesso real à internet nem de credenciais válidas do Microsoft Foundry.
"""

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from backend.agent_service import (
    AgentConfigurationError,
    AgentInvocationError,
    FoundryAgentService,
)
from backend.config import Settings
from backend.main import app


class BackendUnitTests(unittest.TestCase):
    """Testes unitários e de contrato para configuração, serviço Foundry e rotas FastAPI."""

    def _make_settings(
        self,
        endpoint: str = "your_project_endpoint_here",
        agent_name: str = "your_agent_name_here",
    ) -> Settings:
        """Cria um objeto `Settings` apontando para os diretórios reais de `aula-10/`."""
        base_dir = Path(__file__).resolve().parent.parent
        return Settings(
            project_endpoint=endpoint,
            agent_name=agent_name,
            agent_version="",
            host="127.0.0.1",
            port=8000,
            instructions_path=base_dir / "agentInstructions.md",
            frontend_dir=base_dir / "frontend",
        )

    def test_unconfigured_service_health_and_error(self) -> None:
        """Garante que valores de exemplo no `.env` não tentam conectar na Azure."""
        service = FoundryAgentService(self._make_settings())
        status = service.health_check()
        self.assertEqual(status["status"], "unconfigured")
        self.assertFalse(status["configured"])

        # Tentar enviar mensagem sem `.env` configurado deve gerar `AgentConfigurationError`.
        with self.assertRaises(AgentConfigurationError):
            service.send_message("Oi")

    def test_configured_service_send_message_and_extract(self) -> None:
        """Simula o `AIProjectClient` para validar criação de conversa e extração de texto."""
        settings = self._make_settings(
            endpoint="https://example.services.ai.azure.com/api/projects/demo",
            agent_name="curador-musical",
        )
        service = FoundryAgentService(settings)

        # `SimpleNamespace` e `MagicMock` imitam os objetos retornados pelo SDK da Azure.
        mock_agent = SimpleNamespace(name="curador-musical", id="agent_123")
        mock_openai = MagicMock()
        mock_openai.conversations.create.return_value = SimpleNamespace(id="conv_abc")
        mock_openai.responses.create.return_value = SimpleNamespace(
            status="completed",
            output=[
                SimpleNamespace(
                    type="message",
                    content=[SimpleNamespace(type="output_text", text="1. Track One — Artist (2020)")],
                )
            ],
            output_text="",
        )

        mock_project_client = MagicMock()
        mock_project_client.get_openai_client.return_value = mock_openai
        mock_project_client.agents.get.return_value = mock_agent

        # `patch` substitui temporariamente as classes reais da Azure pelas versões simuladas.
        with (
            patch("backend.agent_service.DefaultAzureCredential", return_value=MagicMock()),
            patch("backend.agent_service.AIProjectClient", return_value=mock_project_client),
        ):
            status = service.health_check()
            self.assertEqual(status["status"], "ready")
            self.assertEqual(status["agent_name"], "curador-musical")

            conv_id, reply = service.send_message("Playlist rock 90s")
            self.assertEqual(conv_id, "conv_abc")
            self.assertIn("Track One", reply)

            mock_openai.conversations.items.create.assert_called_once()
            _, kwargs = mock_openai.responses.create.call_args
            self.assertEqual(
                kwargs["extra_body"]["agent_reference"],
                {"name": "curador-musical", "id": "agent_123", "type": "agent_reference"},
            )

    def test_failed_response_raises_invocation_error(self) -> None:
        """Verifica se respostas com `status='failed'` viram `AgentInvocationError`."""
        settings = self._make_settings(
            endpoint="https://example.services.ai.azure.com/api/projects/demo",
            agent_name="curador-musical",
        )
        service = FoundryAgentService(settings)
        service._openai_client = MagicMock()
        service._agent = SimpleNamespace(name="curador-musical", id="agent_123")
        service._openai_client.responses.create.return_value = SimpleNamespace(
            status="failed",
            error="rate_limit",
            output=[],
            output_text="",
        )

        with self.assertRaises(AgentInvocationError):
            service.send_message("Oi", conversation_id="conv_existing")

    def test_frontend_assets_and_routes_registered(self) -> None:
        """Confirma que todas as rotas da API e arquivos estáticos existem."""
        route_paths = {route.path for route in app.routes}
        self.assertIn("/", route_paths)
        self.assertIn("/api/health", route_paths)
        self.assertIn("/api/agent", route_paths)
        self.assertIn("/api/conversations", route_paths)
        self.assertIn("/api/chat", route_paths)

        settings = self._make_settings()
        self.assertTrue((settings.frontend_dir / "index.html").exists())
        self.assertTrue((settings.frontend_dir / "css" / "styles.css").exists())
        self.assertTrue((settings.frontend_dir / "js" / "app.js").exists())
        self.assertIn("Curador Musical", settings.load_instructions())


if __name__ == "__main__":
    unittest.main()
