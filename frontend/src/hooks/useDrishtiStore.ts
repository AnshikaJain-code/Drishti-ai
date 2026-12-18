import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { createElement } from 'react'
import { demoEvidence, demoTasks } from '../lib/demoData'
import type { Evidence, FieldTask, Priority, TaskStatus } from '../types/domain'

type NewTaskInput = {
  title: string
  equipmentId: string
  location: string
  workerName: string
  description: string
  priority: Priority
}

type Store = {
  tasks: FieldTask[]
  evidence: Evidence[]
  createTask: (input: NewTaskInput) => FieldTask
  updateTaskStatus: (taskId: string, status: TaskStatus) => void
  addEvidence: (evidence: Omit<Evidence, 'id' | 'capturedAt'>) => Evidence
  updateEvidenceVerification: (evidenceId: string, verification: Evidence['verification']) => void
  updateReview: (
    taskId: string,
    decision: FieldTask['reviewDecision'],
    comment?: string,
  ) => void
  setChecklistCompletion: (taskId: string, checklistId: string, complete: boolean) => void
}

const STORAGE_KEY = 'drishti-demo-v1'

function loadInitialState(): { tasks: FieldTask[]; evidence: Evidence[] } {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (!saved) return { tasks: demoTasks, evidence: demoEvidence }
    const parsed = JSON.parse(saved) as Partial<{ tasks: FieldTask[]; evidence: Evidence[] }>
    return {
      tasks: Array.isArray(parsed.tasks) ? parsed.tasks : demoTasks,
      evidence: Array.isArray(parsed.evidence) ? parsed.evidence : demoEvidence,
    }
  } catch {
    return { tasks: demoTasks, evidence: demoEvidence }
  }
}

function reconcileChecklist(task: FieldTask, evidence: Evidence[]): FieldTask {
  const taskEvidence = evidence.filter((item) => item.taskId === task.id)
  const checklist = task.checklist.map((item) => {
    const evidenceComplete = taskEvidence.some((entry) => {
      if (entry.checklistItemIds?.includes(item.id)) return true
      if (item.id.endsWith('location-record') || item.id === 'demo-location') {
        return entry.type === 'Location'
      }
      if (item.id.includes('worker-observation') || item.id === 'demo-worker-note') {
        return entry.type === 'Worker Observation' || entry.type === 'Audio'
      }
      return false
    })
    return { ...item, complete: item.complete || evidenceComplete }
  })
  return { ...task, checklist }
}

const StoreContext = createContext<Store | null>(null)

export function DrishtiStoreProvider({ children }: { children: ReactNode }) {
  const initial = useMemo(loadInitialState, [])
  const [tasks, setTasks] = useState(
    initial.tasks.map((task) => reconcileChecklist(task, initial.evidence)),
  )
  const [evidence, setEvidence] = useState(initial.evidence)
  const taskSequenceRef = useRef(
    Math.max(0, ...initial.tasks.map((task) => {
      const match = /^DT-2026-(\d{3,})$/.exec(task.id)
      return match ? Number(match[1]) : 0
    })),
  )
  const evidenceSequenceRef = useRef(
    Math.max(0, ...initial.evidence.map((item) => {
      const match = /^EV-2026-(\d{3,})$/.exec(item.id)
      return match ? Number(match[1]) : 0
    })),
  )

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ tasks, evidence }))
    } catch {
      // The UI remains usable when browser storage is unavailable or full.
    }
  }, [tasks, evidence])

  const createTask = useCallback((input: NewTaskInput): FieldTask => {
    taskSequenceRef.current += 1
    const task: FieldTask = {
      ...input,
      id: `DT-2026-${String(taskSequenceRef.current).padStart(3, '0')}`,
      status: 'Draft',
      createdAt: new Date().toISOString(),
      checklist: [
        { id: 'equipment-id', label: 'Equipment identification photograph', complete: false, configurable: true },
        { id: 'location-record', label: 'Location and timestamp record', complete: false, configurable: true },
        { id: 'worker-observation', label: 'Worker observation', complete: false, configurable: true },
      ],
      activity: [
        {
          id: crypto.randomUUID(),
          timestamp: new Date().toISOString(),
          title: 'Task created',
          detail: 'New demo field task created in DRISHTI.',
        },
      ],
    }
    setTasks((current) => [task, ...current])
    return task
  }, [])

  const updateTaskStatus = useCallback((taskId: string, status: TaskStatus) => {
    setTasks((current) =>
      current.map((task) =>
        task.id === taskId
          ? {
              ...task,
              status,
              submittedAt: status === 'Ready for Review' ? new Date().toISOString() : task.submittedAt,
              activity: [
                ...task.activity,
                {
                  id: crypto.randomUUID(),
                  timestamp: new Date().toISOString(),
                  title: 'Status updated',
                  detail: `Demo task status changed to ${status}.`,
                },
              ],
            }
          : task,
      ),
    )
  }, [])

  const addEvidence = useCallback((input: Omit<Evidence, 'id' | 'capturedAt'>): Evidence => {
    evidenceSequenceRef.current += 1
    const item: Evidence = {
      ...input,
      id: `EV-2026-${String(evidenceSequenceRef.current).padStart(3, '0')}`,
      capturedAt: new Date().toISOString(),
    }
    setEvidence((current) => {
      const updatedEvidence = [item, ...current]
      setTasks((currentTasks) =>
        currentTasks.map((task) =>
          task.id === input.taskId
            ? reconcileChecklist(
                {
                  ...task,
                  activity: [
                    ...task.activity,
                    {
                      id: crypto.randomUUID(),
                      timestamp: item.capturedAt,
                      title: 'Evidence captured',
                      detail: `${item.type} evidence added as demo data.`,
                    },
                  ],
                },
                updatedEvidence,
              )
            : task,
        ),
      )
      return updatedEvidence
    })
    return item
  }, [])

  const updateEvidenceVerification = useCallback(
    (evidenceId: string, verification: Evidence['verification']) => {
      setEvidence((current) =>
        current.map((item) => (item.id === evidenceId ? { ...item, verification } : item)),
      )
    },
    [],
  )

  const setChecklistCompletion = useCallback(
    (taskId: string, checklistId: string, complete: boolean) => {
      setTasks((current) =>
        current.map((task) =>
          task.id === taskId
            ? {
                ...task,
                checklist: task.checklist.map((item) =>
                  item.id === checklistId ? { ...item, complete } : item,
                ),
                activity: [
                  ...task.activity,
                  {
                    id: crypto.randomUUID(),
                    timestamp: new Date().toISOString(),
                    title: 'Checklist updated',
                    detail: `Illustrative checklist item marked ${complete ? 'complete' : 'missing'} manually.`,
                  },
                ],
              }
            : task,
        ),
      )
    },
    [],
  )

  const updateReview = useCallback(
    (
      taskId: string,
      decision: FieldTask['reviewDecision'],
      comment = '',
    ) => {
      setTasks((current) =>
        current.map((task) =>
          task.id === taskId
            ? {
                ...task,
                reviewDecision: decision,
                reviewerComment: comment.trim() ? comment.trim() : task.reviewerComment,
                status: decision === 'Approved for Professional Review' ? 'Ready for Review' : task.status,
                activity: [
                  ...task.activity,
                  {
                    id: crypto.randomUUID(),
                    timestamp: new Date().toISOString(),
                    title: 'Expert review updated',
                    detail: `${decision ?? 'Review update'} — demo review record.`,
                  },
                ],
              }
            : task,
        ),
      )
    },
    [],
  )

  const value = useMemo(
    () => ({
      tasks,
      evidence,
      createTask,
      updateTaskStatus,
      addEvidence,
      updateEvidenceVerification,
      updateReview,
      setChecklistCompletion,
    }),
    [tasks, evidence, createTask, updateTaskStatus, addEvidence, updateEvidenceVerification, updateReview, setChecklistCompletion],
  )

  return createElement(StoreContext.Provider, { value }, children)
}

export function useDrishtiStore(): Store {
  const context = useContext(StoreContext)
  if (!context) throw new Error('useDrishtiStore must be used within DrishtiStoreProvider')
  return context
}
