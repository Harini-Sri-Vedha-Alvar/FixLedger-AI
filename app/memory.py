from __future__ import annotations

import re
from typing import Any

from app.config import Settings


class HindsightMemoryService:
    """Hindsight Cloud is the source of truth for cross-session maintenance memory.

    One memory bank per asset is the isolation boundary. A query for PUMP-001 can
    never be sent to a bank belonging to another asset.
    """

    def __init__(self, settings: Settings, client: Any | None = None):
        self.settings = settings
        self._client = client if client is not None else self._build_client()
        self._ensured_banks: set[str] = set()

    def _build_client(self) -> Any | None:
        if not self.settings.hindsight_configured:
            return None
        try:
            from hindsight_client import Hindsight
        except ImportError:
            return None
        return Hindsight(base_url=self.settings.hindsight_base_url, api_key=self.settings.hindsight_api_key)

    @staticmethod
    def bank_id_for(asset_id: str) -> str:
        normalized = re.sub(r"[^a-z0-9_-]+", "-", asset_id.strip().lower()).strip("-")
        return f"fixledger-asset-{normalized or 'unknown'}"

    def _ensure_bank(self, bank_id: str, asset_id: str) -> None:
        if bank_id in self._ensured_banks or self._client is None:
            return
        try:
            self._client.create_bank(
                bank_id=bank_id,
                name=f"FixLedger asset {asset_id}",
                background=(
                    "Asset-centred maintenance memory. Each bank holds only one asset's "
                    "incidents, repairs, failed attempts and unresolved issues."
                ),
            )
            self._ensured_banks.add(bank_id)
        except Exception:
            # Bank may already exist. Retain/recall will report their own status.
            self._ensured_banks.add(bank_id)

    def _unavailable(self) -> dict[str, Any]:
        return {
            "status": "unavailable",
            "detail": "HINDSIGHT_API_KEY is not set or the SDK is unavailable; no memory was stored or retrieved.",
        }

    def retain_experience(self, asset_id: str, *parts: dict[str, Any] | str) -> dict[str, Any]:
        """Store an explicit maintenance experience in this asset's Hindsight bank."""
        if self._client is None:
            return self._unavailable()

        bank_id = self.bank_id_for(asset_id)
        self._ensure_bank(bank_id, asset_id)

        lines = [f"FixLedger maintenance experience for asset {asset_id}."]
        metadata: dict[str, str] = {"asset_id": asset_id, "source": "fixledger"}
        for part in parts:
            if isinstance(part, str):
                lines.append(part)
                continue
            kind = part.get("kind", "note")
            if kind == "incident":
                lines.append(
                    f"Incident {part.get('id')}: {part.get('technician')} reported "
                    f"{part.get('symptom')} (severity {part.get('severity')}, "
                    f"occurred {part.get('occurred_at')}, status {part.get('status', 'open')})."
                )
                metadata["incident_id"] = str(part.get("id", ""))
            elif kind == "repair":
                temporary = "temporary" if part.get("is_temporary") else "permanent"
                lines.append(
                    f"Repair for incident {part.get('incident_id')}: action was {part.get('action')}; "
                    f"outcome was {part.get('outcome')}; this was a {temporary} fix; "
                    f"performed by {part.get('performed_by')}."
                )
                metadata["incident_id"] = str(part.get("incident_id", ""))
            else:
                lines.append(str(part.get("text", part)))
        content = "\n".join(line for line in lines if line)

        try:
            self._client.retain(
                bank_id=bank_id,
                content=content,
                context=f"FixLedger maintenance log for asset {asset_id}",
                metadata=metadata,
            )
            return {"status": "stored", "bank_id": bank_id}
        except Exception as exc:
            return {
                "status": "error",
                "bank_id": bank_id,
                "detail": f"Hindsight retain failed ({type(exc).__name__}); no memory was confirmed stored.",
            }

    def recall(self, asset_id: str, query: str, limit: int = 5) -> dict[str, Any]:
        """Recall experience from this asset's bank only."""
        if self._client is None:
            return {**self._unavailable(), "bank_id": self.bank_id_for(asset_id), "memories": []}

        bank_id = self.bank_id_for(asset_id)
        self._ensure_bank(bank_id, asset_id)
        try:
            result = self._client.recall(
                bank_id=bank_id,
                query=query,
                types=["experience"],
                budget="mid",
                max_tokens=4096,
            )
            memories: list[dict[str, Any]] = []
            for item in getattr(result, "results", []) or []:
                memories.append(
                    {
                        "id": getattr(item, "id", ""),
                        "text": getattr(item, "text", ""),
                        "type": getattr(item, "type", ""),
                        "mentioned_at": getattr(item, "mentioned_at", ""),
                    }
                )
                if len(memories) >= limit:
                    break
            return {"status": "stored", "bank_id": bank_id, "memories": memories}
        except Exception as exc:
            return {
                "status": "error",
                "bank_id": bank_id,
                "memories": [],
                "detail": f"Hindsight recall failed ({type(exc).__name__}); no memories were retrieved.",
            }
