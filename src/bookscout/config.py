"""Configuration module using pydantic-settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT = Path(__file__).parent.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Most settings use the ``BOOKSCOUT_`` prefix (e.g. ``BOOKSCOUT_MODEL_ID``).
    API keys are also read from their conventional names (``OPENROUTER_API_KEY``,
    ``ANTHROPIC_API_KEY``).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="BOOKSCOUT_",
        extra="ignore",
    )

    # Paths
    project_root: Path = _ROOT
    data_dir: Path = _ROOT / "data"
    logs_dir: Path = _ROOT / "logs"
    db_path: Path = _ROOT / "bookscout.db"

    # --- Image storage (durable photo corpus for the knowledge DB / future local model) ---
    store_images: bool = True  # BOOKSCOUT_STORE_IMAGES=0 to disable
    image_dir: Path = _ROOT / "data" / "images"

    # --- Vision model backend (image -> structured fields) ---
    # "anthropic" (default; one key for everything) | "openrouter" | "transformers" | "mlx"
    backend: str = "anthropic"
    model_id: str = "claude-sonnet-4-6"
    device: str = "auto"  # used by local backends only
    torch_dtype: str = "auto"  # used by the transformers backend only

    # --- Anthropic settings (shared by vision + search) ---
    anthropic_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("BOOKSCOUT_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY"),
    )
    anthropic_search_model: str = "claude-sonnet-4-6"

    # --- OpenRouter settings (only if a backend/provider is set to openrouter) ---
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("BOOKSCOUT_OPENROUTER_API_KEY", "OPENROUTER_API_KEY"),
    )
    request_timeout: float = 120.0

    # --- Search agent (edition/value judgment via web search) ---
    search_provider: str = "anthropic"  # "anthropic" (native web_search) | "openrouter" (:online)
    # OpenRouter slug for the reasoning model (only used when search_provider == "openrouter").
    search_model: str = "anthropic/claude-3.5-sonnet"
    search_max_tokens: int = 1500
    value_confidence_threshold: float = 0.5  # withhold value below this confidence

    # --- Inference settings ---
    max_new_tokens: int = 2048
    temperature: float = 0.1
    top_p: float = 0.9
    do_sample: bool = True

    # --- Matching settings (CLI/offline path) ---
    match_threshold: float = 0.70
    title_weight: float = 0.60
    author_weight: float = 0.40

    # --- Web server ---
    web_host: str = "127.0.0.1"
    web_port: int = 8000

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
