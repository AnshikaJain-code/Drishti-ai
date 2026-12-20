# DRISHTI AI

DRISHTI AI is an enterprise-grade platform for documenting field tasks and verifying the supporting evidence collected in real operating environments. It is designed to turn structured observations, voice narratives, photographs, videos, timestamps, locations, and operator attestations into trustworthy, auditable task records.

## Purpose

Field teams often work in unreliable network conditions and produce documentation through heterogeneous tools and formats. DRISHTI AI will provide a consistent workflow that:

- Captures task context and field observations.
- Converts speech and visual evidence into structured, reviewable information.
- Links claims to supporting evidence.
- Detects missing evidence, inconsistencies, and contradictions.
- Produces traceable reports for operational and compliance review.
- Supports human review rather than replacing accountable decision-makers.

The repository is in its initial project-structure phase. Application features and model integrations should be added only after the architecture and contracts are agreed.

## Planned Architecture

```text
drishti-ai/
├── frontend/           # Field operator and reviewer user interfaces
├── backend/            # FastAPI application, domain logic, persistence, and reports
├── ai-engine/          # Speech, vision, extraction, and evaluation capabilities
├── protocol/           # Versioned schemas and evidence-validation rules
├── tests/              # Cross-component scenarios and representative edge cases
└── docs/               # Architecture, API, security, and operating documentation
```

### Backend

The backend will expose API boundaries for task management, evidence intake, workflow orchestration, validation, and reporting. Core modules are separated to keep data access, domain rules, and transport concerns independent.

- `app/api`: HTTP routes and request handling
- `app/core`: shared configuration and application infrastructure
- `app/database`: database sessions, migrations, and persistence setup
- `app/models`: persistence and domain models
- `app/schemas`: API and domain data contracts
- `app/workflow`: task lifecycle and review orchestration
- `app/evidence_graph`: relationships between claims and evidence
- `app/validation`: rules and verification services
- `app/reports`: report assembly and export

### AI Engine

AI capabilities are isolated behind replaceable interfaces so that providers and models can be evaluated, tested, and upgraded independently. The initial module boundaries are:

- `speech`: transcription and speech metadata
- `vision`: image and video analysis
- `extraction`: conversion of evidence into structured records
- `evaluation`: model, evidence, and output-quality checks

### Protocol

The protocol package defines the versioned evidence and validation contract shared across the frontend, backend, and AI engine. It should remain explicit and auditable.

## Planned Technology Stack

Technology choices are architecture targets and may be revised with documented rationale.

- **Frontend:** TypeScript with a modern component framework
- **Backend:** Python with FastAPI
- **Data:** PostgreSQL for transactional records
- **Object storage:** S3-compatible storage for evidence artifacts
- **Cache and queues:** Redis or a managed equivalent for caching and asynchronous work
- **AI services:** Modular provider integrations for speech, vision, and extraction
- **Testing:** pytest for Python and framework-native tests for frontend code
- **Deployment:** Containerized services with CI/CD and environment-specific configuration

## Repository Principles

- Evidence and decisions must remain traceable.
- Human authorization and review remain integral to sensitive workflows.
- AI outputs are proposals until validated and accepted.
- Interfaces should support offline-first field workflows where practical.
- Secrets must come from managed environment configuration, never source control.
- Protocol changes require compatibility and migration consideration.

## Backend Foundation

The backend foundation uses FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, and PostgreSQL through Psycopg. The health endpoint is available at `/health`; versioned API routes are mounted under `/api/v1`.

### Start the backend locally

1. Install Python 3.12 or newer.
2. From the repository root, create and activate a virtual environment:

   ```powershell
   py -3.12 -m venv backend\.venv
   backend\.venv\Scripts\Activate.ps1
   ```

3. Install backend dependencies and configure the local database URL:

   ```powershell
   pip install -r backend\requirements.txt
   Copy-Item backend\.env.example backend\.env
   ```

   Replace the `USER` and `PASSWORD` placeholders in `backend\.env` with credentials for a local PostgreSQL instance.

4. Start the API from the backend directory:

   ```powershell
   Set-Location backend
   uvicorn app.main:app --reload
   ```

   The API listens at `http://127.0.0.1:8000`. Interactive API documentation is available at `/docs`.

The health endpoint verifies that the application responds; PostgreSQL connectivity has not been validated by that endpoint or by the backend startup tests.
