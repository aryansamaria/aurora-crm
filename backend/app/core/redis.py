"""Shared async Redis client and small caching helpers."""

from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis

from app.core.config import settings

redis_client: aioredis.Redis = aioredis.from_url(
    settings.REDIS_URL, encoding="utf-8", decode_responses=True
)


async def cache_get_json(key: str) -> Any | None:
    raw = await redis_client.get(key)
    return json.loads(raw) if raw else None


async def cache_set_json(key: str, value: Any, ttl_seconds: int = 300) -> None:
    await redis_client.set(key, json.dumps(value, default=str), ex=ttl_seconds)


async def cache_delete(*keys: str) -> None:
    if keys:
        await redis_client.delete(*keys)


async def cache_delete_pattern(pattern: str) -> None:
    async for key in redis_client.scan_iter(match=pattern, count=200):
        await redis_client.delete(key)


async def ping() -> bool:
    try:
        return bool(await redis_client.ping())
    except Exception:
        return False
