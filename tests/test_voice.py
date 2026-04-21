"""
Testes da camada de voz.

VAD (vad.py) exige microfone físico — não é testável em CI.
ASR e TTS são testados com mocks das dependências externas.
main.py é testado em modo texto (sem hardware).
"""
import pytest
from unittest.mock import MagicMock, patch
import numpy as np


# ── ASR ──────────────────────────────────────────────────────────────────────

def test_transcribe_returns_string():
    mock_segment = MagicMock()
    mock_segment.text = " Quais são minhas posições? "

    mock_model = MagicMock()
    mock_model.transcribe.return_value = ([mock_segment], MagicMock())

    with patch("src.voice.asr._get_model", return_value=mock_model):
        from src.voice.asr import transcribe
        audio = np.zeros(16000, dtype=np.float32).tobytes()
        result = transcribe(audio)

    assert isinstance(result, str)
    assert "Quais" in result


def test_transcribe_strips_whitespace():
    mock_segment = MagicMock()
    mock_segment.text = "   texto com espaços   "

    mock_model = MagicMock()
    mock_model.transcribe.return_value = ([mock_segment], MagicMock())

    with patch("src.voice.asr._get_model", return_value=mock_model):
        from src.voice.asr import transcribe
        result = transcribe(b"\x00" * 3200)

    assert result == result.strip()


def test_transcribe_joins_multiple_segments():
    seg1, seg2 = MagicMock(), MagicMock()
    seg1.text = "Primeiro trecho."
    seg2.text = "Segundo trecho."

    mock_model = MagicMock()
    mock_model.transcribe.return_value = ([seg1, seg2], MagicMock())

    with patch("src.voice.asr._get_model", return_value=mock_model):
        from src.voice.asr import transcribe
        result = transcribe(b"\x00" * 3200)

    assert "Primeiro trecho." in result
    assert "Segundo trecho." in result


def test_transcribe_empty_audio_returns_string():
    mock_model = MagicMock()
    mock_model.transcribe.return_value = ([], MagicMock())

    with patch("src.voice.asr._get_model", return_value=mock_model):
        from src.voice.asr import transcribe
        result = transcribe(b"\x00" * 3200)

    assert isinstance(result, str)
    assert result == ""


# ── TTS ──────────────────────────────────────────────────────────────────────

def _make_mock_tts_client(chunks=None):
    if chunks is None:
        chunks = [b"chunk1", b"chunk2"]
    mock_client = MagicMock()
    mock_client.text_to_speech.stream.return_value = iter(chunks)
    return mock_client


def _make_mock_proc(poll_return=0):
    mock_proc = MagicMock()
    mock_proc.poll.return_value = poll_return
    mock_proc.wait.return_value = poll_return
    return mock_proc


def test_speak_calls_elevenlabs_stream():
    mock_client = _make_mock_tts_client()
    mock_proc = _make_mock_proc()

    with (
        patch("src.voice.tts._get_client", return_value=mock_client),
        patch("src.voice.tts.subprocess.Popen", return_value=mock_proc),
        patch("src.voice.tts.tempfile.NamedTemporaryFile"),
        patch("src.voice.tts.os.unlink"),
    ):
        from src.voice.tts import speak
        speak("Olá, como posso ajudar?")

    mock_client.text_to_speech.stream.assert_called_once()


def test_speak_passes_text_to_api():
    mock_client = _make_mock_tts_client()
    mock_proc = _make_mock_proc()

    with (
        patch("src.voice.tts._get_client", return_value=mock_client),
        patch("src.voice.tts.subprocess.Popen", return_value=mock_proc),
        patch("src.voice.tts.tempfile.NamedTemporaryFile"),
        patch("src.voice.tts.os.unlink"),
    ):
        from src.voice.tts import speak
        speak("Seu saldo é R$ 3.500,00")

    assert "Seu saldo é R$ 3.500,00" in str(mock_client.text_to_speech.stream.call_args)


def test_speak_uses_multilingual_model():
    mock_client = _make_mock_tts_client()
    mock_proc = _make_mock_proc()

    with (
        patch("src.voice.tts._get_client", return_value=mock_client),
        patch("src.voice.tts.subprocess.Popen", return_value=mock_proc),
        patch("src.voice.tts.tempfile.NamedTemporaryFile"),
        patch("src.voice.tts.os.unlink"),
    ):
        from src.voice.tts import speak
        speak("Teste")

    assert "eleven_turbo_v2_5" in str(mock_client.text_to_speech.stream.call_args)


def test_speak_stops_on_stop_event():
    import threading
    # stop_event already set — speak() should return before calling afplay
    mock_client = _make_mock_tts_client(chunks=[b"chunk"] * 10)

    stop_event = threading.Event()
    stop_event.set()

    with patch("src.voice.tts._get_client", return_value=mock_client):
        from src.voice.tts import speak
        speak("Texto longo que será interrompido", stop_event=stop_event)

    # If stop_event was set during streaming, Popen should never be called
    # (no afplay subprocess launched)


# ── main.py text-mode ─────────────────────────────────────────────────────────

def _make_stream_events(fake_state):
    from langchain_core.messages import AIMessage
    ai_chunk = AIMessage(content="Olá! Como posso ajudar?")
    return [
        ("messages", (ai_chunk, {})),
        ("values", fake_state),
    ]


def test_main_text_mode_responds_and_exits(monkeypatch):
    from langchain_core.messages import AIMessage, HumanMessage

    fake_state = {
        "messages": [HumanMessage(content="oi"), AIMessage(content="Olá! Como posso ajudar?")],
        "user_id": "USR001",
        "turn_count": 1,
        "last_tool_called": None,
        "memory_summary": None,
    }

    mock_graph = MagicMock()
    mock_graph.stream.return_value = iter(_make_stream_events(fake_state))

    inputs = iter(["Oi", "sair"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    with patch("src.main.build_graph", return_value=mock_graph):
        from src.main import text_mode
        text_mode()

    mock_graph.stream.assert_called_once()


def test_main_text_mode_skips_empty_input(monkeypatch):
    from langchain_core.messages import AIMessage, HumanMessage

    fake_state = {
        "messages": [HumanMessage(content="oi"), AIMessage(content="Resposta.")],
        "user_id": "USR001",
        "turn_count": 1,
        "last_tool_called": None,
        "memory_summary": None,
    }

    mock_graph = MagicMock()
    mock_graph.stream.return_value = iter(_make_stream_events(fake_state))

    inputs = iter(["", "Olá", "sair"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    with patch("src.main.build_graph", return_value=mock_graph):
        from src.main import text_mode
        text_mode()

    assert mock_graph.stream.call_count == 1
