# FixLedger AI — implementation plan

## Objective and scope

Build a locally runnable MVP for Hack With Hyderabad 4.0: an asset-centred maintenance memory application where a technician's incident experience is retained in Hindsight Cloud and recalled in a later session, scoped to one asset so histories never contaminate each other. This is maintenance **memory**, not predictive maintenance or automatic fault diagnosis.

Starting state: the repository contained only `.jam-workspace.json`; no application code was present or overwritten.

## Verified external APIs

- **Hindsight Cloud** official docs: `pip install hindsight-client`; `Hindsight(base_url="https://api.hindsight.ai", api_key=...)`; `create_bank(bank_id, name, background)`; `retain(bank_id, content, context, metadata, timestamp)`; `recall(bank_id, query, types, budget, max_tokens)`. Memory banks are isolated containers. API reference confirms `POST /v1/default/banks/:bank_id/memories` and `POST /v1/default/banks/:bank_id/memories/recall`.
- **Groq** official docs: `pip install groq`; `Groq(api_key=...).chat.completions.create(messages=[...], model=...)`. Quickstart uses `llama-3.3-70b-versatile`; model availability/permissions depend on the account, so the model ID is configurable.

No Hindsight or Groq credentials are present in this environment. Live service calls cannot be verified here; absence is surfaced in the UI and API instead of being silently faked.

## Architecture

```arch
{
  "kind": "layered",
  "title": "FixLedger AI MVP",
  "layers": [
    {
      "id": "browser",
      "title": "Browser UI",
      "items": [
        { "id": "dashboard", "label": "Asset dashboard", "detail": "Asset list, status and openings" },
        { "id": "incident_form", "label": "Incident and repair form", "detail": "Technician reports symptom, action and outcome" },
        { "id": "handover_view", "label": "Handover and history view", "detail": "Separate-session ask and technician summary" }
      ]
    },
    {
      "id": "api",
      "title": "FastAPI application",
      "items": [
        { "id": "assets_api", "label": "Asset and incident routes", "detail": "REST endpoints for structured records" },
        { "id": "memory_service", "label": "Hindsight memory service", "detail": "Per-asset bank: retain incident experience, recall prior experience" },
        { "id": "groq_service", "label": "Groq summary service", "detail": "Explains handover from retrieved memories and structured records" }
      ]
    },
    {
      "id": "data",
      "title": "Persistence",
      "items": [
        { "id": "sqlite", "label": "SQLite", "detail": "Assets, incidents, repairs, handovers" },
        { "id": "hindsight_cloud", "label": "Hindsight Cloud", "detail": "One isolated memory bank per asset ID" }
      ]
    }
  ],
  "flows": [
    { "from": "dashboard", "to": "assets_api", "label": "HTTP JSON" },
    { "from": "incident_form", "to": "assets_api", "label": "HTTP JSON" },
    { "from": "handover_view", "to": "assets_api", "label": "HTTP JSON" },
    { "from": "assets_api", "to": "sqlite", "label": "SQL" },
    { "from": "assets_api", "to": "memory_service", "label": "retain / recall" },
    { "from": "memory_service", "to": "hindsight_cloud", "label": "Official SDK" },
    { "from": "assets_api", "to": "groq_service", "label": "summarize" },
    { "from": "groq_service", "to": "hindsight_cloud", "label": "none (receives recalled text)" }
  ]
}
```

## Build order

1. **Backend foundation** — FastAPI app, SQLite schema, configuration from environment, health/status endpoint, seed data. Store assets, incidents, repairs, handovers.
2. **Hindsight integration** — one deterministic memory bank per asset (`fixledger-asset-<id>`); retain an explicit experience string on every incident/repair; recall only from that bank for asks and handovers. Wrap all calls so a missing/unavailable service returns a clear status, never fabricated memory.
3. **Groq integration** — build a handover summary strictly from the requested asset's recalled memories and structured records. Fall back to a labelled extractive summary if Groq is unavailable; never claim prediction or diagnosis.
4. **Frontend** — responsive HTML/CSS/JS: dashboard, incident registration, repair/outcome recording, separate-session ask/history, handover summary, visible service status.
5. **Tests** — with repository/tests beside autonomous memory doubles: isolation across assets, retain/recall call arguments, incident + repair + later-session demo, API routes, fallback when credentials are absent.
6. **Docs** — README with setup/demo, `requirements.txt`, `.env.example`, explicit unverified/unavailable-service notes.

## Isolation rule (non-negotiable)

A bank ID is derived only from the selected asset ID. Every retain and recall passes that bank ID; no query crosses banks. Tests assert that a PUMP-001 memory is never returned for PUMP-002 and that bank IDs differ.

## Demo acceptance check

1. Technician A registers PUMP-001 unusual vibration and a temporary mounting adjustment; the experience is retained in the PUMP-001 Hindsight bank.
2. In a separate session, Technician B asks about PUMP-001; recall queries only that bank and the handover states the earlier repair was temporary.
3. A PUMP-002 query returns no PUMP-001 memory.
4. With no Hindsight/Groq credentials, the app still runs and clearly reports which service-backed features are inactive.

## Deliverables

- `app/` backend package and static frontend
- `tests/` automated tests
- `README.md`, `requirements.txt`, `.env.example`
- published room plan and architecture snapshots
