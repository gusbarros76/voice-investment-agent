import numpy as np
from faster_whisper import WhisperModel

_model: WhisperModel | None = None


def _get_model() -> WhisperModel:
    global _model
    if _model is None:
        from src.config import config
        _model = WhisperModel(config.whisper_model, device="cpu", compute_type="int8")
    return _model


def transcribe(audio_bytes: bytes, sample_rate: int = 16000) -> str:
    """Transcreve áudio PCM 16-bit para texto usando faster-whisper."""
    from src.config import config

    audio = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    model = _get_model()
    segments, _ = model.transcribe(audio, language=config.whisper_language)
    return " ".join(seg.text.strip() for seg in segments)
