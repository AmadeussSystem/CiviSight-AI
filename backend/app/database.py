"""
SQLAlchemy engine/session setup. Defaults to SQLite so the prototype runs
with zero external services; set DATABASE_URL to point at Postgres/MySQL
for a more production-like deployment.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.config import DATABASE_URL

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a DB session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables. Safe to call repeatedly (no-op if they exist)."""
    import app.models  # noqa: F401  (ensure models are registered on Base)
    Base.metadata.create_all(bind=engine)
