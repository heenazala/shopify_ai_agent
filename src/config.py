from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    SHOPIFY_STORE_URL: str
    SHOPIFY_ACCESS_TOKEN: str
    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_FALLBACK_MODEL: str = "gemini-2.0-flash-lite"
    SHOPIFY_API_VERSION: str = "2024-10"
    LOG_LEVEL: str = "INFO"
    REQUEST_TIMEOUT: int = 10
    
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def is_placeholder_config(self) -> bool:
        """Check if the current configuration uses placeholder values."""
        return (
            "your-store" in self.SHOPIFY_STORE_URL or
            "shpat_xxx" in self.SHOPIFY_ACCESS_TOKEN or
            len(self.SHOPIFY_ACCESS_TOKEN) < 20
        )

settings = Settings()
