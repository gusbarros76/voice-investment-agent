from langchain_core.tools import tool
from src.tools.mock_data import MOCK_USER


@tool
def get_portfolio() -> dict:
    """Retorna as posições atuais do portfólio do cliente."""
    return {"user_id": MOCK_USER["id"], "portfolio": MOCK_USER["portfolio"]}


@tool
def get_balance() -> dict:
    """Retorna o saldo disponível para investimento."""
    return {"user_id": MOCK_USER["id"], "balance": MOCK_USER["balance"]}
