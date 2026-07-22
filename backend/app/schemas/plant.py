from pydantic import BaseModel


class PlantOut(BaseModel):
    id: str
    name: str
    plant_type: str
    location: str
    status: str


class ZoneOut(BaseModel):
    id: str
    plant_id: str
    name: str
    zone_type: str
    risk_score: float
    severity: str
    geometry: dict
