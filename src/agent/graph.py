from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langchain_core.messages import SystemMessage

from src.agent.state import AgentState
from src.agent.prompts import SYSTEM_PROMPT
from src.tools.portfolio import get_portfolio, get_balance
from src.tools.orders import simulate_order
from src.tools.market import get_market_data
from src.tools.performance import get_performance

TOOLS = [get_portfolio, get_balance, simulate_order, get_market_data, get_performance]


def build_graph(llm=None):
    """Constrói e compila o StateGraph do agente de investimentos.

    Args:
        llm: modelo LLM opcional; se None, usa ChatAnthropic com claude-sonnet-4-6.
             Injetar um LLM mock em testes para evitar chamadas de API.

    Returns:
        CompiledStateGraph pronto para invocar via .invoke() ou .stream().
    """
    if llm is None:
        from langchain_anthropic import ChatAnthropic
        from src.config import config
        llm = ChatAnthropic(
            model="claude-sonnet-4-6",
            api_key=config.anthropic_api_key,
            max_tokens=1024,
        )

    llm_with_tools = llm.bind_tools(TOOLS)
    tool_node = ToolNode(TOOLS)

    # System message with prompt caching — static content is cached after first turn
    _cached_system = SystemMessage(
        content=SYSTEM_PROMPT,
        additional_kwargs={"cache_control": {"type": "ephemeral"}},
    )

    def call_agent(state: AgentState) -> dict:
        messages = list(state["messages"])
        if state.get("memory_summary"):
            messages = [SystemMessage(content=f"Resumo da conversa anterior: {state['memory_summary']}")] + messages
        messages = [_cached_system] + messages

        response = llm_with_tools.invoke(messages)

        last_tool = state.get("last_tool_called")
        if hasattr(response, "tool_calls") and response.tool_calls:
            last_tool = response.tool_calls[0]["name"]

        return {
            "messages": [response],
            "turn_count": state.get("turn_count", 0) + 1,
            "last_tool_called": last_tool,
        }

    def should_continue(state: AgentState) -> str:
        last = state["messages"][-1]
        if hasattr(last, "tool_calls") and last.tool_calls:
            return "tools"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("agent", call_agent)
    graph.add_node("tools", tool_node)
    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")

    return graph.compile()
