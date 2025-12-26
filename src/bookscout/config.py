"""Configuration module using pydantic-settings."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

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

    # Model settings
    model_id: str = "Qwen/Qwen3-VL-32B-Instruct"
    device: str = "auto"  # "auto", "cuda", "mps", "cpu"
    torch_dtype: str = "auto"  # "auto", "float16", "bfloat16", "float32"

    # Inference settings
    max_new_tokens: int = 2048
    temperature: float = 0.1
    top_p: float = 0.9
    do_sample: bool = True

    # Matching settings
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
