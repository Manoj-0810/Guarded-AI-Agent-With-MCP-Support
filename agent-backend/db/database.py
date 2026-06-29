import os
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base

DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql+asyncpg://postgres:postgres@db:5432/armoriq"
)

# Async engine for async PG connectivity
engine = create_async_engine(DATABASE_URL, echo=True, future=True)

# Session factory for DB queries
SessionLocal = async_sessionmaker(
    bind=engine, 
    class_=AsyncSession, 
    expire_on_commit=False
)

Base = declarative_base()

async def get_db():
    """FastAPI DB session dependency"""
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
