from typing import Annotated

import redis.asyncio as aioredis
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.config import settings

# Type alias for injected DB session
DBSession = Annotated[AsyncSession, Depends(get_db)]


async def get_redis() -> aioredis.Redis:
    client = aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        socket_keepalive=True,
    )
    try:
        yield client
    finally:
        await client.aclose()


RedisClient = Annotated[aioredis.Redis, Depends(get_redis)]
