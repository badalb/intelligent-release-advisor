
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):

    # OpenAI
    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4.1-mini"
    openai_judge_model: str = "gpt-4.1-mini"

    # LangSmith
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_endpoint: str = (
        "https://apac.api.smith.langchain.com"
    )
    langsmith_workspace_id: str = ""
    langsmith_project: str = (
        "intelligent-release-advisor"
    )

    # Graph execution
    max_graph_steps: int = Field(
        default=50,
        gt=0,
    )

    max_reflection_attempts: int = Field(
        default=2,
        ge=0,
    )

    max_supervisor_rounds: int = Field(
        default=3,
        gt=0,
    )

    enable_human_approval: bool = True

    # Persistence
    checkpoint_db_path: str = (
        "data/checkpoints/releases.sqlite"
    )

    # Evaluation
    langsmith_dataset_name: str = (
        "software-release-evaluation"
    )

    evaluation_max_concurrency: int = Field(
        default=2,
        gt=0,
    )

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def checkpoint_path(self) -> Path:

        path = Path(self.checkpoint_db_path)

        if path.is_absolute():
            return path

        return PROJECT_ROOT / path

    @property
    def releases_path(self) -> Path:

        return PROJECT_ROOT / "data" / "releases"

    @property
    def evaluation_path(self) -> Path:

        return PROJECT_ROOT / "data" / "evaluation"


@lru_cache(maxsize=1)
def get_settings() -> Settings:

    return Settings()
