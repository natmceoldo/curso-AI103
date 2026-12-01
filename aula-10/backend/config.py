"""
Módulo de configuração da aplicação.

Responsável por carregar as variáveis de ambiente do arquivo `.env`,
validar se os dados do Microsoft Foundry foram preenchidos e localizar
arquivos importantes do projeto (como `agentInstructions.md` e `frontend/`).
"""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

# `Path(__file__).resolve()` pega o caminho absoluto deste arquivo (`backend/config.py`).
# Subimos dois níveis (`.parent.parent`) para chegar à raiz da pasta `aula-10/`.
# Assim, o código funciona independentemente da pasta de onde o servidor for iniciado.
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

# Carrega as chaves/valores do arquivo `.env` para `os.environ` (variáveis de ambiente).
load_dotenv(dotenv_path=ENV_PATH)

# Prefixos usados nos arquivos de exemplo (`.env.example`) para indicar valores fictícios.
_PLACEHOLDER_PREFIXES = ("your_", "<your")


def _is_real_value(value: str) -> bool:
    """Verifica se uma variável foi realmente preenchida (não está vazia nem com valor de exemplo)."""
    cleaned = value.strip()
    if not cleaned:
        return False
    lowered = cleaned.lower()
    return not any(lowered.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


@dataclass(frozen=True)
class Settings:
    """
    Estrutura imutável (`frozen=True`) que guarda todas as configurações da aplicação.
    Usar `@dataclass` evita espalhar `os.getenv(...)` pelo projeto inteiro.
    """

    project_endpoint: str
    agent_name: str
    agent_version: str
    host: str
    port: int
    instructions_path: Path
    frontend_dir: Path

    @property
    def is_configured(self) -> bool:
        """Retorna True somente quando `PROJECT_ENDPOINT` e `AGENT_NAME` têm valores reais."""
        return _is_real_value(self.project_endpoint) and _is_real_value(self.agent_name)

    def load_instructions(self) -> str:
        """Lê o texto de `agentInstructions.md` para exibir na interface, se o arquivo existir."""
        if self.instructions_path.exists():
            return self.instructions_path.read_text(encoding="utf-8").strip()
        return ""


def get_settings() -> Settings:
    """Lê as variáveis de ambiente atuais e monta um objeto `Settings` pronto para uso."""
    raw_port = os.getenv("PORT", "8000").strip()
    try:
        port = int(raw_port)
    except ValueError:
        # Caso alguém digite um texto inválido em PORT no `.env`, usa 8000 como padrão seguro.
        port = 8000

    return Settings(
        project_endpoint=os.getenv("PROJECT_ENDPOINT", "").strip(),
        agent_name=os.getenv("AGENT_NAME", "").strip(),
        agent_version=os.getenv("AGENT_VERSION", "").strip(),
        host=os.getenv("HOST", "127.0.0.1").strip() or "127.0.0.1",
        port=port,
        instructions_path=BASE_DIR / "agentInstructions.md",
        frontend_dir=BASE_DIR / "frontend",
    )
