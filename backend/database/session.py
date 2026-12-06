import socket
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, Session
from backend.core.config import settings
from backend.database.models import Base

def should_fallback_to_sqlite(url: str) -> bool:
    parsed_url = make_url(url)
    if parsed_url.get_backend_name() != "postgresql":
        return False

    host = parsed_url.host
    if host not in {"localhost", "127.0.0.1", "::1"}:
        return False

    try:
        with socket.create_connection((host, parsed_url.port or 5432), timeout=0.3):
            return False
    except OSError:
        return True

# Keep the local Docker-to-SQLite fallback, but never silently route a managed
# PostgreSQL URL to a local database.
db_url = settings.DATABASE_URL
if should_fallback_to_sqlite(db_url):
    db_url = settings.SQLITE_DATABASE_URL

if db_url.startswith("sqlite"):
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
else:
    engine = create_engine(db_url, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
