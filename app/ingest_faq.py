"""
Script de ingestão do FAQ no Qdrant.

Lê o PDF, faz split em chunks, gera embeddings e insere na collection
"faq_chunks" do Qdrant. Deve ser executado UMA VEZ (ou sempre que o PDF mudar):

    python -m app.ingest_faq

Ele limpa a collection antes de reinserir, então é seguro rodar várias vezes.
"""

import uuid
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client import models

from app.core.config.settings import FAQ_PDF_PATH
from app.vectorstore import qdrant, gerar_embeddings_batch, COLLECTION_FAQ, EMBEDDING_DIM

CHUNK_SIZE    = 700
CHUNK_OVERLAP = 150
BATCH_SIZE    = 50


def ingerir_faq() -> int:
    """Indexa o PDF do FAQ no Qdrant. Retorna o número de chunks inseridos."""
    print(f"[ingest] Carregando PDF: {FAQ_PDF_PATH}")
    loader = PyPDFLoader(str(FAQ_PDF_PATH))
    docs = loader.load()
    print(f"[ingest] {len(docs)} página(s) carregada(s)")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    chunks = splitter.split_documents(docs)
    print(f"[ingest] {len(chunks)} chunk(s) gerado(s)")

    if not qdrant.collection_exists(COLLECTION_FAQ):
        qdrant.create_collection(
            collection_name=COLLECTION_FAQ,
            vectors_config=models.VectorParams(size=EMBEDDING_DIM, distance=models.Distance.COSINE),
        )

    textos = [chunk.page_content for chunk in chunks]
    print(f"[ingest] Gerando {len(textos)} embedding(s)...")
    vetores = gerar_embeddings_batch(textos)

    pontos = [
        models.PointStruct(
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"faq:{indice}:{chunk.page_content}")),
            vector=vetor,
            payload={
                "page_content": chunk.page_content,
                "page_number":  chunk.metadata.get("page", 0),
                "source":       str(chunk.metadata.get("source", "")),
            },
        )
        for indice, (vetor, chunk) in enumerate(zip(vetores, chunks, strict=True))
    ]
    ids_novos = {ponto.id for ponto in pontos}

    for i in range(0, len(pontos), BATCH_SIZE):
        qdrant.upsert(collection_name=COLLECTION_FAQ, points=pontos[i : i + BATCH_SIZE])

    antigos = []
    proximo = None
    while True:
        lote, proximo = qdrant.scroll(
            collection_name=COLLECTION_FAQ, limit=256, offset=proximo, with_payload=False, with_vectors=False
        )
        antigos += [ponto.id for ponto in lote if ponto.id not in ids_novos]
        if proximo is None:
            break
    if antigos:
        qdrant.delete(collection_name=COLLECTION_FAQ, points_selector=models.PointIdsList(points=antigos))

    total = qdrant.count(collection_name=COLLECTION_FAQ, exact=True).count
    if total != len(chunks):
        raise RuntimeError(f"o Qdrant tem {total} ponto(s) e eram esperados {len(chunks)}")

    print(f"[ingest] Concluído! {len(chunks)} chunk(s) indexado(s) no Qdrant.")
    return len(chunks)


if __name__ == "__main__":
    ingerir_faq()
