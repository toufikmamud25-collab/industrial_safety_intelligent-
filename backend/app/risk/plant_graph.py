from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PlantConnection:
    source: str
    target: str
    connection_type: str
    propagation_factor: float
    bidirectional: bool = True
    metadata: dict[str, Any] = field(
        default_factory=dict
    )


class PlantGraph:
    """
    Represents physical and process dependencies between
    plant zones.

    The graph is used to estimate whether a local incident
    may propagate into other parts of the plant.
    """

    def __init__(self) -> None:
        self._adjacency: dict[
            str,
            list[PlantConnection],
        ] = {}

        self._build_default_graph()

    def _add_directed_connection(
        self,
        source: str,
        target: str,
        connection_type: str,
        propagation_factor: float,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        connection = PlantConnection(
            source=source,
            target=target,
            connection_type=connection_type,
            propagation_factor=max(
                0.0,
                min(1.0, propagation_factor),
            ),
            bidirectional=False,
            metadata=metadata or {},
        )

        self._adjacency.setdefault(
            source,
            [],
        ).append(connection)

        self._adjacency.setdefault(
            target,
            [],
        )

    def add_connection(
        self,
        source: str,
        target: str,
        connection_type: str,
        propagation_factor: float,
        bidirectional: bool = True,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._add_directed_connection(
            source=source,
            target=target,
            connection_type=connection_type,
            propagation_factor=propagation_factor,
            metadata=metadata,
        )

        if bidirectional:
            self._add_directed_connection(
                source=target,
                target=source,
                connection_type=connection_type,
                propagation_factor=propagation_factor,
                metadata=metadata,
            )

    def _build_default_graph(self) -> None:
        """
        Prototype plant topology.

        Modify these relationships later according to the
        actual plant layout.
        """

        self.add_connection(
            source="COKE-01",
            target="GAS-01",
            connection_type="gas_pipeline",
            propagation_factor=0.92,
        )

        self.add_connection(
            source="COKE-01",
            target="BF-01",
            connection_type="material_flow",
            propagation_factor=0.78,
        )

        self.add_connection(
            source="GAS-01",
            target="BF-01",
            connection_type="gas_supply",
            propagation_factor=0.90,
        )

        self.add_connection(
            source="BF-01",
            target="BOILER-01",
            connection_type="shared_steam_system",
            propagation_factor=0.67,
        )

        self.add_connection(
            source="BOILER-01",
            target="COMP-01",
            connection_type="shared_power_and_pressure",
            propagation_factor=0.63,
        )

        self.add_connection(
            source="COMP-01",
            target="VESSEL-01",
            connection_type="compressed_gas_line",
            propagation_factor=0.74,
        )

        self.add_connection(
            source="GAS-01",
            target="TANK-01",
            connection_type="storage_pipeline",
            propagation_factor=0.86,
        )

        self.add_connection(
            source="TANK-01",
            target="VESSEL-01",
            connection_type="chemical_transfer",
            propagation_factor=0.72,
        )

        self.add_connection(
            source="COKE-01",
            target="BOILER-01",
            connection_type="shared_ventilation",
            propagation_factor=0.52,
        )

    def neighbors(
        self,
        zone_id: str,
    ) -> list[PlantConnection]:
        return self._adjacency.get(
            zone_id,
            [],
        )

    def all_zones(self) -> list[str]:
        return list(self._adjacency.keys())

    def shortest_path(
        self,
        source: str,
        target: str,
    ) -> list[str]:
        if source == target:
            return [source]

        queue = deque(
            [
                (
                    source,
                    [source],
                )
            ]
        )

        visited = {source}

        while queue:
            current, path = queue.popleft()

            for connection in self.neighbors(
                current
            ):
                next_zone = connection.target

                if next_zone in visited:
                    continue

                next_path = [
                    *path,
                    next_zone,
                ]

                if next_zone == target:
                    return next_path

                visited.add(next_zone)

                queue.append(
                    (
                        next_zone,
                        next_path,
                    )
                )

        return []

    def propagation_paths(
        self,
        source: str,
        max_depth: int = 4,
        minimum_probability: float = 0.08,
    ) -> list[dict[str, Any]]:
        """
        Returns possible incident propagation paths from
        one source zone.
        """

        results: list[dict[str, Any]] = []

        queue = deque(
            [
                {
                    "zone": source,
                    "path": [source],
                    "probability": 1.0,
                    "connections": [],
                    "depth": 0,
                }
            ]
        )

        while queue:
            item = queue.popleft()

            if item["depth"] >= max_depth:
                continue

            current_zone = item["zone"]

            for connection in self.neighbors(
                current_zone
            ):
                if connection.target in item["path"]:
                    continue

                probability = (
                    item["probability"]
                    * connection.propagation_factor
                )

                if probability < minimum_probability:
                    continue

                new_path = [
                    *item["path"],
                    connection.target,
                ]

                new_connections = [
                    *item["connections"],
                    connection.connection_type,
                ]

                result = {
                    "source_zone": source,
                    "target_zone": connection.target,
                    "path": new_path,
                    "connection_types": new_connections,
                    "propagation_probability": round(
                        probability,
                        4,
                    ),
                }

                results.append(result)

                queue.append(
                    {
                        "zone": connection.target,
                        "path": new_path,
                        "probability": probability,
                        "connections": new_connections,
                        "depth": item["depth"] + 1,
                    }
                )

        return sorted(
            results,
            key=lambda item: item[
                "propagation_probability"
            ],
            reverse=True,
        )


plant_graph = PlantGraph()