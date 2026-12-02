import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Later, we will move this into config.py.
# Example:
# postgresql+psycopg://postgres:your_password@localhost:5432/lead_triage_db
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError(
        "DATABASE_URL is not set. Add it to your backend/.env file."
    )

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db() -> Generator[Session, None, None]:
    """
    Provides one database session per API request.
    FastAPI closes it automatically after the request completes.
    """
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()