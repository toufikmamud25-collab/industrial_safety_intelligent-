from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Document
from app.rag.service import STORAGE, index_document, ingest


DEMO_DOCUMENTS: dict[str, str] = {
    "Demo Plant Hot-Work Procedure.txt": """
DEMONSTRATION PROCEDURE — NOT A REGULATORY STANDARD

Section 1: Preconditions

A hot-work permit requires valid gas testing, effective ventilation,
an assigned fire watch, and removal or isolation of combustible material.

Section 2: Suspension

Suspend hot work when methane or combustible gas is increasing,
ventilation falls below its required condition, smoke is detected,
or workers cannot be accounted for.

Section 3: Emergency Actions

Stop ignition sources, warn the control room, evacuate the affected zone,
isolate equipment under approved authority, preserve sensor and CCTV evidence,
and account for all workers.
""".strip(),

    "Demo Confined-Space Entry Procedure.txt": """
DEMONSTRATION PROCEDURE — NOT A REGULATORY STANDARD

Entry requires:

- A valid permit
- Atmospheric testing
- Continuous oxygen and carbon-monoxide monitoring
- An assigned attendant
- Reliable communication
- A rescue plan

Low oxygen, rising carbon monoxide, loss of the attendant,
or failed communication requires immediate withdrawal
and permit suspension.
""".strip(),

    "Demo Boiler Emergency Procedure.txt": """
DEMONSTRATION PROCEDURE — NOT A REGULATORY STANDARD

Escalating pressure with rising temperature, a degraded relief valve,
or overdue maintenance requires:

- Load reduction
- Verification using independent instruments
- Notification of the control room
- Controlled isolation after approval
- Preparation for evacuation of the nearby area
""".strip(),
}


async def seed_demo_documents(
    session: AsyncSession,
) -> None:
    existing_count = await session.scalar(
        select(func.count()).select_from(Document)
    )

    if existing_count and existing_count > 0:
        return

    STORAGE.mkdir(
        parents=True,
        exist_ok=True,
    )

    for filename, content in DEMO_DOCUMENTS.items():
        file_path = STORAGE / filename

        file_path.write_text(
            content,
            encoding="utf-8",
        )

        document = await ingest(
            session=session,
            path=file_path,
            name=filename,
            source="built-in demonstration",
            verified=False,
        )

        await index_document(
            session=session,
            doc=document,
        )