# AI-Powered Industrial Safety Intelligence and Digital Twin Platform

## Current delivery: Phase 7 complete — integrated hackathon prototype

Phase 1 provides the implementation foundation required by later simulation, agent, digital-twin, emergency, and RAG phases.

### Implemented

- Modular FastAPI application
- Async SQLAlchemy database layer
- SQLite development database with PostgreSQL-compatible models
- 24 industrial domain entities, including plants, zones, equipment, sensors, workers, permits, incidents, agent decisions, RAG documents, notifications, and audit logs
- JWT login and seven seeded RBAC roles
- Protected plant, zone, equipment, sensor, worker, and permit APIs
- Authenticated plant WebSocket endpoint
- Standardized event envelope for all required event types
- Request IDs, structured logging, CORS, validation, and error handling
- Deterministic seed data: 1 plant, 10 zones, 25 equipment items, 60 sensors, 30 workers, 10 permits, and 3 shifts
- Docker configuration and environment templates
- Health, authentication, protected API, and WebSocket tests

## Run Phase 1 locally

```bash
cd backend
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Install and run:

```bash
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Open API documentation at `http://localhost:8000/docs`.

## Demo accounts

| Role | Username | Password |
|---|---|---|
| Plant Administrator | `admin` | `admin123` |
| Control Room Operator | `operator` | `operator123` |
| Safety Officer | `safety` | `safety123` |
| Maintenance Engineer | `maintenance` | `maintenance123` |
| Emergency Commander | `commander` | `commander123` |
| Auditor | `auditor` | `auditor123` |
| Viewer | `viewer` | `viewer123` |

## Run tests

```bash
cd backend
pytest -q
```

## WebSocket

Connect after login:

```text
ws://localhost:8000/ws/plant/PLANT-001?token=<JWT>
```

The socket sends an `initial_state` event and heartbeat events. Phase 3 will add live incremental simulation events.

## Phase roadmap

- Phase 1: architecture and backend foundation — complete
- Phase 2: correlated real-time simulation engine and scenario APIs
- Phase 3: ten-agent architecture, compound-rule engine, risk fusion, and emergency orchestrator
- Phase 4: React Three Fiber industrial digital twin
- Phase 5: emergency command centre and safety analytics dashboard
- Phase 6: grounded OpenAI RAG and document management
- Phase 7: complete tests, observability, deployment polish, and final integrated ZIP

## Phase 2 — Correlated Real-Time Simulation Engine

Phase 2 adds a deterministic, seedable plant simulation integrated with the Phase 1 FastAPI/WebSocket foundation.

### Implemented scenarios

- `normal_operation`
- `gas_hot_work`
- `confined_space`
- `boiler_pressure`
- `fire_smoke`
- `shift_handover`

### Simulation APIs

- `GET /api/simulation/state`
- `GET /api/simulation/scenarios`
- `POST /api/simulation/start`
- `POST /api/simulation/pause`
- `POST /api/simulation/reset`
- `POST /api/simulation/step`
- `POST /api/simulation/scenario/{scenario_name}`
- `POST /api/simulation/speed`
- `POST /api/simulation/mode`
- `POST /api/simulation/inject`
- `GET /api/risk/live`
- `GET /api/risk/history`
- `GET /api/agents/decisions`
- `GET /api/workers/evacuation-status`
- `POST /api/emergency/{incident_id}/action`

The WebSocket initial message includes the complete plant snapshot. Subsequent ticks broadcast incremental sensor, equipment, worker, zone-risk, compound-risk, emergency, evacuation, agent-decision, vision, permit, and timeline events.

### Deterministic manual demo

After login, start the gas/hot-work scenario:

```bash
curl -X POST http://localhost:8000/api/simulation/scenario/gas_hot_work \
  -H "Authorization: Bearer YOUR_TOKEN"
```

Increase simulation speed:

```bash
curl -X POST http://localhost:8000/api/simulation/speed \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"speed":5}'
```

## Phase 3 — Multi-Agent Intelligence and Risk Fusion

Phase 3 adds a unified typed multi-agent pipeline:

- Sensor Intelligence Agent
- Equipment Health Agent
- Permit Intelligence Agent
- Vision Intelligence Agent
- Worker Safety Agent
- Shift Intelligence Agent
- Compliance Agent
- Incident Pattern Agent
- Risk Fusion Agent
- Emergency Response Orchestrator

Each assessment stores individual scores, confidence, evidence, reasons, recommendations, weighted base score, temporal and spatial bonuses, compound-rule bonuses, mitigation credit, final severity, and the complete calculation trace.

### Phase 3 APIs

- `GET /api/agents/status`
- `GET /api/agents/decisions`
- `GET /api/agents/decisions/{assessment_id}`
- `POST /api/agents/{agent_id}/enabled/{enabled}`
- `POST /api/risk/evaluate`
- `GET /api/risk/live`
- `GET /api/risk/zones`
- `GET /api/risk/history`
- `GET /api/risk/explanation/{assessment_id}`

### Validation

Run:

```bash
cd backend
pytest -q
```

Expected Phase 3 checkpoint: `12 passed`.


## Phase 4 — Frontend Digital Twin and Command Centre

Phase 4 adds a production-style React/TypeScript command-centre UI connected to the Phase 3 FastAPI and WebSocket services.

Included views:

- Interactive SVG industrial plant digital twin with ten zones
- Live sensors, equipment, workers, CCTV markers, gas clouds, smoke, pipeline flow, and evacuation routes
- Scenario, speed, pause, step, reset, and automatic-response controls
- Object inspector and explainable risk-fusion panel
- Real-time incident timeline
- Safety Intelligence Dashboard with live charts and tables
- Agent Operations Centre with agent controls and fusion trace
- Emergency Command Centre with approvals, actions, evacuation progress, and worker accounting
- Authenticated WebSocket reconnection and incremental event-state reducer

### Frontend validation

```bash
cd frontend
npm install
npm run build
```

### Run full stack

Terminal 1:

```bash
cd backend
uvicorn app.main:app --reload
```

Terminal 2:

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173`.

## Phase 5 — Evidence-grounded Safety RAG

Phase 5 adds a complete hackathon RAG vertical slice:

- PDF, DOCX, TXT, Markdown, and CSV upload
- Text extraction, cleaning, overlap-aware chunking, metadata and page preservation
- OpenAI embeddings when `OPENAI_API_KEY` is configured
- Deterministic local embeddings when no API key is available
- SQL-backed vector storage for the hackathon deployment
- Grounded retrieval using document chunks plus compact live plant state
- Separate live facts, retrieved evidence, AI interpretation, immediate actions, prevention actions, limitations, and sources
- Source metadata with document, page, section, chunk ID, relevance, and verification status
- Role-restricted upload, index, and delete operations
- Built-in demonstration procedures clearly labelled as non-regulatory
- Safety Assistant frontend integrated into the command-centre navigation

RAG endpoints:

```text
POST   /api/rag/documents/upload
POST   /api/rag/index
POST   /api/rag/query
GET    /api/rag/documents
DELETE /api/rag/documents/{document_id}
```

The platform never labels built-in demo documents as verified regulatory material. When no verified source is retrieved, the response displays an explicit evidence limitation.

## Phase 6 — Operational Safety Centres

Phase 6 adds database-backed operational workflows to the command centre:

- Historical incident list, filters, details and timeline playback
- Incident acknowledgement and closure with role checks and audit entries
- Preliminary incident report export in JSON and CSV
- Permit centre with validation, expiry state and suspension controls
- Predictive-maintenance work list and completion workflow
- Worker location, PPE and evacuation/exposure view
- CCTV/vision detection history with confidence and zone context
- Compliance findings and corrective-action closure
- Seeded operational history: 5 incidents, 20 maintenance records, 18 vision detections, 10 findings, 30 worker locations and 8 alerts

### Phase 6 APIs

```text
GET  /api/incidents
GET  /api/incidents/{incident_id}
POST /api/incidents/{incident_id}/acknowledge
POST /api/incidents/{incident_id}/close
GET  /api/maintenance
POST /api/maintenance/{record_id}/complete
GET  /api/permits
POST /api/permits/{permit_id}/validate
POST /api/permits/{permit_id}/suspend
GET  /api/workers/exposure
GET  /api/vision/detections
GET  /api/compliance/findings
POST /api/compliance/findings/{finding_id}/resolve
GET  /api/reports/incident/{incident_id}?format=json|csv
GET  /api/reports/daily-risk
```

High-impact actions are role protected. The Viewer can inspect and validate but cannot suspend permits, close incidents, complete maintenance or resolve compliance findings.

## Phase 7 — Final hardening, governance, observability and deployment

Phase 7 completes the integrated hackathon delivery with:

- Optional Redis-backed live runtime state with automatic in-memory fallback
- Supervised background heartbeat worker and runtime counters
- Advanced plant analytics endpoint and Governance UI
- Role-protected audit-log viewer
- Simulated multi-channel notification records and delivery testing
- API latency, request, error, worker-cycle, dependency and Redis metrics
- PDF preliminary incident reports with timeline and simulation disclaimer
- Hardened Docker Compose with health checks, restart policies and persistent Redis/backend volumes
- Nginx SPA production frontend image
- Cross-platform-oriented setup, development and test scripts
- Phase 7 integration and authorization tests

### Phase 7 APIs

```text
GET  /api/analytics/overview
GET  /api/audit-logs
GET  /api/notifications
POST /api/notifications/test
GET  /api/observability/metrics
GET  /api/observability/health/dependencies
GET  /api/reports/incident/{incident_id}/pdf
```

### One-command Docker run

```bash
cp backend/.env.example backend/.env
docker compose up --build
```

Open the command centre at `http://localhost:5173` and API documentation at `http://localhost:8000/docs`.

### Local validation

```bash
./scripts/setup.sh
./scripts/test-all.sh
```

Verified Phase 7 checkpoint:

```text
18 backend tests passed
Frontend TypeScript and Vite production build passed
```

### Safety boundary

This repository is a simulation and decision-support prototype. It does not connect to or directly command real industrial equipment. High-impact actions remain simulated and approval-gated. Demo procedures are not regulatory standards.
