
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.entities import (
    Document,
    DocumentChunk,
    RAGQuery,
)
from app.rag.chunker import chunk_sections
from app.rag.embeddings import embedding_service
from app.rag.grounded_generator import generate
from app.rag.loaders import extract_document
from app.rag.vector_store import search_chunks


STORAGE = Path("storage/documents")


async def ingest(
    session: AsyncSession,
    path: Path,
    name: str,
    source: str = "upload",
    verified: bool = False,
) -> Document:
    """
    Create a document database record.

    This function does not generate embeddings. Call index_document()
    after ingesting the document.
    """

    if not path.exists():
        raise FileNotFoundError(
            f"Document file does not exist: {path}"
        )

    if not path.is_file():
        raise ValueError(
            f"Document path is not a file: {path}"
        )

    document = Document(
        id=f"DOC-{uuid4().hex[:10].upper()}",
        name=name,
        document_type=path.suffix.lstrip(".").upper(),
        source=source,
        verified_regulatory=verified,
        metadata_json={
            "stored_path": str(path),
            "indexed": False,
            "chunk_count": 0,
        },
    )

    session.add(document)
    await session.flush()

    return document


async def index_document(
    session: AsyncSession,
    doc: Document,
) -> int:
    """
    Extract, chunk, embed, and store a document.

    Gemini embeddings are used when GEMINI_API_KEY is configured.
    Otherwise, the local hash-based embedding fallback is used.
    """

    metadata = doc.metadata_json or {}
    stored_path = metadata.get("stored_path")

    if not stored_path:
        raise ValueError(
            f"Document {doc.id} does not contain a stored path."
        )

    path = Path(stored_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Stored document file does not exist: {path}"
        )

    sections = extract_document(path)
    chunks = chunk_sections(sections)

    if not chunks:
        doc.metadata_json = {
            **metadata,
            "indexed": False,
            "chunk_count": 0,
            "index_error": (
                "No extractable text was found in the document."
            ),
            "indexed_at": datetime.now(
                timezone.utc
            ).isoformat(),
        }

        await session.commit()
        return 0

    chunk_texts = [
        str(chunk.get("content", "")).strip()
        for chunk in chunks
    ]

    if any(not text for text in chunk_texts):
        raise ValueError(
            "One or more generated chunks contain no text."
        )

    vectors = await embedding_service.embed(
        chunk_texts
    )

    if len(vectors) != len(chunks):
        raise RuntimeError(
            "The embedding service returned a different number "
            "of vectors than document chunks."
        )

    expected_dimensions = embedding_service.dimensions

    for vector_index, vector in enumerate(vectors):
        if len(vector) != expected_dimensions:
            raise RuntimeError(
                f"Embedding {vector_index} has {len(vector)} "
                f"dimensions; expected {expected_dimensions}."
            )

    await session.execute(
        delete(DocumentChunk).where(
            DocumentChunk.document_id == doc.id
        )
    )

    for index, (chunk, vector) in enumerate(
        zip(chunks, vectors),
        start=1,
    ):
        chunk_metadata: dict[str, Any] = {
            "embedding": vector,
            "index": index,
            "embedding_dimensions": len(vector),
        }

        optional_metadata_keys = (
            "chunk_index",
            "section_index",
            "char_start",
            "char_end",
            "source_type",
        )

        for key in optional_metadata_keys:
            value = chunk.get(key)

            if value is not None:
                chunk_metadata[key] = value

        document_chunk = DocumentChunk(
            id=f"{doc.id}-C{index:04d}",
            document_id=doc.id,
            content=chunk["content"],
            page_number=chunk.get("page_number"),
            section=chunk.get("section"),
            metadata_json=chunk_metadata,
        )

        session.add(document_chunk)

    using_gemini = bool(
        settings.gemini_api_key
    )

    doc.metadata_json = {
        **metadata,
        "stored_path": str(path),
        "indexed": True,
        "chunk_count": len(chunks),
        "embedding_provider": (
            "gemini"
            if using_gemini
            else "local"
        ),
        "embedding_model": (
            settings.gemini_embedding_model
            if using_gemini
            else "local-hash-256"
        ),
        "embedding_dimensions": expected_dimensions,
        "indexed_at": datetime.now(
            timezone.utc
        ).isoformat(),
    }

    await session.commit()
    await session.refresh(doc)

    return len(chunks)


async def query(
    session: AsyncSession,
    user_id: int | None,
    text: str,
    live: dict[str, Any],
) -> dict[str, Any]:
    """
    Retrieve relevant evidence and generate a grounded answer.
    """

    cleaned_query = text.strip()

    if not cleaned_query:
        raise ValueError(
            "Query text cannot be empty."
        )

    evidence = await search_chunks(
        session=session,
        query=cleaned_query,
    )

    answer = await generate(
        query=cleaned_query,
        live=live,
        evidence=evidence,
    )

    citations = [
        {
            "chunk_id": item.get("chunk_id"),
            "document_id": item.get("document_id"),
            "document_name": item.get(
                "document_name"
            ),
            "page_number": item.get(
                "page_number"
            ),
            "section": item.get("section"),
            "relevance_score": item.get(
                "relevance_score"
            ),
            "verified_regulatory": item.get(
                "verified_regulatory",
                False,
            ),
        }
        for item in evidence
    ]

    record = RAGQuery(
        id=f"RAG-{uuid4().hex[:10].upper()}",
        user_id=user_id,
        timestamp=datetime.now(timezone.utc),
        query=cleaned_query,
        answer=str(answer),
        citations=citations,
    )

    session.add(record)
    await session.commit()
    await session.refresh(record)

    return {
        "query_id": record.id,
        **answer,
        "sources": citations,
    }

