import pytest
from src.tools.portfolio import get_portfolio, get_balance
from src.tools.orders import simulate_order
from src.tools.market import get_market_data
from src.tools.performance import get_performance


# --- get_portfolio ---

def test_get_portfolio_returns_all_positions():
    result = get_portfolio.invoke({})
    assert "portfolio" in result
    assert "PETR4" in result["portfolio"]
    assert "VALE3" in result["portfolio"]
    assert "TESOURO_SELIC_2029" in result["portfolio"]
    assert "CDB_BANCO_X" in result["portfolio"]


def test_get_portfolio_petr4_has_required_fields():
    result = get_portfolio.invoke({})
    petr4 = result["portfolio"]["PETR4"]
    assert "qty" in petr4
    assert "avg_price" in petr4
    assert "current_price" in petr4


# --- get_balance ---

def test_get_balance_returns_positive_value():
    result = get_balance.invoke({})
    assert "balance" in result
    assert result["balance"] > 0


def test_get_balance_matches_mock():
    result = get_balance.invoke({})
    assert result["balance"] == 3500.00


# --- simulate_order ---

def test_simulate_order_buy_valid():
    result = simulate_order.invoke({"asset": "PETR4", "action": "buy", "qty": 10, "price": 41.20})
    assert "error" not in result
    assert result["total"] == pytest.approx(412.00)
    assert result["action"] == "buy"
    assert result["asset"] == "PETR4"


def test_simulate_order_buy_insufficient_balance():
    result = simulate_order.invoke({"asset": "PETR4", "action": "buy", "qty": 10000, "price": 41.20})
    assert "error" in result


def test_simulate_order_sell_valid():
    result = simulate_order.invoke({"asset": "PETR4", "action": "sell", "qty": 10, "price": 41.20})
    assert "error" not in result
    assert result["total"] == pytest.approx(412.00)
    assert result["action"] == "sell"


def test_simulate_order_sell_asset_not_in_portfolio():
    result = simulate_order.invoke({"asset": "MGLU3", "action": "sell", "qty": 10, "price": 5.00})
    assert "error" in result


def test_simulate_order_sell_qty_exceeds_holdings():
    result = simulate_order.invoke({"asset": "VALE3", "action": "sell", "qty": 9999, "price": 68.90})
    assert "error" in result


def test_simulate_order_invalid_action():
    result = simulate_order.invoke({"asset": "PETR4", "action": "hold", "qty": 10, "price": 41.20})
    assert "error" in result


# --- get_market_data ---

def test_get_market_data_known_asset():
    result = get_market_data.invoke({"asset": "PETR4"})
    assert "error" not in result
    assert "current_price" in result
    assert result["asset"] == "PETR4"


def test_get_market_data_unknown_asset():
    result = get_market_data.invoke({"asset": "XPTO99"})
    assert "error" in result


def test_get_market_data_case_insensitive():
    result = get_market_data.invoke({"asset": "petr4"})
    assert "error" not in result
    assert result["asset"] == "PETR4"


# --- get_performance ---

def test_get_performance_day():
    result = get_performance.invoke({"period": "day"})
    assert "error" not in result
    assert "performance" in result
    assert result["period"] == "day"


def test_get_performance_year():
    result = get_performance.invoke({"period": "year"})
    assert "error" not in result
    assert result["performance"] == "+12.4%"


def test_get_performance_since_start():
    result = get_performance.invoke({"period": "since_start"})
    assert "error" not in result
    assert "performance" in result


def test_get_performance_invalid_period():
    result = get_performance.invoke({"period": "week"})
    assert "error" in result
