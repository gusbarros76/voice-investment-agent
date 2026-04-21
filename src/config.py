from pathlib import Path
from dotenv import load_dotenv
import os
import structlog

load_dotenv()

log = structlog.get_logger()


def _require(key: str) -> str:
    value = os.getenv(key)
    if not value:
        raise ValueError(f"Variável de ambiente obrigatória não definida: {key}")
    return value


def _optional(key: str, default: str) -> str:
    return os.getenv(key, default)


class Config:
    # Anthropic
    anthropic_api_key: str = _require("ANTHROPIC_API_KEY")

    # ElevenLabs
    elevenlabs_api_key: str = _require("ELEVENLABS_API_KEY")
    elevenlabs_voice_id: str = _require("ELEVENLABS_VOICE_ID")

    # ASR
    whisper_model: str = _optional("WHISPER_MODEL", "medium")
    whisper_language: str = _optional("WHISPER_LANGUAGE", "pt")

    # Agent
    agent_max_turns: int = int(_optional("AGENT_MAX_TURNS", "10"))
    memory_max_messages: int = int(_optional("MEMORY_MAX_MESSAGES", "20"))
    debug: bool = _optional("DEBUG", "false").lower() == "true"


config = Config()

if config.debug:
    log.info("config_loaded", whisper_model=config.whisper_model, debug=config.debug)
