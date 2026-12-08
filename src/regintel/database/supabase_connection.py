
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from pgvector.psycopg import register_vector

load_dotenv()

DATABASE_URL = os.getenv("SUPABASE_DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("SUPABASE_DATABASE_URL not found in environment variables")

DATABASE_URL = DATABASE_URL.replace(
    "postgresql://",
    "postgresql+psycopg://",
    1
)

supabase_engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)

event.listen(
    supabase_engine,
    "connect",
    lambda connection, record: register_vector(connection)
)
