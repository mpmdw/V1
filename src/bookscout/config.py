"""Configuration module using pydantic-settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Most settings use the ``BOOKSCOUT_`` prefix (e.g. ``BOOKSCOUT_MODEL_ID``).
    The OpenRouter API key is also read from the conventional ``OPENROUTER_API_KEY``.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="BOOKSCOUT_",
        extra="ignore",
    )

    # Paths (config.py is at src/bookscout/config.py, so 3 parents = project root)
    project_root: Path = Path(__file__).parent.parent.parent
    data_dir: Path = Path(__file__).parent.parent.parent / "data"
    logs_dir: Path = Path(__file__).parent.parent.parent / "logs"

    # --- Model backend selection ---
    # "openrouter" (default, hosted API), "transformers" (local), or "mlx" (local Apple Silicon)
    backend: str = "openrouter"
    model_id: str = "qwen/qwen3-vl-8b-instruct"
    device: str = "auto"  # used by local backends only
    torch_dtype: str = "auto"  # used by the transformers backend only

    # --- OpenRouter settings (used when backend == "openrouter") ---
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_api_key: str | None = Field(
        default=None,
        # accept BOOKSCOUT_OPENROUTER_API_KEY or the conventional OPENROUTER_API_KEY
        validation_alias=AliasChoices("BOOKSCOUT_OPENROUTER_API_KEY", "OPENROUTER_API_KEY"),
    )
    request_timeout: float = 120.0

    # --- Inference settings ---
    max_new_tokens: int = 2048
    temperature: float = 0.1
    top_p: float = 0.9
    do_sample: bool = True

    # --- Matching settings ---
    match_threshold: float = 0.70
    title_weight: float = 0.60
    author_weight: float = 0.40

    @property
    def books_path(self) -> Path:
        return self.data_dir / "books.json"

    @property
    def publishers_path(self) -> Path:
        return self.data_dir / "publishers.json"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Convenience alias
settings = get_settings()
