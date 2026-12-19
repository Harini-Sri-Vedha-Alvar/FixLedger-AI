from types import SimpleNamespace

from app.config import Settings
from app.memory import HindsightMemoryService


class FakeHindsightClient:
    """Documents the exact SDK surface FixLedger relies on."""

    def __init__(self):
        self.banks = {}
        self.retain_calls = []
        self.recall_calls = []
        self.create_calls = []

    def create_bank(self, **kwargs):
        self.create_calls.append(kwargs)
        self.banks.setdefault(kwargs["bank_id"], [])
        return SimpleNamespace(bank_id=kwargs["bank_id"])

    def retain(self, **kwargs):
        self.retain_calls.append(kwargs)
        self.banks.setdefault(kwargs["bank_id"], []).append(kwargs["content"])

    def recall(self, **kwargs):
        self.recall_calls.append(kwargs)
        texts = self.banks.get(kwargs["bank_id"], [])
        return SimpleNamespace(
            results=[
                SimpleNamespace(
                    id=f"mem-{i}",
                    text=text,
                    type="experience",
                    entities=[],
                    context="",
                    mentioned_at="2026-01-01T00:00:00Z",
                )
                for i, text in enumerate(texts)
            ]
        )


def test_each_asset_has_a_different_hindsight_bank():
    assert HindsightMemoryService.bank_id_for("PUMP-001") == "fixledger-asset-pump-001"
    assert HindsightMemoryService.bank_id_for("PUMP-001") != HindsightMemoryService.bank_id_for("PUMP-002")


def test_pump001_memories_are_never_recalled_for_pump002():
    client = FakeHindsightClient()
    service = HindsightMemoryService(Settings(), client=client)

    service.retain_experience("PUMP-001", "PUMP-001 had unusual vibration. A temporary mounting adjustment was made.")
    service.retain_experience("PUMP-002", "PUMP-002 seal was replaced; unrelated asset.")

    pump001 = service.recall("PUMP-001", "What happened before?")
    pump002 = service.recall("PUMP-002", "What happened before?")

    pump001_text = " ".join(m["text"] for m in pump001["memories"])
    assert "PUMP-001 had unusual vibration. A temporary mounting adjustment was made." in pump001_text
    assert "PUMP-002 seal was replaced" not in pump001_text
    pump002_text = " ".join(m["text"] for m in pump002["memories"])
    assert "PUMP-002 seal was replaced" in pump002_text
    assert "temporary mounting adjustment" not in pump002_text
    assert all(call["bank_id"] == service.bank_id_for("PUMP-001") for call in client.recall_calls[:1])
    assert client.recall_calls[1]["bank_id"] == service.bank_id_for("PUMP-002")


def test_missing_hindsight_credentials_report_unavailable_without_invented_memories():
    service = HindsightMemoryService(Settings())  # no client and no API key

    retained = service.retain_experience("PUMP-001", "A real note")
    recalled = service.recall("PUMP-001", "What happened?")

    assert retained["status"] == "unavailable"
    assert recalled["status"] == "unavailable"
    assert recalled["memories"] == []
