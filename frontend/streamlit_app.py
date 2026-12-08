
import streamlit as st
import sys
from pathlib import Path

# Resolve the project root and src directory
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = PROJECT_ROOT / "src"

# Add src to Python's import path BEFORE importing regintel
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from regintel.database.supabase_connection import supabase_engine
from regintel.services.rag_pipeline import run_rag_pipeline





# Add the src directory to Python's import path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = PROJECT_ROOT / "src"

if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from regintel.services.rag_pipeline import run_rag_pipeline


st.set_page_config(
    page_title="RegIntel | RBI Regulatory Assistant",
    page_icon="🏛️",
    layout="wide"
)

st.title("🏛️ RegIntel")
st.caption("AI-powered regulatory research assistant for RBI circulars and directions.")

with st.sidebar:
    st.header("About RegIntel")
    st.write(
        "Ask questions about RBI regulations and explore "
        "the circulars used to generate each answer."
    )
    st.divider()
    st.caption("MVP Version 1.0")
    st.caption("Experimental research assistant — not compliance advice.")

st.subheader("Ask a regulatory question")

question = st.text_area(
    "Enter your question",
    placeholder="Example: What are RBI's guidelines on securitisation?",
    height=100
)

if st.button("Ask RegIntel", type="primary"):
    if not question.strip():
        st.warning("Please enter a question.")
    else:
        with st.spinner("Searching RBI regulations and generating an answer..."):
            try:
                result = run_rag_pipeline(
                question=question.strip(),
                top_k=5,
                db_engine=supabase_engine
                )

                st.subheader("Answer")
                st.markdown(result["answer"])

                st.divider()
                st.subheader("Retrieved sources")

                for i, source in enumerate(result["sources"], start=1):
                    with st.expander(
                        f"Source {i}: {source.get('circular_number') or 'Circular reference unavailable'}"
                    ):
                        st.write("**Subject:**", source.get("subject"))
                        st.write("**Date:**", source.get("circular_date"))
                        st.write("**Pages:**", source.get("source_pages"))
                        st.write("**Relevant text:**")
                        st.write(source.get("chunk_text"))

            except Exception as e:
                st.error(f"Something went wrong: {e}")
