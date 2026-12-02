from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from app.core.config.settings import settings

llm_gemini = ChatGoogleGenerativeAI(
    model=settings.LLM_SPECIALIST_MODEL,
    temperature=settings.LLM_SPECIALIST_TEMPERATURE,
    top_p=0.95,
    google_api_key=settings.GEMINI_API_KEY.get_secret_value(),
)

llm_groq = ChatGroq(
    model=settings.LLM_FALLBACK_MODEL,
    temperature=0.7,
    api_key=settings.GROQ_API_KEY.get_secret_value(),
)

llm_especialista = llm_gemini.with_fallbacks([llm_groq])

llm_rapido = ChatGroq(
    model=settings.LLM_FAST_MODEL,
    temperature=0.0,
    api_key=settings.GROQ_API_KEY.get_secret_value(),
)

llm_guardrail = ChatGroq(
    model=settings.LLM_FAST_MODEL,
    temperature=0.0,
    api_key=settings.GROQ_API_KEY.get_secret_value(),
)

specialist_llm = llm_especialista
fast_llm = llm_rapido
