import os

from dotenv import load_dotenv
from groq import Groq


import os
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    try:
        api_key = st.secrets.get("GROQ_API_KEY")
    except Exception:
        api_key = None

if not api_key:
    raise ValueError("GROQ_API_KEY not found")

client = Groq(api_key=api_key)


def generate_answer(question: str, context: str) -> str:

    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {
                "role": "system",
                "content": """
                You are RegIntel, an AI regulatory research assistant
                specializing in Reserve Bank of India regulations.

                Answer questions using only the provided regulatory context.

                Instructions:
                1. Do not invent regulatory requirements.
                2. If the context does not contain sufficient information,
                   clearly say so.
                3. Preserve important regulatory terminology.
                4. Provide clear and structured answers.
                5. Cite the circular number and page wherever available.
                """
            },
            {
                "role": "user",
                "content": f"""
                Regulatory Context:
                {context}

                Question:
                {question}

                Answer based on the provided context.
                """
            }
        ],
        temperature=0.1,
        max_completion_tokens=1500
    )

    return response.choices[0].message.content
