import atexit
import os
from datetime import timedelta
from functools import lru_cache

from django.utils import timezone
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from talent_scout_agent.graph import build_graph

from .models import AdzunaSearchCache


def cache_get(key: str) -> dict | None:
    cached = AdzunaSearchCache.objects.filter(
        cache_key=key, expires_at__gt=timezone.now()
    ).first()
    return cached.response_data if cached else None


def cache_put(key: str, response: dict) -> None:
    AdzunaSearchCache.objects.update_or_create(
        cache_key=key,
        defaults={
            "response_data": response,
            "expires_at": timezone.now()
            + timedelta(seconds=int(os.getenv("ADZUNA_CACHE_TTL_SECONDS", "3600"))),
        },
    )


@lru_cache(maxsize=1)
def get_graph():
    pool = ConnectionPool(
        conninfo=os.environ["DATABASE_URL"],
        min_size=1,
        max_size=int(os.getenv("DB_POOL_MAX_SIZE", "5")),
        kwargs={"autocommit": True, "row_factory": dict_row},
    )
    atexit.register(pool.close)
    return build_graph(
        PostgresSaver(pool),
        cache_get=cache_get,
        cache_put=cache_put,
        store=PostgresStore(pool),
    )
