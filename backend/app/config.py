from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    upload_dir: Path = Path(__file__).resolve().parent.parent / "uploads"
    output_dir: Path = Path(__file__).resolve().parent.parent / "outputs"
    max_short_duration_sec: int = 60
    openai_api_key: str | None = None
    # Local AI (Ollama / OpenAI-compatible): base URL and model for best-clip selection
    local_ai_base_url: str | None = None  # e.g. http://localhost:11434/v1
    local_ai_model: str = "llama3.2"

    class Config:
        env_file = ".env"


settings = Settings()
