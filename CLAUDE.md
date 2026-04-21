# CLAUDE.md — Voice Investment Agent POC

## Contexto do Projeto

POC de agente conversacional por voz para setor de investimentos.
Demonstra pipeline completo: captura de áudio → ASR → LLM Agent → TTS.
Objetivo: portfólio técnico para posição de IA Engineer / LLM Engineer em empresa de investimentos com foco em Call Center conversacional.

**Autor:** Gustavo Barros Messora  
**GitHub:** github.com/gusbarros76  
**Stack target de produção:** Python + Claude Agent SDK + LangGraph + PostgreSQL/pgvector + MCP + Langfuse + Kubernetes

---

## Arquitetura

```
🎤 PyAudio (VAD)
    │
    ▼
faster-whisper (medium, PT-BR)        ← ASR local, zero custo
    │
    ▼
LangGraph ReAct Agent                 ← orquestração central
    │         │
    │    ConversationMemory            ← contexto multi-turno
    │
    ▼
Tools Registry
├── get_portfolio()                   ← posições atuais
├── get_balance()                     ← saldo disponível
├── simulate_order()                  ← simular compra/venda
├── get_performance()                 ← rentabilidade por período
└── get_market_data()                 ← cotações simuladas
    │
    ▼
ElevenLabs TTS (eleven_turbo_v2_5)    ← resposta em voz, ~1s latência
    │
    ▼
afplay (macOS) via subprocess         ← reprodução de áudio
    │
    ▼
🔊 Output de áudio
```

---

## Stack Técnico

| Camada | Tecnologia | Justificativa |
|---|---|---|
| Runtime | Python 3.12 | Compatibilidade com todo o ecossistema LLM |
| Package manager | uv | Performance, lockfile determinístico |
| ASR | faster-whisper medium | PT-BR aceitável, roda em CPU no Mac |
| LLM | `claude-sonnet-4-6` via langchain-anthropic | Tool calling nativo, melhor instruction following |
| Orquestração | LangGraph 0.2.x | StateGraph explícito, controle de fluxo granular |
| TTS | ElevenLabs API — modelo `eleven_turbo_v2_5` | ~1s latência (vs 14s do eleven_v3); free tier: 10k chars/mês |
| VAD | `webrtcvad-wheels` | Detecta fim de fala sem timer fixo; `webrtcvad-wheels` por compatibilidade com setuptools 82+ |
| Reprodução áudio | `afplay` (macOS nativo) | `ffplay` falha silenciosamente como subprocess no macOS; `afplay` funciona corretamente |
| Memória | In-memory (dict) + sumário via LLM | Suficiente para POC, extensível para Redis |
| Config | python-dotenv | Padrão de mercado |

---

## Estrutura de Diretórios

```
voice-investment-agent/
├── CLAUDE.md                        ← este arquivo
├── ARCHITECTURE.md                  ← decisões de design detalhadas
├── README.md                        ← documentação pública
├── pyproject.toml                   ← dependências via uv
├── .env.example                     ← template de variáveis
├── .env                             ← NÃO commitar (está no .gitignore)
├── .gitignore
├── src/
│   ├── __init__.py
│   ├── main.py                      ← entry point CLI (text_mode + voice_mode)
│   ├── config.py                    ← carrega .env, valida vars
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── graph.py                 ← StateGraph LangGraph + prompt caching
│   │   ├── state.py                 ← AgentState TypedDict
│   │   ├── memory.py                ← ConversationMemory class
│   │   └── prompts.py               ← system prompt PT-BR
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── mock_data.py             ← dados simulados do cliente fictício
│   │   ├── portfolio.py             ← get_portfolio, get_balance
│   │   ├── orders.py                ← simulate_order
│   │   ├── market.py                ← get_market_data
│   │   └── performance.py           ← get_performance
│   └── voice/
│       ├── __init__.py
│       ├── asr.py                   ← faster-whisper wrapper
│       ├── tts.py                   ← ElevenLabs streaming + markdown stripping
│       └── vad.py                   ← webrtcvad + PyAudio pipeline
└── tests/
    ├── __init__.py
    ├── test_tools.py                ← tools com dados mock
    ├── test_agent.py                ← agent com input textual (sem voz)
    ├── test_memory.py               ← persistência de contexto
    └── test_voice.py                ← ASR e TTS com mocks; VAD requer hardware
```

---

## Variáveis de Ambiente (.env)

```env
# Anthropic
ANTHROPIC_API_KEY=your_key_here

# ElevenLabs
ELEVENLABS_API_KEY=your_key_here
ELEVENLABS_VOICE_ID=your_voice_id_here   # voz em PT-BR

# ASR
WHISPER_MODEL=medium                      # tiny | base | medium | large-v3
WHISPER_LANGUAGE=pt                       # força português

# Agent
AGENT_MAX_TURNS=10                        # limite de tool calls por turno
MEMORY_MAX_MESSAGES=20                    # antes de comprimir com LLM
DEBUG=false
```

---

## Convenções de Código

### Geral
- Type hints em tudo — sem `Any` desnecessário
- Docstrings apenas em classes e funções públicas
- f-strings, nunca `.format()`
- `pathlib.Path` para caminhos de arquivo

### Tools (LangGraph)
- Cada tool é uma função pura com `@tool` decorator
- Retorno sempre `dict` com chaves consistentes
- Dados simulados em `tools/mock_data.py` — separados da lógica
- Nunca levantar exceção silenciosa — retornar `{"error": "mensagem"}`

### Agent State
```python
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    user_id: str
    turn_count: int
    last_tool_called: str | None
    memory_summary: str | None
```

### Memory
- Até `MEMORY_MAX_MESSAGES` mensagens completas no contexto
- Após o limite: comprimir com LLM em sumário de 3-5 linhas
- Sumário entra como `SystemMessage` no início do histórico

### TTS — Markdown Stripping
O LLM retorna respostas com markdown (`**bold**`, `###`, `---`, emojis) que são semanticamente vazios no áudio e inflam o contador de caracteres do free tier. `tts.py` aplica `_strip_markdown()` antes de enviar ao ElevenLabs.

### Prompt Caching
O `SystemMessage` com o prompt de sistema usa `cache_control: {"type": "ephemeral"}` para cache no lado da API Anthropic — reduz latência e custo a partir do segundo turno.

---

## Ordem de Implementação

Seguir esta sequência — cada fase é testável de forma independente:

### Fase 1 — Fundação
- [x] `pyproject.toml` com todas as dependências
- [x] `.env.example` e `.gitignore`
- [x] `src/config.py` — carrega e valida variáveis
- [x] `src/tools/mock_data.py` — dados de portfólio simulados

### Fase 2 — Tools
- [x] `src/tools/portfolio.py` — `get_portfolio()`, `get_balance()`
- [x] `src/tools/orders.py` — `simulate_order()`
- [x] `src/tools/market.py` — `get_market_data()`
- [x] `src/tools/performance.py` — `get_performance()`
- [x] `tests/test_tools.py`

### Fase 3 — Agent Core
- [x] `src/agent/state.py`
- [x] `src/agent/prompts.py`
- [x] `src/agent/memory.py`
- [x] `src/agent/graph.py`
- [x] `tests/test_agent.py` — rodar agent em modo texto, sem voz
- [x] `tests/test_memory.py`

### Fase 4 — Voice Pipeline
- [x] `src/voice/vad.py` — captura com VAD
- [x] `src/voice/asr.py` — faster-whisper wrapper
- [x] `src/voice/tts.py` — ElevenLabs streaming + markdown stripping
- [x] `tests/test_voice.py` — testes com mocks
- [x] Integrar em `src/main.py`

### Fase 5 — Polish para GitHub
- [x] `README.md` com arquitetura Mermaid
- [x] Docstrings nas interfaces públicas
- [x] `ARCHITECTURE.md` explicando decisões de design
- [ ] Demo GIF ou vídeo no README (requer quota ElevenLabs renovada)

---

## Dados Simulados (Mock)

O cliente fictício para a POC:

```python
MOCK_USER = {
    "id": "USR001",
    "name": "João Silva",
    "portfolio": {
        "PETR4": {"qty": 100, "avg_price": 38.50, "current_price": 41.20},
        "VALE3": {"qty": 50,  "avg_price": 72.00, "current_price": 68.90},
        "TESOURO_SELIC_2029": {"qty": 1, "value": 15000.00, "rate": "SELIC+0.1%"},
        "CDB_BANCO_X": {"qty": 1, "value": 10000.00, "rate": "120% CDI"},
    },
    "balance": 3500.00,
    "performance": {
        "day": "+0.8%",
        "month": "-1.2%",
        "year": "+12.4%",
        "since_start": "+34.7%"
    }
}
```

---

## Cenários de Demo (para testar e gravar)

1. **Consulta de portfólio**
   > "Quais são minhas posições atuais?"

2. **Saldo + intenção de compra**
   > "Quanto tenho disponível? Quero comprar mais PETR4."

3. **Simulação de ordem**
   > "Simula a compra de 50 ações de VALE3 pelo preço atual."

4. **Rentabilidade**
   > "Como está minha carteira esse mês? E no ano?"

5. **Contexto multi-turno (testa memory)**
   > "Me fala da PETR4." → "E o rendimento dela comparado com o Tesouro?"

6. **Dado de mercado + decisão**
   > "Qual o preço atual do dólar?" → "Vale a pena diversificar em dólar agora?"

---

## Comandos Úteis

```bash
# Setup inicial
uv sync

# Rodar agent em modo texto (sem voz) — ideal para desenvolvimento
uv run python -m src.main --text-mode

# Rodar com voz completa (requer microfone + ElevenLabs API key válida)
uv run python -m src.main

# Todos os testes
uv run pytest tests/ -v

# Testes CI-friendly (sem hardware de voz)
uv run pytest tests/test_tools.py tests/test_agent.py tests/test_memory.py tests/test_voice.py -v
```

---

## Riscos e Decisões Conhecidas

| Risco | Mitigação |
|---|---|
| Latência Whisper medium (~2-3s) | Aceitável em POC; em produção → Deepgram streaming |
| ElevenLabs free tier (10k chars/mês) | Esgota rápido em testes; quota reseta mensalmente. Monitorar uso. |
| ElevenLabs quota esgotada — erro silencioso | `speak()` captura `ApiError` e imprime `[TTS erro]` em vez de falhar silenciosamente |
| VAD com ruído ambiente | webrtcvad com `aggressiveness=2` (ajustável); mic de qualidade ajuda |
| Contexto de memória crescente | Compressão via LLM após `MEMORY_MAX_MESSAGES` |
| API key no .env | `.gitignore` rigoroso + `.env.example` documentado |
| `afplay` é macOS only | Em produção (Linux/container) → usar `ffmpeg -f mp3 -i pipe:0 -f alsa default` ou `aplay` |
| Barge-in (interromper TTS) não implementado | Requer arquitetura com thread monitor que inicia APÓS confirmação de playback; não trivial com afplay subprocess |

---

## Decisões de Arquitetura — Lições Aprendidas

### TTS Model: eleven_turbo_v2_5
- `eleven_v3` tem latência de ~14s para respostas longas do LLM
- `eleven_turbo_v2_5` tem latência de ~1s (13× mais rápido), qualidade aceitável para POC
- Streaming ElevenLabs: coleta todos os chunks em `list[bytes]`, depois escreve em arquivo temp e reproduz

### Reprodução de Áudio: afplay
- `ffplay` como subprocess no macOS não recebe permissão de dispositivo de áudio
- `afplay` (player nativo macOS) funciona corretamente via `subprocess.Popen`
- Arquivo temporário MP3 é necessário (afplay não aceita FIFO/pipe — precisa fazer seek no arquivo)

### VAD Package: webrtcvad-wheels
- `webrtcvad` (original) quebra com setuptools 82+ (`pkg_resources` não encontrado)
- `webrtcvad-wheels` é um drop-in replacement com wheels pré-compilados

### Barge-in (Interrupção de TTS) — Não Implementado
- Tentativa com thread VAD monitor: monitor acorda após 0.8s, detecta ruído ambiente, seta `stop_event`
- Race condition: para respostas longas, ElevenLabs leva >0.8s para responder → `stop_event` já está True quando afplay inicia → silêncio imediato
- Solução correta exige: (1) confirmar que afplay iniciou playback, (2) só então ligar o monitor
- Implementação futura — para POC, `speak()` é chamado sem `stop_event`

### LangGraph Stream — Filtro de Nós
- `.stream()` emite eventos de todos os nós (`agent`, `tools`)
- Filtrar por `metadata.get("langgraph_node") == "agent"` para exibir apenas respostas do LLM
- Conteúdo pode ser `str` ou `list[dict]` com `{"type": "text", "text": "..."}` — tratar ambos

---

## Extensões Futuras (não implementar agora)

- Deepgram Streaming ASR (latência real-time)
- PostgreSQL + pgvector para memória persistente
- Langfuse para observabilidade de traces
- Autenticação real de usuário
- Integração com API de corretora (B3)
- Deploy em container com FastAPI endpoint (webhook Twilio)
- Barge-in (interrupção de TTS durante fala do usuário)
- Suporte multiplataforma para reprodução de áudio (Linux/Windows)

---

*Este documento é o contrato de desenvolvimento. Qualquer mudança arquitetural deve ser refletida aqui antes de ser implementada.*
