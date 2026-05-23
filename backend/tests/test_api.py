"""Integration tests for the FastAPI endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


@pytest.mark.asyncio
async def test_create_portfolio(client: AsyncClient):
    response = await client.post("/api/v1/portfolios", json={
        "name": "Test Paper Portfolio",
        "mode": "paper",
        "initial_capital": 1000000.0,
    })
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Paper Portfolio"
    assert data["current_capital"] == 1000000.0
    assert data["mode"] == "paper"


@pytest.mark.asyncio
async def test_list_portfolios(client: AsyncClient):
    # Create one first
    await client.post("/api/v1/portfolios", json={
        "name": "List Test Portfolio",
        "mode": "paper",
        "initial_capital": 500000.0,
    })
    response = await client.get("/api/v1/portfolios")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_create_strategy(client: AsyncClient):
    response = await client.post("/api/v1/strategies", json={
        "name": "TestMAStrategy",
        "description": "Moving average crossover",
        "parameters": {"fast": 10, "slow": 50},
        "timeframe": "1d",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "TestMAStrategy"
    assert data["status"] == "inactive"


@pytest.mark.asyncio
async def test_system_health(client: AsyncClient):
    response = await client.get("/api/v1/system/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "database" in data
    assert "redis" in data


@pytest.mark.asyncio
async def test_list_instruments(client: AsyncClient):
    response = await client.get("/api/v1/market-data/instruments")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_risk_config_default(client: AsyncClient):
    # Create portfolio first
    port_resp = await client.post("/api/v1/portfolios", json={
        "name": "Risk Test Portfolio",
        "mode": "paper",
        "initial_capital": 1000000.0,
    })
    portfolio_id = port_resp.json()["id"]

    response = await client.get(f"/api/v1/risk/{portfolio_id}/config")
    assert response.status_code == 200
    config = response.json()
    assert config["max_position_size_pct"] == 5.0
    assert config["kill_switch_active"] == False
