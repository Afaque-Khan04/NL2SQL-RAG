"""
Bootstrap Script: Creates database tables from SQLAlchemy ORM models in db/models.py.
Run this script after creating the database in SQL Server.
"""

import sys
import logging
from pathlib import Path

# Add project root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

# pyrefly: ignore [missing-import]
from sqlalchemy import create_engine
from config import settings
from db.models import Base

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bootstrap_schema")


def init_db():
    logger.info(f"Connecting to database: {settings.SQL_SERVER_HOST}/{settings.SQL_SERVER_DB}")
    engine = create_engine(settings.database_url, echo=True)
    
    logger.info("Creating all tables from SQLAlchemy models...")
    Base.metadata.create_all(bind=engine)
    logger.info("Tables created successfully.")


if __name__ == "__main__":
    init_db()
