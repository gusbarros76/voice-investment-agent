import pytest
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from src.agent.memory import ConversationMemory


def test_memory_starts_empty():
    mem = ConversationMemory()
    assert len(mem) == 0


def test_memory_add_stores_human_message():
    mem = ConversationMemory()
    mem.add(HumanMessage(content="Olá"))
    assert len(mem) == 1


def test_memory_add_multiple_messages_preserves_order():
    mem = ConversationMemory()
    mem.add(HumanMessage(content="primeira"))
    mem.add(AIMessage(content="segunda"))
    mem.add(HumanMessage(content="terceira"))
    msgs = mem.get_messages()
    assert msgs[0].content == "primeira"
    assert msgs[1].content == "segunda"
    assert msgs[2].content == "terceira"


def test_memory_get_messages_returns_all():
    mem = ConversationMemory()
    mem.add(HumanMessage(content="a"))
    mem.add(AIMessage(content="b"))
    assert len(mem.get_messages()) == 2


def test_memory_no_summary_prefix_when_empty():
    mem = ConversationMemory()
    mem.add(HumanMessage(content="msg"))
    msgs = mem.get_messages()
    assert not any(isinstance(m, SystemMessage) for m in msgs)


def test_memory_needs_compression_false_below_limit():
    mem = ConversationMemory(max_messages=5)
    for i in range(4):
        mem.add(HumanMessage(content=f"msg {i}"))
    assert not mem.needs_compression


def test_memory_needs_compression_true_at_limit():
    mem = ConversationMemory(max_messages=5)
    for i in range(5):
        mem.add(HumanMessage(content=f"msg {i}"))
    assert mem.needs_compression


def test_memory_compress_sets_summary():
    class FakeLLM:
        def invoke(self, messages):
            return AIMessage(content="Resumo: o usuário perguntou sobre portfólio.")

    mem = ConversationMemory(max_messages=3)
    mem.add(HumanMessage(content="Quais minhas posições?"))
    mem.add(AIMessage(content="Você tem PETR4 e VALE3."))
    mem.add(HumanMessage(content="E o saldo?"))
    mem.compress(FakeLLM())
    assert mem.summary == "Resumo: o usuário perguntou sobre portfólio."


def test_memory_compress_clears_messages():
    class FakeLLM:
        def invoke(self, messages):
            return AIMessage(content="Resumo sintético.")

    mem = ConversationMemory(max_messages=3)
    for i in range(3):
        mem.add(HumanMessage(content=f"msg {i}"))
    mem.compress(FakeLLM())
    assert len(mem) == 0


def test_memory_get_messages_includes_summary_as_system_prefix():
    mem = ConversationMemory()
    mem.summary = "Resumo: falamos sobre PETR4."
    mem.add(HumanMessage(content="Nova pergunta"))
    msgs = mem.get_messages()
    assert isinstance(msgs[0], SystemMessage)
    assert "PETR4" in msgs[0].content
    assert msgs[1].content == "Nova pergunta"
