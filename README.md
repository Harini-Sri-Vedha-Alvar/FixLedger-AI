# FixLedger AI — Every Breakdown Has a Memory

**An AI-powered maintenance knowledge assistant built around persistent memory.**

## 1. The Problem

Maintenance teams often lose valuable knowledge when equipment incidents are recorded in scattered documents, previous repair attempts are forgotten, or technicians change shifts.

When the same issue occurs again, the next technician may have to repeat earlier troubleshooting because the equipment's maintenance history is difficult to access.

## 2. Our Solution

FixLedger AI is a proposed AI-powered maintenance assistant that gives every equipment asset a persistent, searchable maintenance history.

It records incidents, observations, repair attempts and unresolved issues. Technicians can ask questions in natural language and retrieve relevant experiences from previous maintenance sessions.

## 3. Core Features

- **Asset Memory Passport:** A consolidated maintenance history for each equipment asset.
- **Failure Memory Chain:** Connects an initial incident, attempted repair, subsequent observations and recurring problems.
- **Repeat Incident Investigator:** Retrieves relevant earlier incidents when similar symptoms are reported.
- **Technician Handover:** Helps incoming technicians understand previous work and unresolved issues.
- **Maintenance Assistant:** Allows technicians to query an asset's history using natural language.

## 4. How Hindsight Powers FixLedger

Hindsight is central to the proposed system.

1. **Retain:** Store contextual experiences from maintenance incidents and repair attempts.
2. **Recall:** Retrieve relevant experiences for the requested equipment asset.
3. **Reflect:** Connect information across previous experiences to provide a useful maintenance-history summary.

Structured records such as asset identifiers, incident dates and repair status will be maintained separately in a database. Hindsight will provide contextual memory retrieval. The language model will use the retrieved information to generate responses.

## 5. Example Scenario

Consider a fictional campus water pump identified as `PUMP-001`.

- **First incident:** A technician reports unusual vibration.
- **Repair record:** A mounting adjustment is attempted, but the issue is marked as only temporarily improved.
- **Later incident:** Another technician reports similar vibration.
- **Memory retrieval:** FixLedger retrieves the earlier incident and its temporary repair outcome.
- **Handover:** The assistant presents the previous history so the technician can review it and decide on appropriate next steps.

This is illustrative demo data, not a real equipment diagnosis.

## 6. Proposed Technology Stack

- Frontend: HTML, CSS and JavaScript
- Backend: Python and FastAPI
- Persistent contextual memory: Hindsight
- Language model: An API-supported LLM
- Structured storage: SQLite
- Version control: Git and GitHub

## 7. Proposed Architecture

Technician → Web Dashboard → FastAPI Backend

The backend coordinates:
- Structured asset and incident records in SQLite
- Contextual memory retention and retrieval through Hindsight
- Language-model responses using relevant retrieved context

The response is displayed in the maintenance assistant interface.

## 8. Expected Impact

FixLedger AI aims to reduce repeated troubleshooting, improve maintenance handovers and preserve operational knowledge across technician shifts.

It is designed for maintenance teams in settings such as campuses, hospitals, hotels, apartment buildings, warehouses and small factories.

## 9. Team Contributions

The three team members will collaborate on the application:

- Project coordination, architecture and backend integration
- Frontend dashboard and user experience
- Hindsight integration, memory workflow and AI assistant

Individual responsibilities will be updated to reflect the work actually completed.

## 10. Current Project Status

**Stage: Proposal / pre-implementation.**

The project concept and proposed architecture have been defined. Implementation, integration and testing are planned next. Features will be marked complete only after they have been implemented and verified.

## 11. References

- Hindsight documentation: https://hindsight.vectorize.io/
- Hindsight GitHub: https://github.com/vectorize-io/hindsight
- Band AI: https://www.band.ai
