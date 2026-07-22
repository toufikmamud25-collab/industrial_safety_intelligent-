from __future__ import annotations

import json
from typing import Any

import httpx

from app.core.config import settings


DISCLAIMER = (
    "No verified regulatory source is available for this query. "
    "The following guidance is based on the plant’s demonstration "
    "procedures and live structured data."
)


def offline_answer(
    query: str,
    live: dict[str, Any],
    evidence: list[dict[str, Any]],
) -> dict[str, Any]:
    facts: list[str] = []

    if live:
        facts = [
            (
                f"Plant risk is "
                f"{float(live.get('plant_risk_score', 0)):.1f} "
                f"({live.get('plant_severity', 'NORMAL')})."
            ),
            (
                f"Scenario: {live.get('scenario', 'normal_operation')}; "
                f"stage: {live.get('stage', 'NORMAL')}."
            ),
        ]

        active_incident = live.get("active_incident")

        if isinstance(active_incident, dict):
            facts.append(
                f"Active incident {active_incident.get('id', 'unknown')} "
                f"affects {active_incident.get('zone_id', 'an unknown zone')}."
            )

    retrieved = [
        (
            f"{item.get('document_name', 'Unknown document')}: "
            f"{str(item.get('content', ''))[:260]}"
        )
        for item in evidence[:4]
    ]

    verified = any(
        bool(item.get("verified_regulatory", False))
        for item in evidence
    )

    actions = [
        "Verify the affected zone using independent sensors and CCTV.",
        (
            "Stop or suspend conflicting work under the configured "
            "human-approval policy."
        ),
        (
            "Account for exposed workers and prepare evacuation if "
            "risk remains critical."
        ),
        (
            "Preserve sensor, permit, and vision evidence for "
            "incident review."
        ),
    ]

    limitations: list[str] = []

    if not evidence:
        limitations.append(
            "The document index contains no relevant evidence."
        )

    if not verified:
        limitations.append(DISCLAIMER)

    return {
        "live_plant_facts": facts or [
            "No live plant state was supplied."
        ],
        "retrieved_evidence": retrieved or [
            "No sufficiently relevant document evidence was retrieved."
        ],
        "ai_interpretation": (
            f"The query asks: {query}. "
            "The response is limited to retrieved documents and "
            "structured plant state."
        ),
        "immediate_actions": actions,
        "long_term_actions": [
            "Review permit compatibility rules.",
            "Inspect degraded safety-critical equipment.",
            "Update the plant procedure after the incident review.",
        ],
        "evidence_limitations": limitations,
        "confidence": round(
            min(0.92, 0.35 + (0.09 * len(evidence))),
            2,
        ),
    }


def extract_gemini_text(data: dict[str, Any]) -> str:
    candidates = data.get("candidates", [])

    if not candidates:
        prompt_feedback = data.get("promptFeedback", {})
        raise RuntimeError(
            "Gemini returned no candidates. "
            f"Prompt feedback: {prompt_feedback}"
        )

    content = candidates[0].get("content", {})
    parts = content.get("parts", [])

    text = "".join(
        str(part.get("text", ""))
        for part in parts
        if isinstance(part, dict)
    ).strip()

    if not text:
        finish_reason = candidates[0].get(
            "finishReason",
            "UNKNOWN",
        )
        raise RuntimeError(
            "Gemini returned an empty response. "
            f"Finish reason: {finish_reason}"
        )

    return text


async def generate(
    query: str,
    live: dict[str, Any],
    evidence: list[dict[str, Any]],
) -> dict[str, Any]:
    if not settings.gemini_api_key:
        return offline_answer(query, live, evidence)

    prompt = {
        "instruction": (
            "Answer only from LIVE_DATA and RETRIEVED_EVIDENCE. "
            "Never invent regulatory clauses, standards, measurements, "
            "incidents, equipment conditions, or safety procedures. "
            "Clearly state evidence limitations. "
            "Return JSON containing exactly these keys: "
            "live_plant_facts, retrieved_evidence, ai_interpretation, "
            "immediate_actions, long_term_actions, "
            "evidence_limitations, confidence."
        ),
        "query": query,
        "LIVE_DATA": live,
        "RETRIEVED_EVIDENCE": evidence,
    }

    response_schema = {
        "type": "object",
        "properties": {
            "live_plant_facts": {
                "type": "array",
                "items": {"type": "string"},
            },
            "retrieved_evidence": {
                "type": "array",
                "items": {"type": "string"},
            },
            "ai_interpretation": {
                "type": "string",
            },
            "immediate_actions": {
                "type": "array",
                "items": {"type": "string"},
            },
            "long_term_actions": {
                "type": "array",
                "items": {"type": "string"},
            },
            "evidence_limitations": {
                "type": "array",
                "items": {"type": "string"},
            },
            "confidence": {
                "type": "number",
                "minimum": 0,
                "maximum": 1,
            },
        },
        "required": [
            "live_plant_facts",
            "retrieved_evidence",
            "ai_interpretation",
            "immediate_actions",
            "long_term_actions",
            "evidence_limitations",
            "confidence",
        ],
    }

    model = settings.gemini_chat_model
    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        f"models/{model}:generateContent"
    )

    payload = {
        "systemInstruction": {
            "parts": [
                {
                    "text": (
                        "You are a grounded industrial safety assistant. "
                        "Use only the supplied live data and retrieved "
                        "evidence. Output valid JSON only."
                    )
                }
            ]
        },
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": json.dumps(
                            prompt,
                            ensure_ascii=False,
                            default=str,
                        )
                    }
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "responseSchema": response_schema,
        },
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

            response_data = response.json()
            response_text = extract_gemini_text(response_data)
            result = json.loads(response_text)

            if not isinstance(result, dict):
                raise RuntimeError(
                    "Gemini returned JSON, but it was not an object."
                )

            return result

    except (
        httpx.HTTPError,
        json.JSONDecodeError,
        KeyError,
        TypeError,
        ValueError,
        RuntimeError,
    ) as error:
        fallback = offline_answer(query, live, evidence)

        fallback["evidence_limitations"].append(
            f"Gemini generation failed; offline fallback used: "
            f"{type(error).__name__}."
        )

        return fallback