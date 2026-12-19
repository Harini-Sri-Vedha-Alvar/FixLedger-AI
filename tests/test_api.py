from fastapi.testclient import TestClient

from app import main
from app.config import Settings
from app.groq_service import GroqSummaryService
from app.memory import HindsightMemoryService


class FakeHindsightClient:
    def __init__(self):
        self.banks = {}
        self.retain_calls = []
        self.recall_calls = []

    def create_bank(self, **kwargs):
        self.banks.setdefault(kwargs["bank_id"], [])
        return type("Bank", (), {"bank_id": kwargs["bank_id"]})()

    def retain(self, **kwargs):
        self.retain_calls.append(kwargs)
        self.banks.setdefault(kwargs["bank_id"], []).append(kwargs["content"])

    def recall(self, **kwargs):
        self.recall_calls.append(kwargs)
        return type(
            "RecallResult",
            (),
            {
                "results": [
                    type(
                        "Memory",
                        (),
                        {
                            "id": f"mem-{i}",
                            "text": text,
                            "type": "experience",
                            "entities": [],
                            "context": "",
                            "mentioned_at": "2026-01-01T00:00:00Z",
                        },
                    )()
                    for i, text in enumerate(self.banks.get(kwargs["bank_id"], []))
                ]
            },
        )()


def install_fakes(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "api-test.db"))
    settings = Settings()
    fake_memory_client = FakeHindsightClient()
    main.settings = settings
    main.memory = HindsightMemoryService(settings, client=fake_memory_client)
    main.groq = GroqSummaryService(settings)
    main.init_db()
    main.seed_assets()
    return fake_memory_client


def test_demo_two_sessions_without_cross_asset_contamination(temp_db, monkeypatch):
    client_fake = install_fakes(monkeypatch, temp_db.parent)
    client = TestClient(main.app)

    created = client.post(
        "/api/assets/PUMP-001/incidents",
        json={"technician": "Technician A", "symptom": "unusual vibration", "severity": "medium"},
    )
    assert created.status_code == 200, created.text
    incident_id = created.json()["incident"]["id"]

    repaired = client.post(
        f"/api/incidents/{incident_id}/repair",
        json={
            "action": "mounting adjustment",
            "outcome": "vibration reduced, but adjustment is temporary",
            "is_temporary": True,
            "performed_by": "Technician A",
        },
    )
    assert repaired.status_code == 200, repaired.text

    retained_text = " ".join(call["content"] for call in client_fake.retain_calls)
    assert "PUMP-001" in retained_text
    assert "unusual vibration" in retained_text
    assert "temporary" in retained_text.lower()

    # Separate session, different technician.
    asked = client.post(
        "/api/assets/PUMP-001/ask",
        json={"technician": "Technician B", "question": "What happened with PUMP-001 before?"},
    )
    assert asked.status_code == 200, asked.text
    body = asked.json()
    assert body["memory_status"] == "stored"
    assert any("temporary" in memory["text"].lower() for memory in body["memories"])
    assert "temporary" in body["summary"]["text"].lower()
    assert all(call["bank_id"] == "fixledger-asset-pump-001" for call in client_fake.recall_calls)

    # A different asset must not see PUMP-001's Hindsight memories.
    other = client.post(
        "/api/assets/PUMP-002/ask",
        json={"technician": "Technician C", "question": "Any prior history?"},
    )
    assert other.status_code == 200, other.text
    assert other.json()["memories"] == []
    assert "temporary" not in other.json()["summary"]["text"].lower()
    assert client_fake.recall_calls[-1]["bank_id"] == "fixledger-asset-pump-002"


def test_health_reports_service_configuration(temp_db, monkeypatch):
    install_fakes(monkeypatch, temp_db.parent)
    response = TestClient(main.app).get("/api/health")
    assert response.status_code == 200
    assert response.json()["hindsight"] == "not_configured"
    assert response.json()["groq"] == "not_configured"


def test_asset_dashboard_and_detail(temp_db, monkeypatch):
    install_fakes(monkeypatch, temp_db.parent)
    client = TestClient(main.app)

    assets = client.get("/api/assets")
    assert assets.status_code == 200
    ids = [asset["id"] for asset in assets.json()]
    assert "PUMP-001" in ids and "PUMP-002" in ids

    detail = client.get("/api/assets/PUMP-001")
    assert detail.status_code == 200
    assert detail.json()["id"] == "PUMP-001"
