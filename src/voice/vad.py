import pyaudio
import webrtcvad

RATE = 16000
CHUNK_MS = 30
CHUNK_SIZE = int(RATE * CHUNK_MS / 1000)  # 480 samples
SILENCE_CHUNKS = 33  # ~1 segundo de silêncio para encerrar (~33 × 30ms)


def record_until_silence(aggressiveness: int = 2) -> bytes:
    """Captura áudio do microfone até detectar silêncio prolongado.

    Args:
        aggressiveness: sensibilidade do VAD (0=menos, 3=mais agressivo)
    """
    vad = webrtcvad.Vad(aggressiveness)
    pa = pyaudio.PyAudio()
    stream = pa.open(
        format=pyaudio.paInt16,
        channels=1,
        rate=RATE,
        input=True,
        frames_per_buffer=CHUNK_SIZE,
    )

    frames: list[bytes] = []
    silent_count = 0
    speaking = False

    try:
        while True:
            chunk = stream.read(CHUNK_SIZE, exception_on_overflow=False)
            is_speech = vad.is_speech(chunk, RATE)

            if is_speech:
                speaking = True
                silent_count = 0
                frames.append(chunk)
            elif speaking:
                silent_count += 1
                frames.append(chunk)
                if silent_count >= SILENCE_CHUNKS:
                    break
    finally:
        stream.stop_stream()
        stream.close()
        pa.terminate()

    return b"".join(frames)
