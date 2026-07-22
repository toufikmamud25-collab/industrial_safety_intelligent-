from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings


logger = logging.getLogger(__name__)


try:
    import redis.asyncio as redis
except ImportError:
    redis = None


class RuntimeState:
    def __init__(self) -> None:
        self.redis: Any | None = None
        self.started_at = time.monotonic()

        self.metrics: dict[str, int] = {
            "requests": 0,
            "errors": 0,
            "notifications_processed": 0,
            "background_runs": 0,
        }

        self.latencies: deque[float] = deque(maxlen=500)
        self._tasks: list[asyncio.Task[Any]] = []
        self._stop = asyncio.Event()

    async def start(self) -> None:
        """
        Start Redis connection and background workers.
        """

        # Prevent duplicate workers during repeated startup calls.
        if any(not task.done() for task in self._tasks):
            return

        self._stop.clear()
        self.started_at = time.monotonic()

        await self._connect_redis()

        heartbeat_task = asyncio.create_task(
            self._heartbeat_worker(),
            name="runtime-heartbeat",
        )

        self._tasks = [heartbeat_task]

    async def stop(self) -> None:
        """
        Stop background workers and close Redis.
        """

        self._stop.set()

        for task in self._tasks:
            if not task.done():
                task.cancel()

        if self._tasks:
            await asyncio.gather(
                *self._tasks,
                return_exceptions=True,
            )

        self._tasks.clear()

        if self.redis is not None:
            try:
                await self.redis.aclose()
            except Exception:
                logger.exception("Failed to close Redis connection.")
            finally:
                self.redis = None

    async def _connect_redis(self) -> None:
        """
        Attempt to connect to Redis.

        The application continues without Redis when connection fails.
        """

        if redis is None or not settings.redis_url:
            self.redis = None
            return

        try:
            redis_client = redis.from_url(
                settings.redis_url,
                decode_responses=True,
            )

            await redis_client.ping()
            self.redis = redis_client

            logger.info("Redis connection established.")

        except Exception as exc:
            self.redis = None

            logger.warning(
                "Redis is unavailable; using in-memory runtime state: %s",
                exc,
            )

    async def _heartbeat_worker(self) -> None:
        """
        Periodically update the runtime heartbeat.
        """

        interval = max(
            float(settings.background_worker_interval_seconds),
            1.0,
        )

        try:
            while not self._stop.is_set():
                self.metrics["background_runs"] += 1

                await self.set_json(
                    key="runtime:heartbeat",
                    value={
                        "timestamp": datetime.now(
                            timezone.utc
                        ).isoformat(),
                        "status": "healthy",
                    },
                    ttl=max(int(interval * 4), 120),
                )

                try:
                    await asyncio.wait_for(
                        self._stop.wait(),
                        timeout=interval,
                    )

                except asyncio.TimeoutError:
                    # Normal behavior: run the next heartbeat.
                    continue

        except asyncio.CancelledError:
            # Expected when the application shuts down.
            raise

        except Exception:
            logger.exception(
                "Runtime heartbeat worker stopped unexpectedly."
            )

    async def set_json(
        self,
        key: str,
        value: Any,
        ttl: int = 300,
    ) -> None:
        if self.redis is None:
            return

        try:
            await self.redis.set(
                key,
                json.dumps(value, default=str),
                ex=ttl,
            )

        except Exception as exc:
            logger.warning(
                "Could not write key %s to Redis: %s",
                key,
                exc,
            )

    async def get_json(
        self,
        key: str,
    ) -> Any | None:
        if self.redis is None:
            return None

        try:
            raw = await self.redis.get(key)

            if not raw:
                return None

            return json.loads(raw)

        except (json.JSONDecodeError, TypeError):
            logger.warning(
                "Redis key %s contains invalid JSON.",
                key,
            )
            return None

        except Exception as exc:
            logger.warning(
                "Could not read key %s from Redis: %s",
                key,
                exc,
            )
            return None

    def record_request(
        self,
        elapsed_ms: float,
        failed: bool = False,
    ) -> None:
        self.metrics["requests"] += 1

        if failed:
            self.metrics["errors"] += 1

        self.latencies.append(max(float(elapsed_ms), 0.0))

    def snapshot(self) -> dict[str, Any]:
        values = list(self.latencies)

        average_latency = (
            round(sum(values) / len(values), 2)
            if values
            else 0.0
        )

        if values:
            sorted_values = sorted(values)
            percentile_index = min(
                len(sorted_values) - 1,
                max(0, int(len(sorted_values) * 0.95) - 1),
            )
            p95_latency = round(
                sorted_values[percentile_index],
                2,
            )
        else:
            p95_latency = 0.0

        active_background_tasks = sum(
            1
            for task in self._tasks
            if not task.done()
        )

        return {
            **self.metrics,
            "uptime_seconds": round(
                time.monotonic() - self.started_at
            ),
            "average_latency_ms": average_latency,
            "p95_latency_ms": p95_latency,
            "redis_connected": self.redis is not None,
            "active_background_tasks": active_background_tasks,
        }


runtime_state = RuntimeState()