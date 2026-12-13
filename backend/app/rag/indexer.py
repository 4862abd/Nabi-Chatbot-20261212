from hashlib import sha256

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import get_chroma_settings, get_settings
from app.rag.chunker import chunk_sections
from app.rag.embeddings import embed_texts
from app.rag.pdf_parser import parse_policy_pdf


def _collection_name(session_id: str) -> str:
    return "policy_" + sha256(session_id.encode("utf-8")).hexdigest()[:24]


def index_policy_pdf(session_id: str, source_name: str, pdf: bytes) -> dict[str, object]:
    parsed = parse_policy_pdf(pdf)
    chunks = chunk_sections(parsed.sections)
    if not chunks:
        raise ValueError("PDF에서 색인할 규정 본문을 찾지 못했습니다.")
    embeddings = embed_texts([chunk.text for chunk in chunks])
    settings = get_chroma_settings()
    client = chromadb.PersistentClient(
        path=str(settings.chroma_dir),
        settings=ChromaSettings(anonymized_telemetry=False, allow_reset=False),
    )
    try:
        collection_name = _collection_name(session_id)
        try:
            client.delete_collection(collection_name)
        except Exception:
            pass
        embedding_model = get_settings().openai_embedding_mode
        collection = client.create_collection(
            collection_name,
            metadata={"hnsw:space": "cosine", "embedding_model": embedding_model},
        )
        document_id = sha256(f"{session_id}:{source_name}".encode()).hexdigest()[:32]
        collection.add(
            ids=[f"{document_id}-{chunk.chunk_index}" for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            embeddings=embeddings,
            metadatas=[{
                "source_name": source_name[:200], "title": parsed.title[:200],
                "heading": chunk.heading[:300], "chunk_index": chunk.chunk_index,
                "document_id": document_id,
                "embedding_model": embedding_model,
            } for chunk in chunks],
        )
    finally:
        client.close()
    return {"document_id": document_id, "title": parsed.title, "chunk_count": len(chunks), "page_count": parsed.page_count}
