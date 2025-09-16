import os
from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from starlette.exceptions import HTTPException
from logger import logger

# Load DB URL (uses aiosqlite for async)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./test.db")
logger.info(f"Connecting to async database: {DATABASE_URL}")

# Create async engine
engine = create_async_engine(DATABASE_URL, echo=False)

# Async session factory (using sessionmaker for async)
AsyncSessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False
)

# Declarative base for models
Base = declarative_base()


# Async DB session context manager
async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except HTTPException as e:
            logger.warning(f"Handled HTTP error during DB session: {e.detail}")
            raise
        except Exception as e:
            logger.error("Unexpected error during DB session", exc_info=True)
            raise
        finally:
            logger.info("Async DB session ended")
