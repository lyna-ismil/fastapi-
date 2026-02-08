"""config.py — Centralised settings loaded from environment variables."""

from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    ocr_lang: str = "en"
    ocr_use_angle_cls: bool = True
    max_image_bytes: int = 20_000_000
    allowed_origins: List[str] = ["*"]
    log_level: str = "INFO"
    log_format: str = "json"          # "json" or "text"
    enable_docs: bool = True          # disable Swagger in production

    class Config:
        env_file = ".env"
        env_prefix = "RECEIPT_"

settings = Settings()
