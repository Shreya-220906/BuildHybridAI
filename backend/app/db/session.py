from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from app.core.config import get_settings

_url = get_settings().DATABASE_URL
_kw = {"connect_args": {"check_same_thread": False, "timeout": 30}} if _url.startswith("sqlite") else {}
engine = create_engine(_url, **_kw)

if _url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _pragmas(dbapi_conn, _):
        c = dbapi_conn.cursor()
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        c.close()

SessionLocal = sessionmaker(bind=engine, autoflush=True, expire_on_commit=False)


def init_db():
    from app.db import models  # noqa
    from app.db.base import Base
    Base.metadata.create_all(engine)
