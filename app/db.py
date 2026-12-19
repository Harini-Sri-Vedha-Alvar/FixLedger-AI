from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from app.config import Settings

DEMO_ASSETS = [
    ("PUMP-001", "Transfer Pump 1", "Pump Room A", "monitored"),
    ("PUMP-002", "Transfer Pump 2", "Pump Room A", "monitored"),
    ("MOTOR-003", "Conveyor Motor 3", "Line B", "monitored"),
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10].upper()}"


def connect(settings: Settings) -> sqlite3.Connection:
    settings.database_file.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.database_file, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db(settings: Settings) -> None:
    with connect(settings) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS assets (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                location TEXT,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS incidents (
                id TEXT PRIMARY KEY,
                asset_id TEXT NOT NULL,
                technician TEXT NOT NULL,
                symptom TEXT NOT NULL,
                severity TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (asset_id) REFERENCES assets(id)
            );

            CREATE TABLE IF NOT EXISTS repairs (
                id TEXT PRIMARY KEY,
                incident_id TEXT NOT NULL,
                action TEXT NOT NULL,
                outcome TEXT NOT NULL,
                is_temporary INTEGER NOT NULL,
                performed_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (incident_id) REFERENCES incidents(id)
            );

            CREATE TABLE IF NOT EXISTS handovers (
                id TEXT PRIMARY KEY,
                asset_id TEXT NOT NULL,
                technician TEXT NOT NULL,
                question TEXT NOT NULL,
                summary TEXT NOT NULL,
                memories TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (asset_id) REFERENCES assets(id)
            );

            CREATE INDEX IF NOT EXISTS idx_incidents_asset ON incidents(asset_id);
            CREATE INDEX IF NOT EXISTS idx_repairs_incident ON repairs(incident_id);
            CREATE INDEX IF NOT EXISTS idx_handovers_asset ON handovers(asset_id);
            """
        )


def seed_assets(settings: Settings) -> None:
    with connect(settings) as connection:
        for asset_id, name, location, status in DEMO_ASSETS:
            connection.execute(
                "INSERT OR IGNORE INTO assets (id, name, location, status, created_at) VALUES (?, ?, ?, ?, ?)",
                (asset_id, name, location, status, now_iso()),
            )


def list_assets(settings: Settings) -> list[dict[str, Any]]:
    with connect(settings) as connection:
        rows = connection.execute(
            """
            SELECT a.id, a.name, a.location, a.status,
                   COUNT(i.id) AS incident_count,
                   MAX(i.occurred_at) AS last_incident_at
            FROM assets a
            LEFT JOIN incidents i ON i.asset_id = a.id
            GROUP BY a.id
            ORDER BY a.id
            """
        ).fetchall()
    return [dict(row) for row in rows]


def asset_exists(settings: Settings, asset_id: str) -> bool:
    with connect(settings) as connection:
        return connection.execute("SELECT 1 FROM assets WHERE id = ?", (asset_id,)).fetchone() is not None


def get_asset(settings: Settings, asset_id: str) -> dict[str, Any] | None:
    with connect(settings) as connection:
        asset = connection.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        if asset is None:
            return None
        incidents = connection.execute(
            "SELECT * FROM incidents WHERE asset_id = ? ORDER BY occurred_at DESC, created_at DESC",
            (asset_id,),
        ).fetchall()
        result = dict(asset)
        result["incidents"] = []
        for incident in incidents:
            repairs = connection.execute(
                "SELECT * FROM repairs WHERE incident_id = ? ORDER BY created_at DESC",
                (incident["id"],),
            ).fetchall()
            item = dict(incident)
            item["repairs"] = [dict(repair) for repair in repairs]
            result["incidents"].append(item)
        return result


def create_asset(settings: Settings, asset_id: str, name: str, location: str) -> dict[str, Any]:
    with connect(settings) as connection:
        connection.execute(
            "INSERT INTO assets (id, name, location, status, created_at) VALUES (?, ?, ?, ?, ?)",
            (asset_id, name, location, "monitored", now_iso()),
        )
    return {"id": asset_id, "name": name, "location": location, "status": "monitored"}


def create_incident(
    settings: Settings,
    asset_id: str,
    technician: str,
    symptom: str,
    severity: str,
    occurred_at: str,
) -> dict[str, Any]:
    incident_id = new_id("INC")
    created_at = now_iso()
    with connect(settings) as connection:
        connection.execute(
            """
            INSERT INTO incidents
                (id, asset_id, technician, symptom, severity, occurred_at, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (incident_id, asset_id, technician, symptom, severity, occurred_at, "open", created_at),
        )
    return {
        "id": incident_id,
        "asset_id": asset_id,
        "technician": technician,
        "symptom": symptom,
        "severity": severity,
        "occurred_at": occurred_at,
        "status": "open",
        "created_at": created_at,
    }


def get_incident(settings: Settings, incident_id: str) -> dict[str, Any] | None:
    with connect(settings) as connection:
        row = connection.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
    return dict(row) if row is not None else None


def create_repair(
    settings: Settings,
    incident_id: str,
    action: str,
    outcome: str,
    is_temporary: bool,
    performed_by: str,
) -> dict[str, Any] | None:
    repair_id = new_id("REP")
    created_at = now_iso()
    with connect(settings) as connection:
        incident = connection.execute("SELECT id FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if incident is None:
            return None
        connection.execute(
            """
            INSERT INTO repairs (id, incident_id, action, outcome, is_temporary, performed_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (repair_id, incident_id, action, outcome, int(is_temporary), performed_by, created_at),
        )
        connection.execute(
            "UPDATE incidents SET status = ? WHERE id = ?",
            ("temporary_repair" if is_temporary else "resolved", incident_id),
        )
    return {
        "id": repair_id,
        "incident_id": incident_id,
        "action": action,
        "outcome": outcome,
        "is_temporary": is_temporary,
        "performed_by": performed_by,
        "created_at": created_at,
    }


def structured_context(settings: Settings, asset_id: str) -> list[dict[str, Any]]:
    """Structured SQLite context for one asset only."""
    asset = get_asset(settings, asset_id)
    if asset is None:
        return []
    records: list[dict[str, Any]] = []
    for incident in asset["incidents"]:
        records.append(
            {
                "kind": "incident",
                "text": f"{incident['occurred_at']}: {incident['technician']} reported {incident['symptom']} "
                f"(severity {incident['severity']}, status {incident['status']}).",
            }
        )
        for repair in incident["repairs"]:
            temporary = "temporary" if repair["is_temporary"] else "permanent"
            records.append(
                {
                    "kind": "repair",
                    "text": f"{repair['created_at']}: {repair['performed_by']} performed {repair['action']} "
                    f"with {temporary} outcome: {repair['outcome']}.",
                }
            )
    return records


def save_handover(
    settings: Settings,
    asset_id: str,
    technician: str,
    question: str,
    summary: str,
    memories: list[dict[str, Any]],
) -> dict[str, Any]:
    handover_id = new_id("HO")
    created_at = now_iso()
    with connect(settings) as connection:
        connection.execute(
            """
            INSERT INTO handovers (id, asset_id, technician, question, summary, memories, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (handover_id, asset_id, technician, question, summary, json.dumps(memories), created_at),
        )
    return {
        "id": handover_id,
        "asset_id": asset_id,
        "technician": technician,
        "question": question,
        "summary": summary,
        "created_at": created_at,
    }


def list_handovers(settings: Settings, asset_id: str) -> list[dict[str, Any]]:
    with connect(settings) as connection:
        rows = connection.execute(
            "SELECT * FROM handovers WHERE asset_id = ? ORDER BY created_at DESC LIMIT 20",
            (asset_id,),
        ).fetchall()
    return [dict(row) for row in rows]
