from langchain_core.tools import tool
from src.tools.mock_data import MOCK_USER


@tool
def get_market_data(asset: str) -> dict:
    """Retorna dados de mercado (cotação atual) de um ativo.

    Args:
        asset: Ticker do ativo (ex: PETR4, VALE3)
    """
    asset_upper = asset.upper()
    portfolio = MOCK_USER["portfolio"]

    if asset_upper not in portfolio:
        return {"error": f"Ativo '{asset_upper}' não encontrado na base de dados."}

    position = portfolio[asset_upper]
    if "current_price" not in position:
        return {"error": f"Cotação por preço unitário não disponível para '{asset_upper}' (renda fixa)."}

    return {
        "asset": asset_upper,
        "current_price": position["current_price"],
        "avg_price": position.get("avg_price"),
    }
