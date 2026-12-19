from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import db
from app.config import Settings
from app.groq_service import GroqSummaryService
from app.memory import HindsightMemoryService
from app.schemas import AskRequest, AssetCreate, IncidentCreate, RepairCreate

settings = Settings()
memory = HindsightMemoryService(settings)
groq = GroqSummaryService(settings)
STATIC_DIR = Path(__file__).parent / "static"

# Thin aliases keep database setup available to tests and scripts without
# reaching into the db module.
def init_db() -> None:
    db.init_db(settings)


def seed_assets() -> None:
    db.seed_assets(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db(settings)
    db.seed_assets(settings)
    yield


app = FastAPI(title="FixLedger AI", description="Asset-centred maintenance memory", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "hindsight": "configured" if settings.hindsight_configured else "not_configured",
        "groq": "configured" if settings.groq_configured else "not_configured",
        "database": str(settings.database_file),
        "note": "FixLedger records maintenance memory; it does not predict faults or diagnose failures.",
    }


@app.get("/api/assets")
def assets() -> list[dict]:
    return db.list_assets(settings)


@app.post("/api/assets", status_code=201)
def create_asset(payload: AssetCreate) -> dict:
    try:
        return db.create_asset(settings, payload.id.strip().upper(), payload.name.strip(), payload.location.strip())
    except Exception:
        raise HTTPException(status_code=409, detail="Asset ID already exists")


def _require_asset(asset_id: str) -> None:
    if not db.asset_exists(settings, asset_id):
        raise HTTPException(status_code=404, detail=f"Asset {asset_id} not found")


@app.get("/api/assets/{asset_id}")
def asset_detail(asset_id: str) -> dict:
    _require_asset(asset_id)
    asset = db.get_asset(settings, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {asset_id} not found")
    return asset


@app.post("/api/assets/{asset_id}/incidents")
def register_incident(asset_id: str, payload: IncidentCreate) -> dict:
    _require_asset(asset_id)
    occurred_at = payload.occurred_at.strip() or db.now_iso()
    incident = db.create_incident(
        settings,
        asset_id,
        payload.technician.strip(),
        payload.symptom.strip(),
        payload.severity.strip(),
        occurred_at,
    )
    retained = memory.retain_experience(asset_id, {"kind": "incident", **incident})
    return {"incident": incident, "memory": retained}


@app.post("/api/incidents/{incident_id}/repair")
def record_repair(incident_id: str, payload: RepairCreate) -> dict:
    incident = db.get_incident(settings, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    repair = db.create_repair(
        settings,
        incident_id,
        payload.action.strip(),
        payload.outcome.strip(),
        payload.is_temporary,
        payload.performed_by.strip(),
    )
    if repair is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    retained = memory.retain_experience(
        incident["asset_id"],
        {"kind": "incident", **incident},
        {"kind": "repair", **repair},
    )
    return {
        "repair": repair,
        "incident_status": "temporary_repair" if payload.is_temporary else "resolved",
        "memory": retained,
    }


@app.get("/api/assets/{asset_id}/history")
def asset_history(asset_id: str, query: str = "previous incidents, repairs and unresolved issues") -> dict:
    _require_asset(asset_id)
    recalled = memory.recall(asset_id, query, limit=10)
    return {
        "asset_id": asset_id,
        "bank_id": recalled.get("bank_id"),
        "memory_status": recalled["status"],
        "memories": recalled.get("memories", []),
        "records": db.structured_context(settings, asset_id),
    }


@app.post("/api/assets/{asset_id}/ask")
def ask_about_asset(asset_id: str, payload: AskRequest) -> dict:
    """A separate-session handover request, scoped to exactly one asset."""
    _require_asset(asset_id)
    question = payload.question.strip()
    recalled = memory.recall(asset_id, question, limit=6)
    records = db.structured_context(settings, asset_id)
    summary = groq.summarize(asset_id, question, recalled.get("memories", []), records)
    handover = db.save_handover(
        settings,
        asset_id,
        payload.technician.strip(),
        question,
        summary["text"],
        recalled.get("memories", []),
    )
    return {
        "asset_id": asset_id,
        "technician": payload.technician.strip(),
        "question": question,
        "bank_id": recalled.get("bank_id"),
        "memory_status": recalled["status"],
        "summary": summary,
        "memories": recalled.get("memories", []),
        "records": records,
        "handover": handover,
    }


@app.get("/api/assets/{asset_id}/handovers")
def asset_handovers(asset_id: str) -> list[dict]:
    _require_asset(asset_id)
    return db.list_handovers(settings, asset_id)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=False)
