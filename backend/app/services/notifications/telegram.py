"""Telegram notification service."""

import asyncio

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class TelegramNotifier:
    def __init__(self) -> None:
        self.token = settings.telegram_bot_token
        self.chat_id = settings.telegram_chat_id
        self._bot = None

    def _get_bot(self):
        if not self.token:
            return None
        if self._bot is None:
            try:
                from telegram import Bot
                self._bot = Bot(token=self.token)
            except ImportError:
                logger.warning("python-telegram-bot not installed")
        return self._bot

    async def send(self, message: str, parse_mode: str = "Markdown") -> bool:
        if not self.token or not self.chat_id:
            logger.debug("Telegram not configured, skipping notification")
            return False

        bot = self._get_bot()
        if bot is None:
            return False

        try:
            await bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=parse_mode,
            )
            logger.info("Telegram notification sent")
            return True
        except Exception as e:
            logger.error("Telegram send failed", error=str(e))
            return False

    async def send_trade_alert(
        self,
        symbol: str,
        side: str,
        quantity: float,
        price: float,
        portfolio_name: str,
    ) -> None:
        emoji = "🟢" if side == "BUY" else "🔴"
        message = (
            f"{emoji} *Trade Alert*\n"
            f"Portfolio: `{portfolio_name}`\n"
            f"Symbol: `{symbol}`\n"
            f"Side: `{side}`\n"
            f"Qty: `{quantity}`\n"
            f"Price: `₹{price:,.2f}`\n"
            f"Value: `₹{quantity * price:,.0f}`"
        )
        await self.send(message)

    async def send_risk_alert(self, event_type: str, message: str, portfolio: str) -> None:
        text = f"⚠️ *Risk Alert*\n`{event_type}`\nPortfolio: `{portfolio}`\n\n{message}"
        await self.send(text)

    async def send_kill_switch_alert(self, portfolio: str, reason: str) -> None:
        text = f"🛑 *KILL SWITCH ACTIVATED*\nPortfolio: `{portfolio}`\nReason: {reason}"
        await self.send(text)
