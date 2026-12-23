import type {
  EvidenceGraphEdge,
  EvidenceGraphResponse,
} from '../lib/extractionApi'

type NormalizedImageRegion = {
  x: number
  y: number
  width: number
  height: number
}

type ImageRegionResult =
  | { status: 'unavailable' }
  | { status: 'invalid' }
  | { status: 'valid'; region: NormalizedImageRegion }

type EvidenceGraphProvenanceProps = {
  evidenceGraph: EvidenceGraphResponse | null
  graphError: string
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function imageRegionResult(metadata: Record<string, unknown>): ImageRegionResult {
  const rawRegion = metadata.image_region
  if (rawRegion === undefined || rawRegion === null) {
    return { status: 'unavailable' }
  }
  if (!isRecord(rawRegion)) {
    return { status: 'invalid' }
  }

  const { x, y, width, height } = rawRegion
  if (
    typeof x !== 'number' ||
    typeof y !== 'number' ||
    typeof width !== 'number' ||
    typeof height !== 'number' ||
    !Number.isFinite(x) ||
    !Number.isFinite(y) ||
    !Number.isFinite(width) ||
    !Number.isFinite(height) ||
    x < 0 ||
    x > 1 ||
    y < 0 ||
    y > 1 ||
    width <= 0 ||
    width > 1 ||
    height <= 0 ||
    height > 1 ||
    x + width > 1 ||
    y + height > 1
  ) {
    return { status: 'invalid' }
  }

  return {
    status: 'valid',
    region: { x, y, width, height },
  }
}

function imageRegionText(result: ImageRegionResult): string {
  if (result.status === 'unavailable') {
    return 'Image-region provenance unavailable.'
  }
  if (result.status === 'invalid') {
    return 'Image-region coordinates are invalid; they are not displayed.'
  }

  const { x, y, width, height } = result.region
  return `Image region (normalized): x ${x.toFixed(4)}, y ${y.toFixed(4)}, width ${width.toFixed(4)}, height ${height.toFixed(4)}`
}

function formatTimestamp(seconds: number): string {
  const safeSeconds = Math.max(0, Math.floor(seconds))
  const minutes = Math.floor(safeSeconds / 60)
  const remainder = String(safeSeconds % 60).padStart(2, '0')
  return `${minutes}:${remainder}`
}

function EvidenceGraphEdgeCard({
  edge,
  observationType,
  evidenceType,
}: {
  edge: EvidenceGraphEdge
  observationType: string
  evidenceType: string | undefined
}) {
  const region = imageRegionResult(edge.relationship_metadata)
  const showsImageRegion =
    edge.relationship_metadata.modality === 'image' ||
    evidenceType === 'image' ||
    Object.prototype.hasOwnProperty.call(
      edge.relationship_metadata,
      'image_region',
    )

  return (
    <div
      key={edge.id}
      data-edge-id={edge.id}
      className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-700"
    >
      <p>
        <span className="font-semibold">
          Evidence {edge.source_evidence_id}
        </span>
        {' → '}
        <span className="font-semibold">
          {observationType} · {edge.target_observation_id}
        </span>
        {' · '}{edge.relationship_type}
      </p>
      <p className="mt-1 break-all text-slate-500">
        Relationship record: {edge.id} · recorded{' '}
        {new Date(edge.created_at).toLocaleString()}
      </p>
      {typeof edge.relationship_metadata.supporting_excerpt === 'string' && (
        <p className="mt-1 italic">
          “{edge.relationship_metadata.supporting_excerpt}”
        </p>
      )}
      {typeof edge.relationship_metadata.audio_start_seconds === 'number' &&
        typeof edge.relationship_metadata.audio_end_seconds === 'number' && (
          <p className="mt-1">
            Audio {formatTimestamp(edge.relationship_metadata.audio_start_seconds)}–
            {formatTimestamp(edge.relationship_metadata.audio_end_seconds)}
          </p>
        )}
      {showsImageRegion && (
        <p
          className={
            region.status === 'invalid'
              ? 'mt-1 text-amber-800'
              : 'mt-1'
          }
        >
          {imageRegionText(region)}
        </p>
      )}
    </div>
  )
}

export function EvidenceGraphProvenance({
  evidenceGraph,
  graphError,
}: EvidenceGraphProvenanceProps) {
  const sortedEdges = evidenceGraph
    ? [...evidenceGraph.evidence_observation_edges].sort((a, b) => {
        const aTime = Date.parse(a.created_at)
        const bTime = Date.parse(b.created_at)

        return (
          (Number.isFinite(bTime) ? bTime : 0) -
          (Number.isFinite(aTime) ? aTime : 0)
        )
      })
    : []

  const latestEdges = sortedEdges.slice(0, 8)
  const olderEdges = sortedEdges.slice(8)

  const renderEdge = (edge: EvidenceGraphEdge) => {
    const observation = evidenceGraph?.observations.find(
      (item) => item.id === edge.target_observation_id,
    )

    const evidence = evidenceGraph?.evidence.find(
      (item) => item.id === edge.source_evidence_id,
    )

    return (
      <EvidenceGraphEdgeCard
        key={edge.id}
        edge={edge}
        observationType={observation?.observation_type ?? 'Observation'}
        evidenceType={evidence?.evidence_type}
      />
    )
  }

  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold">
          EvidenceGraph provenance
        </h3>

        {evidenceGraph && (
          <span className="text-xs text-slate-500">
            {sortedEdges.length} relationships
          </span>
        )}
      </div>

      {graphError && (
        <p role="alert" className="mt-2 text-sm text-red-700">
          {graphError}
        </p>
      )}

      {!evidenceGraph && !graphError && (
        <p role="status" className="mt-2 text-sm text-slate-500">
          Loading evidence relationships…
        </p>
      )}

      {evidenceGraph && (
        sortedEdges.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">
            No evidence-to-observation relationships were returned.
          </p>
        ) : (
          <div className="mt-3 space-y-2">
            {latestEdges.map(renderEdge)}

            {olderEdges.length > 0 && (
              <details className="rounded-md border border-slate-200">
                <summary className="cursor-pointer px-3 py-3 text-sm font-medium text-slate-700">
                  Show older history ({olderEdges.length})
                </summary>

                <div className="space-y-2 border-t border-slate-200 p-3">
                  {olderEdges.map(renderEdge)}
                </div>
              </details>
            )}
          </div>
        )
      )}

      {evidenceGraph &&
        evidenceGraph.finding_observation_edges.length > 0 && (
          <p className="mt-3 text-xs text-slate-500">
            {evidenceGraph.finding_observation_edges.length} validation finding
            relationship(s) are linked in the graph.
          </p>
        )}
    </div>
  )
}
