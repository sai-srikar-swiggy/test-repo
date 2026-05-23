"""
WebSocket connection manager.
Supports per-portfolio rooms and system-wide broadcast channels.
"""

import asyncio
import json
from collections import defaultdict

from fastapi import WebSocket
from app.core.logging import get_logger

logger = get_logger(__name__)


class WebSocketManager:
    def __init__(self) -> None:
        # portfolio_id → set of active WebSocket connections
        self._portfolio_rooms: dict[str, set[WebSocket]] = defaultdict(set)
        # system-wide connections (for health, logs, etc.)
        self._system_connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        logger.info("WebSocket manager started")

    async def stop(self) -> None:
        # Close all open connections on shutdown
        all_ws = set()
        for room in self._portfolio_rooms.values():
            all_ws.update(room)
        all_ws.update(self._system_connections)
        for ws in all_ws:
            try:
                await ws.close()
            except Exception:
                pass
        logger.info("WebSocket manager stopped")

    async def connect_portfolio(self, websocket: WebSocket, portfolio_id: str) -> None:
        await websocket.accept()
        async with self._lock:
            self._portfolio_rooms[portfolio_id].add(websocket)
        logger.info("WS connected", channel="portfolio", portfolio_id=portfolio_id)

    async def disconnect_portfolio(self, websocket: WebSocket, portfolio_id: str) -> None:
        async with self._lock:
            self._portfolio_rooms[portfolio_id].discard(websocket)
        logger.info("WS disconnected", channel="portfolio", portfolio_id=portfolio_id)

    async def connect_system(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._system_connections.add(websocket)
        logger.info("WS connected", channel="system")

    async def disconnect_system(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._system_connections.discard(websocket)

    async def broadcast_portfolio(self, portfolio_id: str, data: dict) -> None:
        message = json.dumps(data, default=str)
        dead = set()
        for ws in list(self._portfolio_rooms.get(portfolio_id, set())):
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)
        if dead:
            async with self._lock:
                self._portfolio_rooms[portfolio_id] -= dead

    async def broadcast_system(self, data: dict) -> None:
        message = json.dumps(data, default=str)
        dead = set()
        for ws in list(self._system_connections):
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)
        if dead:
            async with self._lock:
                self._system_connections -= dead

    async def broadcast_all(self, data: dict) -> None:
        await self.broadcast_system(data)
        for portfolio_id in list(self._portfolio_rooms.keys()):
            await self.broadcast_portfolio(portfolio_id, data)


ws_manager = WebSocketManager()
