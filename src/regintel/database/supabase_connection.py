
import os

import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from pgvector.psycopg import register_vector

load_dotenv()


def get_secret(key):
    # First try local environment variables
    value = os.getenv(key)

    if value:
        return value

    # Then try Streamlit Cloud secrets
    try:
        return st.secrets.get(key)
    except Exception:
        return None


DATABASE_URL = get_secret("SUPABASE_DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("SUPABASE_DATABASE_URL not found")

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

