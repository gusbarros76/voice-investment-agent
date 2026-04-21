# ARCHITECTURE.md — Decisões de Design

Documenta as decisões técnicas relevantes tomadas durante o desenvolvimento da POC, incluindo os problemas encontrados e suas soluções. Serve como referência para manutenção e como material de discussão técnica.

---

## 1. Reprodução de Áudio: afplay em vez de ffplay

**Problema:** `ffplay` como subprocess no macOS não recebe permissão de dispositivo de áudio do sandbox do sistema. O processo executa, retorna código 0 e consome o MP3, mas nenhum áudio é produzido.

**Decisão:** Usar `afplay` (Audio File Play), player nativo do macOS, via `subprocess.Popen`. Funciona sem configuração adicional e tem suporte nativo a MP3.

**Trade-off:** `afplay` é macOS only. Em deploy Linux/container, substituir por `ffplay -autoexit -nodisp -` com pipe de stdin, ou `aplay` para arquivos WAV.

```python
proc = subprocess.Popen(
    ["afplay", tmp_path],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
```

**Por que arquivo temporário e não pipe?** `afplay` não suporta streaming via stdin — precisa de um arquivo seekável. O fluxo é: coletar todos os chunks ElevenLabs → escrever MP3 temp → reproduzir → deletar.

---

## 2. TTS Model: eleven_turbo_v2_5 em vez de eleven_v3

**Problema:** O modelo `eleven_v3` tem latência de ~14 segundos para respostas longas do LLM (400-600 caracteres após markdown stripping). Inaceitável para uma interface de voz.

**Medição:**
```
eleven_v3:         14.72s para ~450 chars
eleven_turbo_v2_5:  1.16s para ~450 chars  (13× mais rápido)
```

**Decisão:** `eleven_turbo_v2_5` para latência real-time. Qualidade de voz ligeiramente inferior ao v3, mas adequada para POC de Call Center.

**Configuração usada:**
```python
client.text_to_speech.stream(
    voice_id=config.elevenlabs_voice_id,
    text=clean_text,
    model_id="eleven_turbo_v2_5",
    output_format="mp3_44100_128",
)
```

---

## 3. Markdown Stripping antes do TTS

**Problema:** O LLM retorna respostas formatadas com markdown (`**negrito**`, `### Título`, `---`, emojis). No áudio, esses caracteres são lidos literalmente (ex: "asterisco asterisco") ou ignorados, degradando a experiência.

**Problema secundário:** Cada caractere conta para a quota de 10k chars/mês do free tier ElevenLabs. Markdown inflaciona o contador sem valor.

**Decisão:** `_strip_markdown()` em `tts.py` antes de enviar ao ElevenLabs:
- Remove `**bold**`, `*italic*`, `### headers`
- Remove bullets (`-`, `*`, `•`)
- Converte `---` em `.` (pausa natural)
- Remove emojis e símbolos não-latinos

---

## 4. ElevenLabs Free Tier — Tratamento de Quota Esgotada

**Problema:** Free tier tem 10k caracteres/mês. Em testes intensivos, a quota esgota rapidamente. O SDK ElevenLabs lança `ApiError` (status 401 com body `quota_exceeded`), mas sem tratamento explícito o `speak()` falha silenciosamente — sem mensagem de erro, sem áudio.

**Decisão:** Capturar `ApiError` e `Exception` separadamente, imprimir mensagem diagnóstica:

```python
except ApiError as e:
    print(f"\n[TTS erro] {e.status_code}: {e.body}\n")
    return
except Exception as e:
    print(f"\n[TTS erro] {e}\n")
    return
```

**Observação:** A quota reseta no início de cada mês. Monitorar uso em sessões de demo.

---

## 5. VAD Package: webrtcvad-wheels em vez de webrtcvad

**Problema:** `webrtcvad` (pacote original) usa `pkg_resources` que foi removido do setuptools 82+. Resulta em `ModuleNotFoundError: No module named 'pkg_resources'`.

**Decisão:** Substituir por `webrtcvad-wheels` no `pyproject.toml`. É um drop-in replacement com wheels pré-compilados para Python 3.12 que não depende de `pkg_resources`.

```toml
# pyproject.toml
"webrtcvad-wheels>=2.0.10",
```

---

## 6. Barge-in (Interrupção de TTS) — Não Implementado

**O que é:** Capacidade de o usuário interromper a resposta do agente falando enquanto o TTS ainda está tocando.

**Tentativa:** Thread VAD monitor durante playback:
1. `speak()` inicia → cria `stop_event` e thread monitor
2. Thread acorda a cada 0.8s, verifica se há fala
3. Se detectar fala → seta `stop_event` → `speak()` termina afplay

**Race condition descoberta:** Para respostas longas, a chamada ElevenLabs API demora ~1-2s. A thread monitor já acordou e detectou ruído ambiente → `stop_event` = True → quando afplay finalmente inicia, é terminado imediatamente → silêncio.

**A saudação inicial funcionava** porque era chamada sem `stop_event` (`speak("Olá!")`), enquanto as respostas subsequentes usavam `stop_event`.

**Solução correta (futura):** O monitor VAD só deve ser iniciado após confirmação de que `afplay` está reproduzindo áudio. Isso requer comunicação bidirecional com o subprocess, que afplay não oferece nativamente. Alternativa: usar `sounddevice` + `soundfile` em thread separada com controle granular.

**Decisão atual:** Remover barge-in completamente. `speak()` aceita `stop_event` opcional (mantido nos testes), mas `voice_mode()` chama `speak(response)` sem stop_event.

---

## 7. LangGraph Stream — Filtro de Nós e Tipos de Conteúdo

**Contexto:** `graph.stream(..., stream_mode=["messages", "values"])` emite eventos de todos os nós do grafo (`agent`, `tools`, `__start__`, etc.).

**Problema 1:** Sem filtro, eventos de tool calls intermediários são exibidos como resposta do agente.

**Solução:** Filtrar por `metadata.get("langgraph_node") == "agent"`.

**Problema 2:** O conteúdo das mensagens pode ser `str` (resposta direta) ou `list[dict]` (quando há tool use interleaved):
```python
# Formato 1: string simples
chunk.content == "Olá! Como posso ajudar?"

# Formato 2: lista de blocos
chunk.content == [{"type": "text", "text": "Olá! Como posso ajudar?"}]
```

**Solução:**
```python
if isinstance(content, str):
    print(content, end="", flush=True)
elif isinstance(content, list):
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            print(block["text"], end="", flush=True)
```

---

## 8. Prompt Caching

O system prompt em PT-BR é estático entre turnos. Usar `cache_control: {"type": "ephemeral"}` no `SystemMessage` para cache no lado da API Anthropic:

```python
_cached_system = SystemMessage(
    content=SYSTEM_PROMPT,
    additional_kwargs={"cache_control": {"type": "ephemeral"}},
)
```

**Benefício:** A partir do segundo turno, o system prompt (o maior token no contexto) não é reprocessado — reduz latência e custo.

---

## 9. Testabilidade — Separação de Hardware

**Estratégia:** Isolar dependências de hardware atrás de funções lazy-loaded:

- `_get_model()` em `asr.py` — carrega Whisper apenas quando necessário
- `_get_client()` em `tts.py` — instancia ElevenLabs client apenas quando necessário
- `build_graph(llm=None)` em `graph.py` — aceita LLM injetado para testes

Isso permite que os testes façam mock de `_get_model`, `_get_client` e `build_graph` sem carregar modelos pesados ou fazer chamadas de API.

**VAD (`vad.py`):** `record_until_silence()` requer microfone físico. Não é mockável de forma significativa — excluído de CI por design. Os testes em `test_voice.py` documentam isso explicitamente.

---

## 10. Arquitetura de Memória

**In-memory por turno:** `AgentState` mantém a lista completa de mensagens via `Annotated[list[BaseMessage], add_messages]` — o LangGraph acumula automaticamente.

**Compressão:** `ConversationMemory` em `memory.py` monitora o tamanho. Quando `len(messages) > MEMORY_MAX_MESSAGES`, comprime o histórico antigo em um sumário de 3-5 linhas via LLM e substitui por um `SystemMessage` com o resumo.

**Limitação atual:** Memória é perdida entre execuções do processo. Para persistência → PostgreSQL + pgvector (extensão futura).

---

## Extensões Arquiteturais Previstas

| Componente | Atual (POC) | Produção |
|---|---|---|
| ASR | faster-whisper local, ~2-3s | Deepgram streaming, <500ms |
| Memória | In-memory dict | PostgreSQL + pgvector |
| Observabilidade | print() | Langfuse traces + Grafana |
| Audio player | afplay (macOS) | sounddevice (cross-platform) |
| Barge-in | Não implementado | Thread com sounddevice + VAD |
| Deploy | CLI local | FastAPI + Docker + Twilio |
| Auth | User ID hardcoded | JWT + corretora OAuth |
