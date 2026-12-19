from __future__ import annotations

import json
from typing import Any

from app.config import Settings

SYSTEM_PROMPT = (
    "You write technician handover notes for an asset maintenance memory app. "
    "Use only the supplied context. Do not invent facts. Do not diagnose faults, "
    "predict failures, or recommend repairs. If the context is insufficient, say so plainly. "
    "Keep the answer short and state clearly when an earlier repair was temporary."
)


class GroqSummaryService:
    """Turns retrieved, asset-scoped context into a handover note via Groq."""

    def __init__(self, settings: Settings, client: Any | None = None):
        self.settings = settings
        self._client = client if client is not None else self._build_client()

    def _build_client(self) -> Any | None:
        if not self.settings.groq_configured:
            return None
        try:
            from groq import Groq
        except ImportError:
            return None
        return Groq(api_key=self.settings.groq_api_key)

    @staticmethod
    def _fallback(asset_id: str, question: str, memories: list[dict[str, Any]], records: list[dict[str, Any]]) -> str:
        lines = [
            f"Handover for {asset_id} — Groq unavailable; showing an extractive summary of retrieved context.",
            f"Question: {question}",
        ]
        if memories:
            lines.append("Previous experience from Hindsight recall:")
            lines.extend(f"- {memory.get('text', '')}" for memory in memories)
        else:
            lines.append("No Hindsight memories were available for this asset.")
        if records:
            lines.append("Structured SQLite records for this asset:")
            lines.extend(f"- {record.get('text', '')}" for record in records)
        lines.append("This is a handover note, not a fault prediction or automatic fault analysis.")
        return "\n".join(lines)

    def summarize(
        self,
        asset_id: str,
        question: str,
        memories: list[dict[str, Any]],
        records: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if self._client is None:
            return {"text": self._fallback(asset_id, question, memories, records), "source": "fallback"}

        user_prompt = (
            f"Asset: {asset_id}\n"
            f"Technician question: {question}\n\n"
            f"Hindsight memories recalled for this asset:\n{json.dumps(memories, ensure_ascii=False)}\n\n"
            f"Structured records for this asset:\n{json.dumps(records, ensure_ascii=False)}\n"
        )
        try:
            response = self._client.chat.completions.create(
                model=self.settings.groq_model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_tokens=600,
            )
            text = response.choices[0].message.content or ""
            return {"text": text.strip(), "source": "groq"}
        except Exception as exc:
            fallback = self._fallback(asset_id, question, memories, records)
            return {
                "text": f"Groq call failed ({type(exc).__name__}). {fallback}",
                "source": "fallback",
            }
