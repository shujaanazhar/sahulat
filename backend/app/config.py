"""Backend configuration loaded from .env."""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ENV_PATH = REPO_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ----- LLM provider selection -----
    # "groq" → use Groq (Llama via OpenAI-compatible chat completions). Fast, generous free tier.
    # "gemini" → use Google Gemini. Multimodal-ready but has a 20/day free-tier cap.
    llm_provider: str = "groq"

    # Gemini (kept for fallback + future voice / multimodal)
    gemini_api_key: str = ""
    gemini_model_intake: str = "gemini-2.5-flash"

    # Groq (paid tier not needed; free tier is generous)
    groq_api_key: str = ""
    # Default model. Llama 3.3 70B is the best quality for Roman Urdu / Urdu role-play.
    # Smaller/faster alternative: "llama-3.1-8b-instant".
    groq_model_intake: str = "llama-3.3-70b-versatile"
    groq_model_discovery: str = "llama-3.1-8b-instant"
    groq_model_ranking: str = "llama-3.1-8b-instant"
    groq_model_coordinator: str = "llama-3.3-70b-versatile"
    groq_model_booking: str = "llama-3.1-8b-instant"
    groq_model_followup: str = "llama-3.1-8b-instant"
    groq_model_manager: str = "llama-3.3-70b-versatile"

    backend_host: str = "0.0.0.0"
    backend_port: int = 8001
    cors_allowed_origins: str = "*"
    log_level: str = "INFO"

    use_dummy_provider_data: bool = True

    # WhatsApp Cloud API Sandbox (optional — only wired if all three are set)
    whatsapp_verify_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_access_token: str = ""

    @property
    def whatsapp_enabled(self) -> bool:
        return bool(
            self.whatsapp_verify_token
            and self.whatsapp_phone_number_id
            and self.whatsapp_access_token
        )


settings = Settings()
