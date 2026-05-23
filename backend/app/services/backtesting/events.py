"""Event types for the event-driven backtester."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class EventType(str, Enum):
    MARKET = "MARKET"      # New bar available
    SIGNAL = "SIGNAL"      # Strategy generated a signal
    ORDER = "ORDER"        # Order placement request
    FILL = "FILL"          # Order filled


@dataclass
class MarketEvent:
    type: EventType = EventType.MARKET
    timestamp: datetime = field(default_factory=datetime.utcnow)
    symbol: str = ""
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    close: float = 0.0
    volume: int = 0


@dataclass
class SignalEvent:
    type: EventType = EventType.SIGNAL
    timestamp: datetime = field(default_factory=datetime.utcnow)
    symbol: str = ""
    direction: str = "LONG"   # LONG | SHORT | FLAT
    strength: float = 1.0
    stop_loss: float | None = None
    target_price: float | None = None


@dataclass
class OrderEvent:
    type: EventType = EventType.ORDER
    timestamp: datetime = field(default_factory=datetime.utcnow)
    symbol: str = ""
    order_type: str = "MARKET"   # MARKET | LIMIT
    side: str = "BUY"            # BUY | SELL
    quantity: float = 0.0
    price: float | None = None   # For LIMIT orders


@dataclass
class FillEvent:
    type: EventType = EventType.FILL
    timestamp: datetime = field(default_factory=datetime.utcnow)
    symbol: str = ""
    side: str = "BUY"
    quantity: float = 0.0
    fill_price: float = 0.0
    commission: float = 0.0
    slippage: float = 0.0
