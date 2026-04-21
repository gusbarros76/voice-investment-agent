import argparse
from langchain_core.messages import HumanMessage
from src.agent.graph import build_graph


def _initial_state() -> dict:
    return {
        "messages": [],
        "user_id": "USR001",
        "turn_count": 0,
        "last_tool_called": None,
        "memory_summary": None,
    }


def text_mode() -> None:
    """Executa o agente em modo texto interativo (sem microfone nem TTS).

    Lê input do usuário via stdin e imprime respostas no terminal.
    Digitar 'sair', 'exit' ou 'quit' encerra o loop.
    """
    graph = build_graph()
    state = _initial_state()

    print("\nAgente de Investimentos — modo texto")
    print("Digite 'sair' para encerrar.\n")

    while True:
        user_input = input("Você: ").strip()
        if not user_input:
            continue
        if user_input.lower() in ("sair", "exit", "quit"):
            print("Encerrando. Até logo!")
            break

        next_input = {
            **state,
            "messages": list(state["messages"]) + [HumanMessage(content=user_input)],
        }

        print("\nAgente: ", end="", flush=True)
        for mode, data in graph.stream(next_input, stream_mode=["messages", "values"]):
            if mode == "messages":
                chunk, metadata = data
                if metadata.get("langgraph_node") != "agent":
                    continue
                content = chunk.content if hasattr(chunk, "content") else ""
                if isinstance(content, str):
                    print(content, end="", flush=True)
                elif isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "text":
                            print(block["text"], end="", flush=True)
            elif mode == "values":
                state = data
        print("\n")


def voice_mode() -> None:
    """Executa o agente em modo voz completo (microfone → ASR → LLM → TTS).

    Requer microfone físico e chave ElevenLabs válida com quota disponível.
    Pressione Ctrl+C para encerrar.
    """
    from src.voice.vad import record_until_silence
    from src.voice.asr import transcribe
    from src.voice.tts import speak

    graph = build_graph()
    state = _initial_state()

    print("\nAgente de Investimentos — modo voz")
    print("Fale ao microfone. Ctrl+C para encerrar.\n")
    speak("Olá! Sou seu assistente de investimentos. Como posso ajudar?")

    try:
        while True:
            print("Aguardando fala...")
            audio = record_until_silence()

            text = transcribe(audio).strip()
            if not text:
                continue

            print(f"Você: {text}")
            state = graph.invoke({
                **state,
                "messages": list(state["messages"]) + [HumanMessage(content=text)],
            })

            response = state["messages"][-1].content
            print(f"Agente: {response}\n")
            speak(response)

    except KeyboardInterrupt:
        print("\nEncerrando. Até logo!")
        speak("Até logo!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agente de investimentos por voz")
    parser.add_argument("--text-mode", action="store_true", help="Modo texto sem microfone")
    args = parser.parse_args()

    if args.text_mode:
        text_mode()
    else:
        voice_mode()
