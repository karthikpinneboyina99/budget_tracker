from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemma-4-31b-it:free"
    openrouter_fallback_model: str = "openai/gpt-oss-120b:free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    database_url: str = "sqlite:///./storage/spendlens.db"
    upload_dir: str = "./storage/uploads"
    backup_dir: str = "./storage/backups"
    max_upload_mb: int = 15
    max_scanned_pdf_pages: int = 10

    cors_origins: str = "http://localhost:3000"
    default_currency: str = "INR"
    default_locale: str = "en-IN"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]


settings = Settings()
