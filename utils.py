import os
import streamlit as st


def get_openrouter_key() -> str | None:
    env_key = os.getenv("OPENROUTER_API_KEY")
    if env_key:
        return env_key.strip()

    try:
        secret_key = st.secrets.get("OPENROUTER_API_KEY")
        return str(secret_key).strip() if secret_key else None
    except Exception:
        return None