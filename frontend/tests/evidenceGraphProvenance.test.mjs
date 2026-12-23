import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

let viteServer
let EvidenceGraphProvenance

before(async () => {
  viteServer = await createServer({
    appType: 'custom',
    configFile: false,
    logLevel: 'error',
    optimizeDeps: { noDiscovery: true },
    plugins: [react()],
    root: fileURLToPath(new URL('..', import.meta.url)),
    server: { middlewareMode: true },
  })
  ;({ EvidenceGraphProvenance } = await viteServer.ssrLoadModule(
    '/src/components/EvidenceGraphProvenance.tsx',
  ))
})

after(async () => {
  await viteServer?.close()
})

function renderEdges(edges) {
  const evidenceGraph = {
    evidence: [],
    evidence_observation_edges: edges,
    finding_observation_edges: [],
    observations: [],
  }
  return renderToStaticMarkup(
    createElement(EvidenceGraphProvenance, {
      evidenceGraph,
      graphError: '',
    }),
  )
}

function makeEdge(id, relationshipMetadata) {
  return {
    id,
    source_evidence_id: 'evidence-1',
    target_observation_id: 'observation-1',
    relationship_type: 'supports',
    relationship_metadata: relationshipMetadata,
    created_at: '2026-12-23T00:00:00Z',
  }
}

test('renders repeated relationship records separately', () => {
  const markup = renderEdges([
    makeEdge('relationship-1', { modality: 'image' }),
    makeEdge('relationship-2', { modality: 'image' }),
  ])

  assert.equal([...markup.matchAll(/data-edge-id=/g)].length, 2)
  assert.match(markup, /Relationship record: relationship-1/)
  assert.match(markup, /Relationship record: relationship-2/)
})

test('shows valid normalized coordinates and distinguishes missing or invalid provenance', () => {
  const markup = renderEdges([
    makeEdge('valid-region', {
      modality: 'image',
      image_region: {
        x: 0.125,
        y: 0.25,
        width: 0.5,
        height: 0.625,
      },
    }),
    makeEdge('missing-region', { modality: 'image' }),
    makeEdge('invalid-region', {
      modality: 'image',
      image_region: {
        x: 0.1,
        y: 1.2,
        width: 0.2,
        height: 0.2,
      },
    }),
  ])

  assert.match(
    markup,
    /Image region \(normalized\): x 0\.1250, y 0\.2500, width 0\.5000, height 0\.6250/,
  )
  assert.match(markup, /Image-region provenance unavailable\./)
  assert.match(
    markup,
    /Image-region coordinates are invalid; they are not displayed\./,
  )
})
