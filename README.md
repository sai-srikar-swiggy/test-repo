# Trading Terminal

A production-style retail quantitative trading research and execution platform for a single retail trader.

> **Disclaimer:** This platform is a research and automation tool. It does not guarantee profitable trading. Always understand the strategies you deploy and the risks involved.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                          Nginx (Port 80)                         │
│          /api/ → backend   /ws/ → backend   / → frontend        │
└──────────────┬──────────────────────────────┬───────────────────┘
               │                              │
    ┌──────────▼──────────┐       ┌──────────▼──────────┐
    │   FastAPI Backend   │       │    React Frontend    │
    │     (Port 8000)     │       │      (Port 3000)     │
    │                     │       │                      │
    │  ┌───────────────┐  │       │  Dashboard           │
    │  │  REST API      │  │       │  Portfolio           │
    │  │  WebSocket     │  │       │  Backtests           │
    │  │  Celery Tasks  │  │       │  Risk Monitor        │
    │  └───────────────┘  │       │  Market Data         │
    └──────────┬──────────┘       └──────────────────────┘
               │
    ┌──────────▼──────────────────────┐
    │           Data Layer             │
    │  ┌────────────┐ ┌─────────────┐ │
    │  │ PostgreSQL │ │    Redis    │ │
    │  │  (Port 5432)│ │  (Port 6379)│ │
    │  └────────────┘ └─────────────┘ │
    └──────────────────────────────────┘
               │
    ┌──────────▼──────────────────────┐
    │         Background Workers       │
    │  Celery Worker + Celery Beat     │
    │  Flower UI (Port 5555)           │
    └──────────────────────────────────┘
               │
    ┌──────────▼──────────────────────┐
    │      Research Environment        │
    │   JupyterLab (Port 8888)         │
    └──────────────────────────────────┘
```

---

## Prerequisites

- Docker 24+ and Docker Compose v2
- 4 GB RAM minimum (8 GB recommended)
- 20 GB free disk space
- Linux or macOS (Windows via WSL2)

For live trading only:
- [Zerodha Kite Connect](https://kite.trade/) API subscription
- Valid API key and access token

---

## Quick Start

### 1. Clone and configure

```bash
git clone <repo-url>
cd trading_terminal
cp .env.example .env
```

Edit `.env` with your settings. At minimum, change:
- `POSTGRES_PASSWORD`
- `SECRET_KEY` (generate with `openssl rand -hex 32`)
- `REDIS_PASSWORD`

### 2. Start the platform

```bash
make setup   # Create necessary directories
make build   # Build Docker images
make up      # Start all services
```

### 3. Verify everything is running

```bash
make logs    # Stream logs from all services
```

Then open:
- **Dashboard**: http://localhost:3000
- **API docs**: http://localhost/docs
- **JupyterLab**: http://localhost:8888 (token from `.env`)
- **Flower** (Celery monitor): http://localhost:5555

### 4. Run database migrations

```bash
make migrate
```

---

## Module Descriptions

### A. Market Data Ingestion

Fetches OHLCV candles from configurable providers and stores them in PostgreSQL.

- **Providers**: yfinance (free, default), Zerodha Kite Connect (requires subscription)
- **Supported exchanges**: NSE, BSE, NFO, MCX, CDS, CRYPTO
- **Timeframes**: 1m, 3m, 5m, 15m, 30m, 1h, 1d, 1w, 1M
- **Scheduled ingestion**: End-of-day data fetched automatically at 16:05 IST on weekdays
- **Validation**: Duplicate removal, OHLC consistency checks, price sanity guards

```bash
# Ingest data via API
curl -X POST http://localhost/api/v1/market-data/ingest \
  -H "Content-Type: application/json" \
  -d '{"symbol": "RELIANCE", "exchange": "NSE", "timeframe": "1d", "from_date": "2020-01-01T00:00:00Z"}'
```

### B. Research Environment (JupyterLab)

A sandboxed environment for strategy research with direct access to platform services.

- **Pre-loaded libraries**: pandas, numpy, scipy, ta, matplotlib, seaborn, mlflow
- **Platform integration**: Direct Python imports from `app.services`
- **Example notebooks**: `notebooks/examples/01_data_exploration.ipynb`, `02_backtesting_example.ipynb`
- **Factor library**: `factor_utils.py` — RSI, MACD, ADX, Bollinger Bands, ATR, Supertrend, VWAP, OBV
- **Feature engineering**: `feature_engineering.py` — 25+ pre-built features across trend, momentum, volatility, volume

### C. Backtesting Engine

Event-driven backtesting with realistic cost simulation.

- **Architecture**: MarketEvent → SignalEvent → OrderEvent → FillEvent queue
- **Cost model**: Commission (% of trade value) + STT (sell-side only) + slippage (% of price)
- **Order types**: MARKET (fills at open + slippage) and LIMIT (fills when bar high/low reaches price)
- **Position sizing**: Fixed fraction, risk-based (stop-loss aware), volatility-adjusted (ATR), Kelly criterion
- **Metrics**: CAGR, Sharpe, Sortino, Calmar, Max Drawdown, Win Rate, Profit Factor, Exposure %, Volatility, MAE/MFE
- **Walk-forward testing**: Sliding train/test windows with parameter optimization per fold
- **Parameter sweep**: Grid search over any strategy parameters, sorted by Sharpe ratio

### D. Paper Trading Engine

Simulated live trading with realistic order lifecycle.

- **Fills**: Simulated at market price with configurable slippage after a latency delay
- **P&L tracking**: Real-time position and portfolio value updates
- **WebSocket updates**: All fills and position changes broadcast to connected dashboards
- **No risk**: Trades execute against virtual capital — no real money involved

### E. Live Trading Engine

Real-money execution via Zerodha Kite Connect.

- **Pre-trade risk checks**: Kill switch, cash sufficiency, position size limits, drawdown limits, order count limits
- **Order lifecycle**: PENDING → OPEN → COMPLETE / REJECTED / CANCELLED
- **Retry logic**: Up to 3 retries on transient broker errors
- **WebSocket updates**: Order status changes broadcast in real time
- **Position reconciliation**: Compare platform positions vs broker to detect discrepancies

### F. Risk Management

Multi-layered risk controls preventing catastrophic losses.

- **Kill switch**: Instantly blocks all new orders; backed by Redis for sub-millisecond reads
- **Automatic kill switch**: Triggers when daily drawdown exceeds configured threshold
- **Position limits**: Maximum % of capital in a single trade
- **Concentration limits**: Maximum % in a single symbol
- **Daily drawdown**: Hard stop if portfolio falls more than X% in a day
- **Daily order count**: Prevents runaway strategy loops
- **Telegram alerts**: Real-time notifications for risk events and kill switch activation

### G. Monitoring & Observability

- **Structured logging**: JSON logs in production, colored console in development (structlog)
- **Health endpoint**: `/api/v1/system/health` — DB, Redis, CPU, memory
- **Alert system**: Telegram and email notifications for critical events
- **Celery Flower**: Real-time task queue monitoring at port 5555
- **System log viewer**: Last 500 log entries accessible from the dashboard

### H. Frontend Dashboard

React + TypeScript single-page application with real-time data.

- **Portfolio overview**: Value, P&L, open positions, deployment %
- **Strategy management**: Status, parameters, signal history
- **Backtests**: Run backtests, view equity curve charts, compare results
- **Risk monitor**: Kill switch control, live snapshot, recent risk events
- **Market data**: OHLCV chart with volume, data ingestion controls
- **System health**: Service status, metrics, alert feed, log viewer

---

## Configuration Reference

All configuration is via environment variables. Copy `.env.example` to `.env` and edit.

| Variable | Default | Description |
|---|---|---|
| `POSTGRES_HOST` | `postgres` | PostgreSQL hostname |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |
| `POSTGRES_DB` | `trading_terminal` | Database name |
| `POSTGRES_USER` | `trader` | Database user |
| `POSTGRES_PASSWORD` | *(required)* | Database password |
| `REDIS_HOST` | `redis` | Redis hostname |
| `REDIS_PORT` | `6379` | Redis port |
| `REDIS_PASSWORD` | *(required)* | Redis password |
| `SECRET_KEY` | *(required)* | JWT/session secret key |
| `ENVIRONMENT` | `development` | `development` or `production` |
| `LOG_LEVEL` | `INFO` | Logging level |
| `MARKET_DATA_SOURCE` | `yfinance` | `yfinance` or `kite` |
| `KITE_API_KEY` | *(optional)* | Zerodha Kite API key |
| `KITE_API_SECRET` | *(optional)* | Zerodha Kite API secret |
| `KITE_ACCESS_TOKEN` | *(optional)* | Zerodha Kite access token (refresh daily) |
| `TELEGRAM_BOT_TOKEN` | *(optional)* | Telegram bot token for alerts |
| `TELEGRAM_CHAT_ID` | *(optional)* | Telegram chat ID for alerts |
| `SMTP_HOST` | *(optional)* | SMTP server for email alerts |
| `SMTP_USER` | *(optional)* | SMTP username |
| `SMTP_PASSWORD` | *(optional)* | SMTP password |
| `ALERT_EMAIL` | *(optional)* | Recipient email for alerts |
| `MAX_POSITION_SIZE_PCT` | `10.0` | Max % of capital per trade |
| `MAX_DAILY_DRAWDOWN_PCT` | `3.0` | Auto kill-switch trigger threshold |
| `COMMISSION_PCT` | `0.0003` | Default commission rate |
| `STT_PCT` | `0.001` | Securities Transaction Tax rate |
| `JUPYTER_TOKEN` | *(required)* | JupyterLab access token |

---

## API Endpoints

All endpoints are prefixed with `/api/v1`.

### Market Data
| Method | Path | Description |
|---|---|---|
| GET | `/market-data/instruments` | List instruments |
| POST | `/market-data/instruments` | Create instrument |
| POST | `/market-data/ingest` | Trigger data ingestion |
| GET | `/market-data/candles` | Fetch OHLCV candles |
| GET | `/market-data/stats/{symbol}` | Data coverage stats |

### Portfolio
| Method | Path | Description |
|---|---|---|
| GET | `/portfolios` | List portfolios |
| POST | `/portfolios` | Create portfolio |
| GET | `/portfolios/{id}` | Get portfolio |
| PATCH | `/portfolios/{id}` | Update portfolio |
| DELETE | `/portfolios/{id}` | Delete portfolio |
| GET | `/portfolios/{id}/positions` | Open positions |
| GET | `/portfolios/{id}/allocation` | Capital allocation |
| GET | `/portfolios/{id}/transactions` | Transaction history |

### Orders
| Method | Path | Description |
|---|---|---|
| POST | `/orders` | Place order |
| GET | `/orders` | List orders |
| GET | `/orders/{id}` | Get order |
| GET | `/orders/{id}/trades` | Order fills |

### Backtests
| Method | Path | Description |
|---|---|---|
| POST | `/backtests` | Submit backtest |
| GET | `/backtests` | List backtests |
| GET | `/backtests/{id}` | Get backtest results |
| GET | `/backtests/{id}/trades` | Individual trades |
| GET | `/backtests/{id}/equity-curve` | Equity curve data |
| DELETE | `/backtests/{id}` | Delete backtest |
| POST | `/backtests/parameter-sweep` | Run parameter sweep |

### Risk
| Method | Path | Description |
|---|---|---|
| GET | `/risk/{portfolio_id}/config` | Get risk config |
| PATCH | `/risk/{portfolio_id}/config` | Update risk limits |
| POST | `/risk/{portfolio_id}/kill-switch` | Activate/deactivate kill switch |
| GET | `/risk/{portfolio_id}/events` | Risk event log |
| GET | `/risk/{portfolio_id}/snapshot` | Current risk snapshot |

### System
| Method | Path | Description |
|---|---|---|
| GET | `/system/health` | Health check |
| GET | `/system/logs` | Recent system logs |
| GET | `/system/alerts` | Alerts |
| POST | `/system/alerts` | Create alert |
| POST | `/system/alerts/test` | Send test notification |

### WebSocket
| Path | Description |
|---|---|
| `/ws/portfolio/{portfolio_id}` | Real-time portfolio updates |
| `/ws/system` | System-wide broadcast channel |

---

## Adding a Custom Strategy

1. Create a new file in `backend/strategies/`:

```python
# backend/strategies/my_strategy.py
from app.services.backtesting.engine import BaseStrategy
import pandas as pd

class MyStrategy(BaseStrategy):
    """
    Required parameters: (define in __init__)
    """

    def __init__(self, parameters: dict):
        super().__init__(parameters)
        self.lookback = parameters.get('lookback', 20)

    def on_bar(self, symbol: str, bar: pd.Series) -> None:
        bars = self.bars[symbol]
        if len(bars) < self.lookback:
            return

        # Your signal logic here
        if some_condition:
            self.signal(symbol, 'BUY')
        elif other_condition:
            self.signal(symbol, 'SELL')
```

2. The strategy is automatically discovered by the backtest worker — no registration needed.

3. Test it in JupyterLab:

```python
from strategies.my_strategy import MyStrategy
from app.services.backtesting.engine import BacktestEngine

strategy = MyStrategy(parameters={'lookback': 20})
engine = BacktestEngine(strategy=strategy, data=data, initial_capital=1_000_000)
result = engine.run()
```

4. Submit via API:

```json
POST /api/v1/backtests
{
  "strategy_name": "MyStrategy",
  "symbols": ["RELIANCE"],
  "start_date": "2020-01-01T00:00:00Z",
  "end_date": "2024-01-01T00:00:00Z",
  "initial_capital": 1000000,
  "timeframe": "1d",
  "parameters": {"lookback": 20}
}
```

---

## Testing

```bash
# Run full test suite
make test

# Run with coverage report
cd backend && python -m pytest --cov=app --cov-report=html tests/

# Run specific test file
cd backend && python -m pytest tests/test_backtesting.py -v

# Run linting
make lint

# Run type checking
cd backend && mypy app/
```

Tests use a separate PostgreSQL database (`trading_terminal_test`). The test database is created and dropped automatically for each test session.

---

## Deployment Guide

### Development

```bash
make up
```

Services run with hot-reload enabled. Frontend uses Vite dev server.

### Production

1. **Update `.env`**:
   ```
   ENVIRONMENT=production
   LOG_LEVEL=WARNING
   ```
   Use strong, randomly generated passwords for all secrets.

2. **TLS termination**: Configure Nginx with Let's Encrypt certificates or terminate TLS at your load balancer/CDN. Never run without TLS in production.

3. **Build production images**:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml build
   ```

4. **Database backups**:
   ```bash
   make backup   # Creates timestamped dump in ./backups/
   ```
   Schedule this via cron: `0 2 * * * cd /path/to/trading_terminal && make backup`

5. **Monitoring**: Consider forwarding logs to a managed log service (Papertrail, Datadog, CloudWatch). The backend emits structured JSON logs in production.

6. **Zerodha Kite access token**: The access token expires daily after market close. You must refresh it each day before markets open. Options:
   - Update `KITE_ACCESS_TOKEN` in `.env` and restart backend each morning
   - Implement a token refresh script using the Kite login flow

---

## Risk and Operational Failure Points

### Known Risks

| Risk | Mitigation |
|---|---|
| Kite access token expiry | Platform rejects orders if token is stale; check System Health page |
| Data gaps in OHLCV | Validation service detects and logs gaps; backtest excludes incomplete bars |
| Kill switch not triggering | Kill switch is checked in-process; Redis must be reachable |
| Duplicate orders on reconnect | Order IDs are idempotent; broker-side deduplication via `variety`+`tag` |
| Strategy bug placing unlimited orders | Daily order count limit in RiskManager |
| Runaway position sizing | `MAX_POSITION_SIZE_PCT` hard cap enforced before every order |
| Database connection pool exhaustion | Pool size configurable; monitor via `/system/health` |
| Redis unavailability | Kill switch fails open (blocks all orders) if Redis unreachable |

### Operational Checklist (Daily)

- [ ] Verify system health at http://localhost:3000/system
- [ ] Refresh Kite access token if using live trading
- [ ] Check yesterday's EOD data ingestion completed (Market Data page)
- [ ] Review risk events from previous session
- [ ] Confirm kill switch is deactivated if ready to trade

---

## CI/CD

GitHub Actions runs on every push and pull request:

1. **Test job**: Spins up PostgreSQL and Redis service containers, runs ruff linting, mypy type checking, and pytest with coverage.
2. **Frontend build job**: Runs `npm install` and `npm run build` to verify TypeScript compilation.
3. **Docker build job**: Builds backend and frontend Docker images (runs only on `main` branch).

```bash
# Mirrors CI locally
make lint && make test
```

---

## Directory Structure

```
trading_terminal/
├── backend/
│   ├── alembic/              # Database migrations
│   ├── app/
│   │   ├── api/v1/           # FastAPI route handlers
│   │   ├── core/             # Logging, exceptions, dependencies
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── services/
│   │   │   ├── backtesting/  # Backtest engine
│   │   │   ├── live_trading/ # Kite broker integration
│   │   │   ├── market_data/  # Data providers and ingestion
│   │   │   ├── notifications/# Telegram / email alerts
│   │   │   ├── paper_trading/# Simulated trading engine
│   │   │   ├── research/     # Factor utils, feature engineering
│   │   │   └── risk/         # Risk manager and position sizing
│   │   ├── websockets/       # WebSocket manager and handlers
│   │   ├── workers/          # Celery tasks
│   │   ├── config.py
│   │   ├── database.py
│   │   └── main.py
│   ├── strategies/           # Strategy implementations
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/       # Reusable UI components
│   │   ├── hooks/            # Custom React hooks
│   │   ├── pages/            # Route-level page components
│   │   └── services/         # API client
│   ├── Dockerfile
│   └── package.json
├── notebooks/
│   └── examples/             # Example research notebooks
├── nginx/
│   └── nginx.conf
├── postgres/
│   └── init.sql
├── scripts/
│   ├── setup.sh
│   └── backup_db.sh
├── .github/workflows/ci.yml
├── .env.example
├── docker-compose.yml
├── Makefile
└── README.md
```

---

## Technology Stack

| Layer | Technology |
|---|---|
| Backend framework | FastAPI 0.115 + Python 3.12 |
| Database | PostgreSQL 16 + SQLAlchemy 2.x async |
| Cache / Queue | Redis 7 |
| Background tasks | Celery 5 + Celery Beat |
| Data providers | yfinance (free), Zerodha Kite Connect |
| Technical indicators | ta-lib wrapper (`ta` package) |
| Structured logging | structlog |
| Retry logic | tenacity |
| Frontend | React 18 + TypeScript + Vite |
| Styling | Tailwind CSS |
| Charts | Recharts |
| HTTP client | axios, httpx |
| Data analysis | pandas, numpy, scipy |
| Experiment tracking | MLflow (optional) |
| Containerization | Docker + Docker Compose |
| Reverse proxy | Nginx |
| Research | JupyterLab |
| CI | GitHub Actions |
