from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings


@lru_cache
def get_engine() -> Engine:
    s = get_settings()
    kwargs = {} if s.database_url.startswith("sqlite") else {
        "pool_size": s.db_pool_size, "max_overflow": s.db_max_overflow, "pool_recycle": 1800}
    return create_engine(s.database_url, pool_pre_ping=True, **kwargs)


@lru_cache
def _sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Request-scoped session. The API is read-only, so we roll back instead of committing."""
    session = _sessionmaker()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
