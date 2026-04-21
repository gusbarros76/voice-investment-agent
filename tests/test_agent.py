import pytest
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from src.agent.graph import build_graph
from src.agent.state import AgentState
from src.agent.prompts import SYSTEM_PROMPT


# Fake LLM que responde sem chamar tools
class FakeLLM:
    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        return AIMessage(content="Aqui está o seu portfólio: PETR4 e VALE3.")


# Fake LLM que simula chamada de tool na 1ª chamada, texto na 2ª
class FakeLLMWithToolCall:
    def __init__(self):
        self._call_count = 0

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self._call_count += 1
        if self._call_count == 1:
            return AIMessage(
                content="",
                tool_calls=[{"name": "get_portfolio", "args": {}, "id": "call_001", "type": "tool_call"}],
            )
        return AIMessage(content="Aqui estão suas posições.")


# --- prompts ---

def test_system_prompt_is_portuguese():
    assert isinstance(SYSTEM_PROMPT, str)
    assert len(SYSTEM_PROMPT) > 50
    portuguese_words = ["você", "portfólio", "investimento", "cliente"]
    assert any(w in SYSTEM_PROMPT.lower() for w in portuguese_words)


# --- graph structure ---

def test_graph_can_be_built_with_fake_llm():
    graph = build_graph(llm=FakeLLM())
    assert graph is not None


def test_graph_has_callable_invoke():
    graph = build_graph(llm=FakeLLM())
    assert callable(graph.invoke)


# --- agent invocation ---

def test_agent_responds_to_human_message():
    graph = build_graph(llm=FakeLLM())
    state = graph.invoke({
        "messages": [HumanMessage(content="Quais são minhas posições?")],
        "user_id": "USR001",
        "turn_count": 0,
        "last_tool_called": None,
        "memory_summary": None,
    })
    last_msg = state["messages"][-1]
    assert isinstance(last_msg, AIMessage)
    assert len(last_msg.content) > 0


def test_agent_increments_turn_count():
    graph = build_graph(llm=FakeLLM())
    state = graph.invoke({
        "messages": [HumanMessage(content="Oi")],
        "user_id": "USR001",
        "turn_count": 0,
        "last_tool_called": None,
        "memory_summary": None,
    })
    assert state["turn_count"] == 1


def test_agent_second_turn_increments_again():
    graph = build_graph(llm=FakeLLM())
    state1 = graph.invoke({
        "messages": [HumanMessage(content="Primeira pergunta")],
        "user_id": "USR001",
        "turn_count": 0,
        "last_tool_called": None,
        "memory_summary": None,
    })
    state2 = graph.invoke({
        **state1,
        "messages": state1["messages"] + [HumanMessage(content="Segunda pergunta")],
    })
    assert state2["turn_count"] == 2


def test_agent_records_last_tool_called():
    graph = build_graph(llm=FakeLLMWithToolCall())
    state = graph.invoke({
        "messages": [HumanMessage(content="Mostra meu portfólio")],
        "user_id": "USR001",
        "turn_count": 0,
        "last_tool_called": None,
        "memory_summary": None,
    })
    assert state["last_tool_called"] == "get_portfolio"


def test_agent_uses_memory_summary_when_present():
    responses = []

    class CapturingLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            responses.append(messages)
            return AIMessage(content="Ok.")

    graph = build_graph(llm=CapturingLLM())
    graph.invoke({
        "messages": [HumanMessage(content="Continua...")],
        "user_id": "USR001",
        "turn_count": 3,
        "last_tool_called": None,
        "memory_summary": "Resumo: falamos sobre PETR4.",
    })
    all_contents = " ".join(
        m.content for m in responses[0] if hasattr(m, "content") and isinstance(m.content, str)
    )
    assert "PETR4" in all_contents
