from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage


class ConversationMemory:
    def __init__(self, max_messages: int = 20):
        self._messages: list[BaseMessage] = []
        self.summary: str | None = None
        self.max_messages = max_messages

    def add(self, message: BaseMessage) -> None:
        self._messages.append(message)

    def get_messages(self) -> list[BaseMessage]:
        if self.summary:
            prefix = SystemMessage(content=f"Resumo da conversa anterior: {self.summary}")
            return [prefix] + list(self._messages)
        return list(self._messages)

    @property
    def needs_compression(self) -> bool:
        return len(self._messages) >= self.max_messages

    def compress(self, llm) -> None:
        compression_prompt = [
            HumanMessage(
                content=(
                    "Resuma a conversa abaixo em 3 a 5 linhas, preservando fatos importantes "
                    "sobre o portfólio, decisões e contexto do cliente:\n\n"
                    + "\n".join(f"{m.__class__.__name__}: {m.content}" for m in self._messages)
                )
            )
        ]
        result = llm.invoke(compression_prompt)
        self.summary = result.content
        self._messages = []

    def __len__(self) -> int:
        return len(self._messages)
