# Task evidence graph

`GET /api/v1/tasks/{task_id}/evidence-graph` returns evidence, observations,
validation findings, evidence-to-observation edges, and
finding-to-observation provenance edges for one task. It uses the same bearer
authentication and task access policy as the task detail endpoint:

- Workers can retrieve graphs only for their assigned tasks.
- Experts can retrieve graphs for submitted, under-review, and completed
  tasks, regardless of task assignment. This is the current MVP access model;
  reviewer assignment and tenant scoping are not implemented.
- Administrators can retrieve any task graph.
- Missing and inaccessible tasks both return HTTP 404.

The graph includes the evidence and observation IDs, observation values and
confidence, finding type/status/details, relationship type/metadata, and
creation timestamps. `Evidence.file_path`, original filenames, local storage
references, and evidence storage metadata are not returned. Sensitive keys and
absolute or path-shaped values are filtered from arbitrary JSON metadata.

`Observation.evidence_id` is represented as a `direct_evidence_association`
edge with a deterministic UUID. If an explicit `EvidenceRelationship` already
connects the same evidence and observation, its edge and metadata are used
instead of adding a duplicate direct edge. Explicit links whose endpoints do
not both belong to the requested task are omitted.

Finding provenance is stored in the normalized
`validation_finding_observations` table. Composite foreign keys include
`task_id` on both finding and observation references, so PostgreSQL rejects
cross-task associations. The association table is available to internal
workflow code; this milestone does not add a public provenance-write endpoint.
Apply Alembic revision `b71e26c4a039` through the normal approved deployment
process before using the provenance table.
