"""
Cliente Qdrant e função de embedding — centralizados aqui.

Consumidores:
  - memory.py               → salva/busca resumos na collection "memoria_resumos"
  - tools/faq.py             → busca chunks do PDF na collection "faq_chunks"
  - agentes/financeiro/perfil → indexa restrições do perfil, uma por ponto, na
    collection "perfil_restricoes" (única que este código também cria, via
    `qdrant.create_collection` — as outras duas já vêm provisionadas)

O modelo de embedding é o mesmo para todos (gemini-embedding-2-preview, 768d),
então instanciamos uma vez só.
"""

from langchain_google_genai import GoogleGenerativeAIEmbeddings
from qdrant_client import QdrantClient

from app.core.config.settings import settings

qdrant = QdrantClient(url=settings.QDRANT_URL, api_key=settings.QDRANT_API_KEY.get_secret_value())

COLLECTION_MEMORIA           = "memoria_resumos"
COLLECTION_FAQ                = "faq_chunks"
COLLECTION_PERFIL_RESTRICOES = "perfil_restricoes"
EMBEDDING_DIM                = 768

_embeddings = GoogleGenerativeAIEmbeddings(
    model=settings.EMBEDDING_MODEL,
    google_api_key=settings.GEMINI_API_KEY.get_secret_value(),
)


def gerar_embedding(texto: str) -> list[float]:
    """Gera um vetor de 768 dimensões para o texto informado."""
    return _embeddings.embed_query(texto, output_dimensionality=EMBEDDING_DIM)


def gerar_embeddings_batch(textos: list[str]) -> list[list[float]]:
    """Gera embeddings para uma lista de textos, uma requisição por texto."""
    vetores = [
        _embeddings.embed_documents([texto], output_dimensionality=EMBEDDING_DIM)[0]
        for texto in textos
    ]
    if len(vetores) != len(textos):
        raise RuntimeError("quantidade de embeddings diferente da de textos")
    return vetores
