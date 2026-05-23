"""WebSocket endpoint handlers."""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app.websockets.manager import ws_manager
from app.core.logging import get_logger

logger = get_logger(__name__)


def register_websocket_routes(app: FastAPI) -> None:

    @app.websocket("/ws/portfolio/{portfolio_id}")
    async def portfolio_ws(websocket: WebSocket, portfolio_id: str):
        """Real-time feed for a specific portfolio (fills, PnL updates, risk events)."""
        await ws_manager.connect_portfolio(websocket, portfolio_id)
        try:
            while True:
                data = await websocket.receive_text()
                # Handle ping/pong keepalive
                if data == "ping":
                    await websocket.send_text("pong")
        except WebSocketDisconnect:
            await ws_manager.disconnect_portfolio(websocket, portfolio_id)

    @app.websocket("/ws/system")
    async def system_ws(websocket: WebSocket):
        """System-wide feed: health, logs, alerts."""
        await ws_manager.connect_system(websocket)
        try:
            while True:
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_text("pong")
        except WebSocketDisconnect:
            await ws_manager.disconnect_system(websocket)
