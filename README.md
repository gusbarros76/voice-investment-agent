# Voice Investment Agent

POC de agente conversacional por voz para o setor de investimentos. Demonstra o pipeline completo de áudio: captura de voz → transcrição → raciocínio com LLM → síntese de fala.

Desenvolvido como portfólio técnico para posição de **IA Engineer / LLM Engineer** em empresa de investimentos com foco em Call Center conversacional.

**Autor:** Gustavo Barros Messora | [github.com/gusbarros76](https://github.com/gusbarros76)

---

## Arquitetura

```mermaid
flowchart TD
    MIC["🎤 Microfone\nPyAudio"]
    VAD["VAD\nwebrtcvad-wheels\nDetecta fim de fala"]
    ASR["ASR\nfaster-whisper medium\nTranscrição PT-BR local"]
    AGENT["LangGraph ReAct Agent\nclaude-sonnet-4-6\nRaciocínio + Tool Use"]
    MEM["ConversationMemory\nIn-memory + resumo LLM\naté 20 mensagens"]
    TOOLS["Tools Registry"]
    PORT["get_portfolio()\nPosições atuais"]
    BAL["get_balance()\nSaldo disponível"]
    ORD["simulate_order()\nSimular compra/venda"]
    PERF["get_performance()\nRentabilidade"]
    MKT["get_market_data()\nCotações"]
    TTS["TTS\nElevenLabs eleven_turbo_v2_5\n~1s latência"]
    PLAY["afplay\nmacOS subprocess\nReprodutor nativo"]
    SPK["🔊 Saída de áudio"]

    MIC --> VAD --> ASR --> AGENT
    AGENT <--> MEM
    AGENT --> TOOLS
    TOOLS --> PORT & BAL & ORD & PERF & MKT
    TOOLS --> AGENT
    AGENT --> TTS --> PLAY --> SPK
```

---

## Stack Técnico

| Camada | Tecnologia |
|---|---|
| Runtime | Python 3.12 |
| Package manager | uv |
| LLM | Claude (`claude-sonnet-4-6`) via langchain-anthropic |
| Orquestração | LangGraph 0.2.x (StateGraph + ToolNode) |
| ASR | faster-whisper medium (CPU, PT-BR) |
| TTS | ElevenLabs `eleven_turbo_v2_5` (streaming) |
| VAD | webrtcvad-wheels + PyAudio |
| Reprodução | afplay (macOS nativo) |
| Config | python-dotenv |
| Testes | pytest + unittest.mock |

---

## Requisitos

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (gerenciador de pacotes)
- macOS (para `afplay` no modo voz; modo texto funciona em qualquer SO)
- Microfone (apenas modo voz)
- Chaves de API: [Anthropic](https://console.anthropic.com/) e [ElevenLabs](https://elevenlabs.io/)

---

## Instalação

```bash
# Clone o repositório
git clone https://github.com/gusbarros76/voice-investment-agent.git
cd voice-investment-agent

# Configure as variáveis de ambiente
cp .env.example .env
# Edite .env com suas chaves de API

# Instale as dependências
uv sync
```

---

## Uso

### Modo Texto (sem microfone — ideal para desenvolvimento)

```bash
uv run python -m src.main --text-mode
```

```
Agente de Investimentos — modo texto
Digite 'sair' para encerrar.

Você: Quais são minhas posições atuais?

Agente: Olá, João! Aqui estão suas posições atuais:

- PETR4: 100 ações | PM R$ 38,50 | Atual R$ 41,20 | +7,0%
- VALE3: 50 ações | PM R$ 72,00 | Atual R$ 68,90 | -4,3%
- Tesouro SELIC 2029: R$ 15.000 | SELIC+0,1%
- CDB Banco X: R$ 10.000 | 120% CDI
```

### Modo Voz (microfone + ElevenLabs)

```bash
uv run python -m src.main
```

Fale ao microfone — o agente responde por voz. Pressione `Ctrl+C` para encerrar.

---

## Testes

```bash
# Todos os testes
uv run pytest tests/ -v

# Apenas testes CI-friendly (sem hardware de voz)
uv run pytest tests/test_tools.py tests/test_agent.py tests/test_memory.py tests/test_voice.py -v
```

> `tests/test_voice.py` testa ASR e TTS com mocks. O VAD (`vad.py`) requer microfone físico e não é testável em CI.

---

## Cenários de Demo

| Cenário | Utterance |
|---|---|
| Consulta de portfólio | "Quais são minhas posições atuais?" |
| Saldo + intenção de compra | "Quanto tenho disponível? Quero comprar mais PETR4." |
| Simulação de ordem | "Simula a compra de 50 ações de VALE3 pelo preço atual." |
| Rentabilidade | "Como está minha carteira esse mês? E no ano?" |
| Contexto multi-turno | "Me fala da PETR4." → "E o rendimento dela comparado com o Tesouro?" |
| Dado de mercado + decisão | "Qual o preço atual do dólar?" → "Vale a pena diversificar em dólar agora?" |

---

## Dados Simulados

O agente opera sobre um cliente fictício (`USR001 — João Silva`) com portfólio de:

- **PETR4** — 100 ações, PM R$ 38,50, atual R$ 41,20
- **VALE3** — 50 ações, PM R$ 72,00, atual R$ 68,90
- **Tesouro SELIC 2029** — R$ 15.000 (SELIC+0,1%)
- **CDB Banco X** — R$ 10.000 (120% CDI)
- **Saldo disponível** — R$ 3.500,00

---

## Estrutura do Projeto

```
src/
├── main.py          # Entry point (--text-mode | modo voz)
├── config.py        # Variáveis de ambiente validadas
├── agent/
│   ├── graph.py     # StateGraph LangGraph + prompt caching
│   ├── state.py     # AgentState TypedDict
│   ├── memory.py    # ConversationMemory (compressão via LLM)
│   └── prompts.py   # System prompt em PT-BR
├── tools/
│   ├── mock_data.py # Dados simulados do cliente
│   ├── portfolio.py # get_portfolio, get_balance
│   ├── orders.py    # simulate_order
│   ├── market.py    # get_market_data
│   └── performance.py # get_performance
└── voice/
    ├── vad.py       # Captura com detecção de atividade de voz
    ├── asr.py       # Transcrição com faster-whisper
    └── tts.py       # Síntese de fala com ElevenLabs
```

---

## Decisões de Design

Ver [ARCHITECTURE.md](./ARCHITECTURE.md) para decisões técnicas detalhadas, trade-offs e lições aprendidas durante o desenvolvimento.

---

## Extensões Futuras

- **ASR streaming** — Deepgram para latência real-time (vs ~2s do Whisper)
- **Memória persistente** — PostgreSQL + pgvector
- **Observabilidade** — Langfuse para traces de LLM
- **Deploy** — FastAPI + Twilio webhook para Call Center real
- **Barge-in** — interrupção do TTS quando usuário começa a falar
- **Integração B3** — API de corretora real

---

## Licença

MIT
