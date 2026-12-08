import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from pgvector.psycopg import register_vector

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL not found in environment variables")

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)

event.listen(
    engine,
    "connect",
    lambda connection, record: register_vector(connection)
)
