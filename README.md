# FixLedger AI

FixLedger AI is a working MVP for **Hack With Hyderabad 4.0**. It is an asset-centred maintenance memory app: technicians record breakdowns, temporary fixes and outcomes, then a later technician asks about the *same asset* in a new session and receives a handover based on recalled experience.

It is **not** a predictive-maintenance tool and it does **not** automatically diagnose faults. It remembers what people already reported and did.

## How memory is kept separate

Hindsight Cloud memory banks are isolated containers. FixLedger creates one deterministic bank per asset:

```
PUMP-001 -> fixledger-asset-pump-001
PUMP-002 -> fixledger-asset-pump-002
```

Every `retain` and every `recall` passes that exact `bank_id`. A query for PUMP-001 is never sent to PUMP-002's bank, so one asset's history cannot contaminate another's.

SQLite stores the structured records (assets, incidents, repairs, handovers). Hindsight stores the *experience* — the natural-language account of what happened and whether a fix was temporary. Groq turns the retrieved, asset-scoped context into a short handover note.

## Verified external APIs

The SDK methods used here were checked against official documentation:

- Hindsight Cloud: [Getting Started](https://docs.hindsight.vectorize.io/cloud/getting-started), [Python SDK Guide](https://docs.hindsight.vectorize.io/cloud/python-sdk), [Retain](https://docs.hindsight.vectorize.io/cloud/retain), [Recall](https://docs.hindsight.vectorize.io/cloud/recall), [API reference](https://docs.hindsight.vectorize.io/api-reference/hindsight-cloud-api).
  - `Hindsight(base_url=..., api_key=...)`
  - `create_bank(bank_id=..., name=..., background=...)`
  - `retain(bank_id=..., content=..., context=..., metadata=...)`
  - `recall(bank_id=..., query=..., types=[...], budget=..., max_tokens=...)`
- Groq: [Quickstart](https://console.groq.com/docs/quickstart), [Models](https://console.groq.com/docs/models).
  - `Groq(api_key=...).chat.completions.create(model=..., messages=[...], temperature=..., max_tokens=...)`

The default `GROQ_MODEL` in `.env.example` is `openai/gpt-oss-20b` (confirmed available during live testing for the configured Groq account). Groq model availability/rate limits depend on the account; change `GROQ_MODEL` in `.env` if needed. The code fallback default (when `GROQ_MODEL` is unset) is `llama-3.3-70b-versatile` from the Groq quickstart.

## Requirements

- Python 3.11+
- A Hindsight Cloud account and API key (`https://ui.hindsight.ai` → **Connect** → **Create API Key**)
- A Groq API key (`https://console.groq.com/keys`) — optional for the app to run, required for generated handover notes

## Setup

```bash
# 1. Install dependencies
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt

# 2. Create configuration
copy .env.example .env
# macOS / Linux: cp .env.example .env

# 3. Edit .env with real keys
# HINDSIGHT_API_KEY=hsk_...
# GROQ_API_KEY=gsk_...

# 4. Run the app
python -m uvicorn app.main:app --reload
# or: python -m app.main
```

Open <http://localhost:8000>. The header shows whether Hindsight and Groq are configured. The app starts with demo assets `PUMP-001`, `PUMP-002` and `MOTOR-003`.

No key is ever hardcoded. If `.env` is absent, the app still runs with SQLite and clearly reports the missing services.

## Demo: two technicians, one asset

1. Select **PUMP-001**.
2. **Register incident** — Technician A: “unusual vibration”.
3. **Record repair** — action: “mounting adjustment”; outcome: “reduced vibration but temporary”; keep **This was a temporary fix** checked.
4. The incident and repair are retained in the `fixledger-asset-pump-001` Hindsight bank.
5. Open **Ask / handover**. Technician B asks “What should I know about PUMP-001?” in a new session.
6. The app recalls only PUMP-001's memories and produces a handover noting the earlier repair was temporary.
7. Select **PUMP-002** and ask the same question. No PUMP-001 memory appears.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Service configuration and scope note |
| GET | `/api/assets` | Asset dashboard |
| POST | `/api/assets` | Add an asset |
| GET | `/api/assets/{id}` | Asset with incidents and repairs |
| POST | `/api/assets/{id}/incidents` | Register incident and retain experience |
| POST | `/api/incidents/{id}/repair` | Record repair/outcome and retain experience |
| GET | `/api/assets/{id}/history?query=...` | SQLite records plus asset-scoped Hindsight recall |
| POST | `/api/assets/{id}/ask` | Separate-session handover with recall and Groq summary |
| GET | `/api/assets/{id}/handovers` | Previous handover notes |

Interactive docs are at <http://localhost:8000/docs>.

## Tests

```bash
python -m pytest -q
```

The tests use local doubles for the Hindsight and Groq clients, so they make **no network calls** and require no credentials. They cover:

- distinct bank IDs per asset and that PUMP-001 memories are never recalled for PUMP-002;
- the two-session demo through the HTTP API, including the “temporary” detail;
- explicit `unavailable` status when Hindsight credentials are absent (no invented memories);
- Groq prompt contents and the labelled extractive fallback when Groq is unavailable;
- dashboard, asset detail and health endpoints.

## Limitations and honesty notes

- **Live verification (performed with configured keys):** Hindsight `retain` returned `stored` for a per-asset bank (`fixledger-asset-...`), confirming the live retain call and asset-scoped bank naming. Hindsight `recall` returned `stored` but **0 memories** immediately after retain in a short smoke test (retried a few times). This is reported honestly: retain succeeded; immediate recall of the new item was not observed during that window. Hindsight extraction/consolidation timing can affect how quickly a newly retained item is recalled.
- **Groq live verification:** a live summary call using `GROQ_MODEL=openai/gpt-oss-20b` succeeded (`source=groq`). The default Groq quickstart model `llama-3.3-70b-versatile` was not available for the configured key (model not found), so the configured/default `.env` model is set to `openai/gpt-oss-20b`. If a Groq call fails, the app falls back to a clearly labelled extractive summary and reports it.
- Without `HINDSIGHT_API_KEY`, incidents and repairs are still written to SQLite, but no experience is retained or recalled. The UI and API report `unavailable`; they do not pretend memory exists.
- Without `GROQ_API_KEY`, handover summaries use a clearly labelled **extractive fallback** built from the supplied context. They are not LLM-generated.
- Groq model availability and rate limits depend on the account.
- This is a local demo with no authentication, no multi-user access control and no deployment hardening.
- FixLedger records history. It does not predict breakdowns, recommend maintenance, or diagnose causes.
- **Credentials safety:** API keys must stay in local `.env` (gitignored) and must never be committed or shared. Keys that were exposed in chat should be rotated/revoked.

## Project layout

```
app/
  config.py          # environment-driven settings
  db.py              # SQLite schema and queries
  memory.py          # Hindsight retain/recall with per-asset banks
  groq_service.py    # handover summary + labelled fallback
  schemas.py         # request validation
  main.py            # FastAPI routes
  static/            # HTML, CSS, JavaScript UI
tests/               # offline tests with service doubles
plan.md              # implementation plan
architecture.json    # room architecture diagram source
```
