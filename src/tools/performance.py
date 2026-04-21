from langchain_core.tools import tool
from src.tools.mock_data import MOCK_USER

VALID_PERIODS = ("day", "month", "year", "since_start")


@tool
def get_performance(period: str) -> dict:
    """Retorna a rentabilidade do portfólio para um período específico.

    Args:
        period: Período desejado — 'day', 'month', 'year' ou 'since_start'
    """
    if period not in VALID_PERIODS:
        return {
            "error": f"Período '{period}' inválido. Use: {', '.join(VALID_PERIODS)}"
        }

    return {
        "period": period,
        "performance": MOCK_USER["performance"][period],
        "user_id": MOCK_USER["id"],
    }
