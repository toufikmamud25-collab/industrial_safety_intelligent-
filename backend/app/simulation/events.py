from __future__ import annotations
from dataclasses import dataclass,field
from typing import Any

@dataclass
class SimulationEvent:
    event_type:str; payload:dict[str,Any]; severity:str="NORMAL"; zone_id:str|None=None
    source_id:str|None=None; correlation_id:str|None=None; metadata:dict[str,Any]=field(default_factory=dict)
