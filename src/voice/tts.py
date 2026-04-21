import os
import re
import subprocess
import tempfile
import threading

from elevenlabs.client import ElevenLabs
from elevenlabs.core.api_error import ApiError

_client: ElevenLabs | None = None


def _get_client() -> ElevenLabs:
    global _client
    if _client is None:
        from src.config import config
        _client = ElevenLabs(api_key=config.elevenlabs_api_key)
    return _client


def _strip_markdown(text: str) -> str:
    """Remove formatação markdown antes de enviar ao TTS."""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'#{1,6}\s*', '', text)
    text = re.sub(r'^[-*•]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'---+', '.', text)
    # Remove emojis e símbolos não-latinos
    text = re.sub(r'[^\x00-\x7FÀ-ɏ°-¿\n]', '', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def speak(text: str, stop_event: threading.Event | None = None) -> None:
    """Converte texto para áudio via ElevenLabs e reproduz com afplay (macOS)."""
    from src.config import config

    clean_text = _strip_markdown(text)
    if not clean_text:
        return

    client = _get_client()
    audio_chunks: list[bytes] = []
    try:
        for chunk in client.text_to_speech.stream(
            voice_id=config.elevenlabs_voice_id,
            text=clean_text,
            model_id="eleven_turbo_v2_5",
            output_format="mp3_44100_128",
        ):
            audio_chunks.append(chunk)
    except ApiError as e:
        print(f"\n[TTS erro] {e.status_code}: {e.body}\n")
        return
    except Exception as e:
        print(f"\n[TTS erro] {e}\n")
        return

    if not audio_chunks:
        return

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            f.write(b"".join(audio_chunks))
            tmp_path = f.name

        proc = subprocess.Popen(
            ["afplay", tmp_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        while proc.poll() is None:
            if stop_event and stop_event.is_set():
                proc.terminate()
                break
            threading.Event().wait(0.05)

        proc.wait()
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
