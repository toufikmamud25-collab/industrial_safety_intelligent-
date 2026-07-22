from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.entities import Document, DocumentChunk
from app.rag.loaders import SUPPORTED
from app.rag.service import (
    STORAGE,
    index_document,
    ingest,
    query,
)
from app.schemas.common import ApiResponse
from app.simulation.engine import engine


router = APIRouter(
    prefix="/api/rag",
    tags=["RAG"],
)


DEMO_USER_ID = "demo-prototype-user"


class QueryBody(BaseModel):
    query: str = Field(
        min_length=3,
        max_length=2000,
    )
    include_live_state: bool = True


class IndexBody(BaseModel):
    document_id: str | None = None


def dto(document: Document) -> dict:
    return {
        "id": document.id,
        "name": document.name,
        "document_type": document.document_type,
        "source": document.source,
        "verified_regulatory": document.verified_regulatory,
        "metadata": document.metadata_json,
        "created_at": document.created_at,
    }


@router.post("/documents/upload")
async def upload(
    file: UploadFile = File(...),
    verified_regulatory: bool = Form(False),
    source: str = Form("upload"),
    db: AsyncSession = Depends(get_db),
):
    filename = file.filename or "document"
    suffix = Path(filename).suffix.lower()

    if suffix not in SUPPORTED:
        raise HTTPException(
            status_code=400,
            detail=f"Supported types: {sorted(SUPPORTED)}",
        )

    STORAGE.mkdir(
        parents=True,
        exist_ok=True,
    )

    safe_filename = re.sub(
        r"[^A-Za-z0-9_.-]",
        "_",
        Path(filename).name,
    )

    stored_path = (
        STORAGE
        / f"{uuid4().hex[:8]}-{safe_filename}"
    )

    content = await file.read()

    max_size = 15 * 1024 * 1024

    if len(content) > max_size:
        raise HTTPException(
            status_code=413,
            detail="File exceeds 15 MB",
        )

    stored_path.write_bytes(content)

    try:
        document = await ingest(
            session=db,
            path=stored_path,
            name=filename,
            source=source,
            verified=verified_regulatory,
        )

        await db.commit()

        return ApiResponse(
            data=dto(document),
        )

    except Exception:
        await db.rollback()

        if stored_path.is_file():
            stored_path.unlink(
                missing_ok=True,
            )

        raise


@router.post("/index")
async def index(
    body: IndexBody,
    db: AsyncSession = Depends(get_db),
):
    statement = select(Document)

    if body.document_id:
        statement = statement.where(
            Document.id == body.document_id
        )

    documents = (
        await db.scalars(statement)
    ).all()

    if not documents:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    total_chunks = 0

    for document in documents:
        total_chunks += await index_document(
            session=db,
            doc=document,
        )

    await db.commit()

    embedding_provider = (
        "gemini"
        if settings.gemini_api_key
        else "local_deterministic"
    )

    return ApiResponse(
        data={
            "documents_indexed": len(documents),
            "chunks_indexed": total_chunks,
            "embedding_provider": embedding_provider,
            "embedding_model": (
                settings.gemini_embedding_model
                if settings.gemini_api_key
                else "local_deterministic"
            ),
        }
    )


@router.post("/query")
async def ask(
    body: QueryBody,
    db: AsyncSession = Depends(get_db),
):
    live_state = (
        engine.state.snapshot()
        if body.include_live_state
        else {}
    )

    compact_state = {
        key: live_state.get(key)
        for key in (
            "plant_id",
            "scenario",
            "stage",
            "plant_risk",
            "severity",
            "active_incident_id",
            "emergency",
        )
    }

    compact_state["plant_risk_score"] = (
        compact_state.pop(
            "plant_risk",
            0,
        )
    )

    compact_state["plant_severity"] = (
        compact_state.pop(
            "severity",
            "NORMAL",
        )
    )

    incident_id = compact_state.get(
        "active_incident_id"
    )

    emergency_state = (
        compact_state.get("emergency")
        or {}
    )

    compact_state["active_incident"] = (
        {
            "id": incident_id,
            "zone_id": emergency_state.get(
                "affected_zone"
            ),
        }
        if incident_id
        else None
    )

    result = await query(
        session=db,
        user_id=DEMO_USER_ID,
        question=body.query,
        live_context=compact_state,
    )

    return ApiResponse(
        data=result,
    )


@router.get("/documents")
async def list_documents(
    db: AsyncSession = Depends(get_db),
):
    statement = select(
        Document
    ).order_by(
        Document.created_at.desc()
    )

    documents = (
        await db.scalars(statement)
    ).all()

    return ApiResponse(
        data=[
            dto(document)
            for document in documents
        ]
    )


@router.delete("/documents/{document_id}")
async def remove(
    document_id: str,
    db: AsyncSession = Depends(get_db),
):
    document = await db.get(
        Document,
        document_id,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    metadata = document.metadata_json or {}
    stored_path_value = metadata.get(
        "stored_path"
    )

    await db.execute(
        delete(DocumentChunk).where(
            DocumentChunk.document_id
            == document_id
        )
    )

    await db.delete(document)
    await db.commit()

    if stored_path_value:
        stored_path = Path(
            stored_path_value
        )

        if stored_path.is_file():
            stored_path.unlink(
                missing_ok=True,
            )

    return ApiResponse(
        data={
            "deleted": document_id,
        }
    )