# DRISHTI AI Copilot Instructions

## Project Context

DRISHTI AI is an enterprise field-task documentation and evidence-verification platform. The system combines structured task workflows with speech, vision, extraction, and validation components. Evidence provenance, auditability, and human review are primary requirements.

This repository is a new scaffold. Do not implement broad application features unless the request explicitly asks for them.

## Architecture Boundaries

- Keep `frontend/` independently buildable and independently runnable.
- Keep `backend/` independently manageable with clear Python package boundaries.
- Keep `ai-engine/` isolated from API and database implementation details.
- Place versioned contracts and validation rules in `protocol/`.
- Do not couple API handlers directly to model-provider SDKs.
- Keep evidence provenance and confidence/uncertainty distinct from final approval decisions.
- Keep database, external storage, queue, and provider integrations behind interfaces or adapters.
- Do not make AI-generated output authoritative without an explicit validation and review state.

## Coding Standards

- Prefer Python 3.12+ syntax and quality.
- Use explicit, descriptive names and small, cohesive modules.
- Add type annotations to Python public functions and classes.
- Validate external inputs at API and protocol boundaries.
- Never log secrets, credentials, raw authorization headers, or unnecessary personal evidence.
- Keep configuration environment-based.
- Use structured exceptions and return meaningful errors.
- Keep functions side-effect aware and deterministic where practical.
- Write focused tests alongside new behavior.
- Preserve existing public contracts unless a versioned migration is included.

## Frontend Standards

- Use TypeScript and framework-native patterns.
- Keep API types aligned with backend and protocol schemas.
- Separate presentation, state management, API access, and validation concerns.
- Design field workflows for slow or unavailable networks.
- Avoid storing evidence or secrets in browser state longer than required.

## Testing Expectations

- Put backend unit tests under `backend/tests/`.
- Put cross-component scenario fixtures under the matching directories in `tests/`.
- Cover normal, noisy, blurred, missing-evidence, and contradictory scenarios.
- Test validation, provenance, and failure behavior, not only happy paths.
- Do not add model downloads or network-dependent tests by default.

## Dependency Policy

- Avoid dependencies unless they solve a concrete requirement and are already appropriate for the planned architecture.
- Prefer standard-library and existing project abstractions before adding packages.
- Do not add an application dependency for trivial utility code.
- Do not install packages or download models unless explicitly requested.
- Record the reason for any required dependency in the relevant documentation or manifest.

## Security and Data Handling

- Treat evidence as sensitive operational data.
- Use least-privilege access and explicit authorization for evidence and reports.
- Keep audit logs for access and decision changes.
- Reject or quarantine untrusted files before processing.
- Never commit environment files, credentials, database files, or generated evidence.

## Change Discipline

- Implement only the requested scope.
- Follow existing repository patterns and do not refactor unrelated code.
- Update directly related documentation when interfaces or architecture change.
- Run the smallest relevant test or validation command before completion.
