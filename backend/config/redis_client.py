from functools import lru_cache


@lru_cache(maxsize=4)
def redis_client(url):
    from redis import Redis

    return Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)
