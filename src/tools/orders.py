from langchain_core.tools import tool
from src.tools.mock_data import MOCK_USER


@tool
def simulate_order(asset: str, action: str, qty: int, price: float) -> dict:
    """Simula uma ordem de compra ou venda de um ativo.

    Args:
        asset: Ticker do ativo (ex: PETR4, VALE3)
        action: 'buy' para compra ou 'sell' para venda
        qty: Quantidade de cotas/ações
        price: Preço unitário simulado
    """
    if action not in ("buy", "sell"):
        return {"error": f"Ação inválida '{action}'. Use 'buy' ou 'sell'."}

    total = round(qty * price, 2)
    asset_upper = asset.upper()

    if action == "buy":
        if total > MOCK_USER["balance"]:
            return {
                "error": f"Saldo insuficiente. Total necessário: R$ {total:.2f}, disponível: R$ {MOCK_USER['balance']:.2f}"
            }
        return {"asset": asset_upper, "action": "buy", "qty": qty, "price": price, "total": total}

    portfolio = MOCK_USER["portfolio"]
    if asset_upper not in portfolio:
        return {"error": f"Ativo '{asset_upper}' não encontrado no portfólio."}

    holding = portfolio[asset_upper]
    if "qty" not in holding:
        return {"error": f"Ativo '{asset_upper}' não permite venda por quantidade (renda fixa)."}

    if qty > holding["qty"]:
        return {
            "error": f"Quantidade insuficiente. Solicitado: {qty}, disponível: {holding['qty']}"
        }

    return {"asset": asset_upper, "action": "sell", "qty": qty, "price": price, "total": total}
