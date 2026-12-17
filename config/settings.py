
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    app_name: str = "AI EventPilot"
    app_env: str = "development"
    debug: bool = False

    groq_api_key: SecretStr
    groq_model: str = "openai/gpt-oss-20b"
    groq_temperature: float = 0.0

    default_search_radius_km: int = 60
    max_search_radius_km: int = 100
    max_input_length: int = 3000

    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


settings = Settings()
