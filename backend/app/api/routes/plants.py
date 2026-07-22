from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models import Plant, PlantZone
from app.schemas.common import ApiResponse
from app.schemas.plant import PlantOut, ZoneOut


router = APIRouter(
    prefix="/api",
    tags=["Plant"],
)


@router.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "industrial-safety-backend",
    }


@router.get(
    "/plants",
    response_model=ApiResponse[list[PlantOut]],
)
async def list_plants(
    db: AsyncSession = Depends(get_db),
):
    plants = (
        await db.scalars(
            select(Plant).order_by(Plant.id)
        )
    ).all()

    return ApiResponse(
        data=[
            PlantOut.model_validate(
                plant,
                from_attributes=True,
            )
            for plant in plants
        ]
    )


@router.get(
    "/plants/{plant_id}",
    response_model=ApiResponse[PlantOut],
)
async def get_plant(
    plant_id: str,
    db: AsyncSession = Depends(get_db),
):
    plant = await db.get(
        Plant,
        plant_id,
    )

    if plant is None:
        raise HTTPException(
            status_code=404,
            detail="Plant not found",
        )

    return ApiResponse(
        data=PlantOut.model_validate(
            plant,
            from_attributes=True,
        )
    )


@router.get(
    "/zones",
    response_model=ApiResponse[list[ZoneOut]],
)
async def list_zones(
    db: AsyncSession = Depends(get_db),
):
    zones = (
        await db.scalars(
            select(PlantZone).order_by(
                PlantZone.id
            )
        )
    ).all()

    return ApiResponse(
        data=[
            ZoneOut.model_validate(
                zone,
                from_attributes=True,
            )
            for zone in zones
        ]
    )


@router.get(
    "/zones/{zone_id}",
    response_model=ApiResponse[ZoneOut],
)
async def get_zone(
    zone_id: str,
    db: AsyncSession = Depends(get_db),
):
    zone = await db.get(
        PlantZone,
        zone_id,
    )

    if zone is None:
        raise HTTPException(
            status_code=404,
            detail="Zone not found",
        )

    return ApiResponse(
        data=ZoneOut.model_validate(
            zone,
            from_attributes=True,
        )
    )