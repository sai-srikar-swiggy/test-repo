"""
Kill switch – the most important safety system.
When activated, all new orders are blocked and optionally all positions are closed.
"""

import redis.asyncio as aioredis

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

KILL_SWITCH_KEY = "trading:kill_switch:{portfolio_id}"


class KillSwitch:
    def __init__(self, portfolio_id: str) -> None:
        self.portfolio_id = portfolio_id
        self._redis_url = settings.redis_url

    async def _get_redis(self) -> aioredis.Redis:
        return aioredis.from_url(self._redis_url, decode_responses=True)

    def _key(self) -> str:
        return KILL_SWITCH_KEY.format(portfolio_id=self.portfolio_id)

    async def activate(self, reason: str = "Manual activation") -> None:
        redis = await self._get_redis()
        await redis.set(self._key(), reason)
        await redis.aclose()
        logger.critical(
            "KILL SWITCH ACTIVATED",
            portfolio_id=self.portfolio_id,
            reason=reason,
        )

    async def deactivate(self) -> None:
        redis = await self._get_redis()
        await redis.delete(self._key())
        await redis.aclose()
        logger.warning("Kill switch deactivated", portfolio_id=self.portfolio_id)

    async def is_active(self) -> bool:
        redis = await self._get_redis()
        value = await redis.get(self._key())
        await redis.aclose()
        return value is not None

    async def get_reason(self) -> str | None:
        redis = await self._get_redis()
        value = await redis.get(self._key())
        await redis.aclose()
        return value
