
from __future__ import annotations

import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Document, DocumentChunk
from app.rag.embeddings import embedding_service


def cosine_similarity(
    first: list[float],
    second: list[float],
) -> float:
    if len(first) != len(second):
        return 0.0

    first_norm = math.sqrt(
        sum(value * value for value in first)
    )

    second_norm = math.sqrt(
        sum(value * value for value in second)
    )

    denominator = first_norm * second_norm

    if denominator == 0:
        return 0.0

    return sum(
        left * right
        for left, right in zip(first, second)
    ) / denominator


async def search_chunks(
    session: AsyncSession,
    query: str,
    limit: int = 6,
) -> list[dict[str, Any]]:
    cleaned_query = query.strip()

    if not cleaned_query:
        return []

    if limit <= 0:
        return []

    query_vector = await embedding_service.embed_query(
        cleaned_query
    )

    result = await session.execute(
        select(
            DocumentChunk,
            Document,
        ).join(
            Document,
            Document.id == DocumentChunk.document_id,
        )
    )

    rows = result.all()
    scored_chunks: list[dict[str, Any]] = []

    for chunk, document in rows:
        metadata = chunk.metadata_json or {}
        embedding = metadata.get("embedding")

        if not isinstance(embedding, list):
            continue

        if len(embedding) != len(query_vector):
            continue

        try:
            numeric_embedding = [
                float(value)
                for value in embedding
            ]
        except (TypeError, ValueError):
            continue

        relevance_score = cosine_similarity(
            query_vector,
            numeric_embedding,
        )

        scored_chunks.append(
            {
                "chunk_id": chunk.id,
                "document_id": document.id,
                "document_name": document.name,
                "content": chunk.content,
                "page_number": chunk.page_number,
                "section": chunk.section,
                "verified_regulatory": bool(
                    document.verified_regulatory
                ),
                "relevance_score": round(
                    relevance_score,
                    4,
                ),
            }
        )

    scored_chunks.sort(
        key=lambda item: item["relevance_score"],
        reverse=True,
    )

    return scored_chunks[:limit]

