from redis.asyncio import Redis

from app.core.config import get_settings

_client: Redis | None = None


def get_redis() -> Redis:
    global _client
    if _client is None:
        _client = Redis.from_url(get_settings().REDIS_URL, decode_responses=True, socket_timeout=2, socket_connect_timeout=2)
    return _client


def set_redis(client: Redis | None) -> None:
    global _client
    _client = client
