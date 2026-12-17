from langchain_groq import ChatGroq

from config.settings import settings


def get_groq_llm():

    return ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key.get_secret_value(),
        temperature=settings.groq_temperature,
        max_retries=2,
        timeout=30
    )