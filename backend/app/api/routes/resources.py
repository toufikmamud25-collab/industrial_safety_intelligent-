from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models import Equipment, Permit, Sensor, Worker
from app.schemas.common import ApiResponse


router = APIRouter(
    prefix="/api",
    tags=["Resources"],
)


def row_dict(row):
    return {
        column.name: getattr(row, column.name)
        for column in row.__table__.columns
    }


@router.get("/equipment")
async def equipment(
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.scalars(
            select(Equipment).order_by(Equipment.id)
        )
    ).all()

    return ApiResponse(
        data=[row_dict(row) for row in rows]
    )


@router.get("/equipment/{equipment_id}")
async def equipment_detail(
    equipment_id: str,
    db: AsyncSession = Depends(get_db),
):
    row = await db.get(
        Equipment,
        equipment_id,
    )

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Equipment not found",
        )

    return ApiResponse(
        data=row_dict(row)
    )


@router.get("/sensors/live")
async def sensors(
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.scalars(
            select(Sensor).order_by(Sensor.id)
        )
    ).all()

    return ApiResponse(
        data=[row_dict(row) for row in rows]
    )


@router.get("/workers/live")
async def workers(
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.scalars(
            select(Worker).order_by(Worker.id)
        )
    ).all()

    return ApiResponse(
        data=[row_dict(row) for row in rows]
    )


@router.get("/permits/active")
async def permits(
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.scalars(
            select(Permit)
            .where(Permit.status == "active")
            .order_by(Permit.id)
        )
    ).all()

    return ApiResponse(
        data=[row_dict(row) for row in rows]
    )