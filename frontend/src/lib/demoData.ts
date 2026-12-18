import type { Evidence, FieldTask } from '../types/domain'

export const demoTasks: FieldTask[] = [
  {
    id: 'DT-2026-001',
    title: 'Hydraulic pump visual inspection',
    equipmentId: 'HP-284',
    location: 'North Plant - Bay 4',
    workerName: 'R. Patel',
    description:
      'Document visible condition, fittings, and any observations from the scheduled field inspection.',
    priority: 'High',
    status: 'Ready for Review',
    createdAt: '2026-12-18T08:30:00.000Z',
    submittedAt: '2026-12-18T11:15:00.000Z',
    checklist: [
      { id: 'demo-equipment-id', label: 'Equipment identification photograph', complete: true, configurable: true },
      { id: 'demo-condition', label: 'Visible condition photograph', complete: true, configurable: true },
      { id: 'demo-worker-note', label: 'Worker observation note', complete: false, configurable: true },
      { id: 'demo-location', label: 'Location and timestamp record', complete: true, configurable: true },
    ],
    activity: [
      { id: 'a1', timestamp: '2026-12-18T08:30:00.000Z', title: 'Task created', detail: 'Demo task created for the field operations workspace.' },
      { id: 'a2', timestamp: '2026-12-18T09:05:00.000Z', title: 'Evidence captured', detail: 'Equipment identification and condition photographs added.' },
      { id: 'a3', timestamp: '2026-12-18T11:15:00.000Z', title: 'Submitted for review', detail: 'Task moved to the expert review queue.' },
    ],
    reviewDecision: 'Pending',
  },
  {
    id: 'DT-2026-002',
    title: 'Emergency exit signage review',
    equipmentId: 'EXIT-W2',
    location: 'West Campus - Level 2',
    workerName: 'M. Singh',
    description:
      'Record the field condition of emergency exit signage and any nearby obstructions.',
    priority: 'Medium',
    status: 'Incomplete',
    createdAt: '2026-12-17T13:20:00.000Z',
    checklist: [
      { id: 'demo-signage', label: 'Signage photograph', complete: true, configurable: true },
      { id: 'demo-obstruction', label: 'Obstruction/clearance observation', complete: false, configurable: true },
      { id: 'demo-location', label: 'Location and timestamp record', complete: true, configurable: true },
    ],
    activity: [
      { id: 'a4', timestamp: '2026-12-17T13:20:00.000Z', title: 'Task created', detail: 'Illustrative demo task created.' },
      { id: 'a5', timestamp: '2026-12-17T15:10:00.000Z', title: 'Evidence added', detail: 'Signage image attached for manual review.' },
    ],
  },
]

export const demoEvidence: Evidence[] = [
  {
    id: 'EV-2026-001',
    taskId: 'DT-2026-001',
    type: 'Photograph',
    source: 'Field camera (demo)',
    capturedAt: '2026-12-18T09:05:00.000Z',
    description: 'Equipment identification plate and surrounding assembly.',
    verification: 'Pending',
    checklistItemIds: ['demo-equipment-id', 'demo-location'],
  },
  {
    id: 'EV-2026-002',
    taskId: 'DT-2026-001',
    type: 'Photograph',
    source: 'Worker mobile device (demo)',
    capturedAt: '2026-12-18T10:12:00.000Z',
    description: 'Wide view recorded during the scheduled field inspection.',
    verification: 'Contradictory',
    conflictNote: 'Illustrative only: the observed location label differs from the task location.',
    checklistItemIds: ['demo-condition'],
  },
  {
    id: 'EV-2026-003',
    taskId: 'DT-2026-002',
    type: 'Photograph',
    source: 'Field camera (demo)',
    capturedAt: '2026-12-17T14:40:00.000Z',
    description: 'Emergency exit signage and nearby corridor.',
    verification: 'Pending',
  },
]
