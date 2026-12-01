"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH)

_PLACEHOLDER_PREFIXES = ("your_", "<your")


def _is_real_value(value: str) -> bool:
    cleaned = value.strip()
    if not cleaned:
        return False
    lowered = cleaned.lower()
    return not any(lowered.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


@dataclass(frozen=True)
class Settings:
    """Runtime settings for the backend server and Microsoft Foundry client."""

    project_endpoint: str
    agent_name: str
    agent_version: str
    host: str
    port: int
    instructions_path: Path
    frontend_dir: Path

    @property
    def is_configured(self) -> bool:
        """Return True when required Microsoft Foundry settings are populated."""
        return _is_real_value(self.project_endpoint) and _is_real_value(self.agent_name)

    def load_instructions(self) -> str:
        """Read agentInstructions.md if present."""
        if self.instructions_path.exists():
            return self.instructions_path.read_text(encoding="utf-8").strip()
        return ""


def get_settings() -> Settings:
    """Build Settings from the current environment."""
    raw_port = os.getenv("PORT", "8000").strip()
    try:
        port = int(raw_port)
    except ValueError:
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

