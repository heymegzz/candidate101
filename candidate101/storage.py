"""Append-only run records with deterministic IDs and separate insertion times."""
from datetime import datetime, timezone
import os
from pathlib import Path
from functools import lru_cache

from sqlalchemy import JSON, Column, DateTime, MetaData, String, Table, create_engine, select
from sqlalchemy.exc import IntegrityError

metadata = MetaData()
records = Table("runs", metadata, Column("id", String(20), primary_key=True),
                Column("created_at", DateTime(timezone=True), nullable=False),
                Column("record", JSON, nullable=False))


@lru_cache(maxsize=4)
def database(url=None):
    if not url:
        url = os.getenv("DATABASE_URL")
    if not url:
        Path(".candidate101").mkdir(exist_ok=True)
        url = "sqlite:///.candidate101/runs.sqlite3"
    if url.startswith(("postgresql://", "postgres://")):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    engine = create_engine(url, pool_pre_ping=True)
    metadata.create_all(engine)
    return engine


def save(engine, record):
    try:
        with engine.begin() as connection:
            connection.execute(records.insert().values(id=record["id"], record=record,
                               created_at=datetime.now(timezone.utc)))
    except IntegrityError:
        # Concurrent equivalent requests can produce the same content-addressed ID.
        if load(engine, record["id"]) != record:
            raise
    return record


def load(engine, key):
    with engine.connect() as connection:
        return connection.execute(select(records.c.record).where(records.c.id == key)).scalar_one_or_none()
