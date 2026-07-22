from __future__ import annotations

import hashlib
import math
import re
from typing import Any

import httpx

from app.core.config import settings


class EmbeddingService:
    dimensions = 256

    def local(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions

        tokens = re.findall(
            r"[a-z0-9_%-]+",
            text.lower(),
        )

        for token in tokens:
            token_hash = int(
                hashlib.sha256(token.encode()).hexdigest()[:16],
                16,
            )

            index = token_hash % self.dimensions

            vector[index] += (
                1.0 if ((token_hash >> 8) & 1) else -1.0
            )

        norm = math.sqrt(
            sum(value * value for value in vector)
        ) or 1.0

        return [
            value / norm
            for value in vector
        ]

    async def embed(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        if not texts:
            return []

        if not settings.gemini_api_key:
            return [
                self.local(text)
                for text in texts
            ]

        model = settings.gemini_embedding_model

        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            f"models/{model}:batchEmbedContents"
        )

        payload = {
            "requests": [
                {
                    "model": f"models/{model}",
                    "content": {
                        "parts": [
                            {
                                "text": text,
                            }
                        ]
                    },
                    "taskType": "RETRIEVAL_DOCUMENT",
                    "outputDimensionality": self.dimensions,
                }
                for text in texts
            ]
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    url,
                    headers={
                        "x-goog-api-key": settings.gemini_api_key,
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )

                response.raise_for_status()

                data: dict[str, Any] = response.json()

                embeddings = data.get("embeddings", [])

                if len(embeddings) != len(texts):
                    raise RuntimeError(
                        "Gemini returned an unexpected number "
                        "of embeddings."
                    )

                results: list[list[float]] = []

                for item in embeddings:
                    values = item.get("values")

                    if not isinstance(values, list):
                        raise RuntimeError(
                            "Gemini embedding response does not "
                            "contain valid values."
                        )

                    results.append(
                        [float(value) for value in values]
                    )

                return results

        except (
            httpx.HTTPError,
            KeyError,
            TypeError,
            ValueError,
            RuntimeError,
        ):
            # Preserve hackathon functionality when Gemini fails,
            # rate-limits the request, or the free quota is exhausted.
            return [
                self.local(text)
                for text in texts
            ]

    async def embed_query(
        self,
        query: str,
    ) -> list[float]:
        if not settings.gemini_api_key:
            return self.local(query)

        model = settings.gemini_embedding_model

        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            f"models/{model}:embedContent"
        )

        payload = {
            "model": f"models/{model}",
            "content": {
                "parts": [
                    {
                        "text": query,
                    }
                ]
            },
            "taskType": "RETRIEVAL_QUERY",
            "outputDimensionality": self.dimensions,
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    url,
                    headers={
                        "x-goog-api-key": settings.gemini_api_key,
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )

                response.raise_for_status()

                data = response.json()
                values = data["embedding"]["values"]

                return [
                    float(value)
                    for value in values
                ]

        except (
            httpx.HTTPError,
            KeyError,
            TypeError,
            ValueError,
        ):
            return self.local(query)


embedding_service = EmbeddingService()