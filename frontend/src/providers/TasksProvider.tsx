import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { ApiError } from '../lib/apiClient'
import { useAuth } from '../hooks/useAuth'
import { TasksContext, type TaskListState } from '../lib/tasksContext'
import {
  createTasksApi,
  type TaskProtocolOption,
  type TaskResponse,
  type TaskCreateInput,
  type TaskUpdateInput,
} from '../lib/tasksApi'

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  return 'The task request could not be completed. Try again.'
}

function newestFirst(tasks: TaskResponse[]): TaskResponse[] {
  return [...tasks].sort(
    (left, right) =>
      Date.parse(right.created_at) - Date.parse(left.created_at),
  )
}

export function TasksProvider({ children }: { children: ReactNode }) {
  const { request } = useAuth()
  const api = useMemo(() => createTasksApi(request), [request])
  const [listState, setListState] = useState<TaskListState>({
    status: 'loading',
    tasks: [],
    error: null,
  })
  const listPromise = useRef<Promise<TaskResponse[]> | null>(null)
  const listRequestId = useRef(0)
  const taskCache = useRef(new Map<string, TaskResponse>())
  const taskRequests = useRef(new Map<string, Promise<TaskResponse>>())
  const protocolCache = useRef<TaskProtocolOption[] | null>(null)
  const protocolRequest = useRef<Promise<TaskProtocolOption[]> | null>(null)

  const loadTasks = useCallback(
    (force = false): Promise<TaskResponse[]> => {
      if (!force && listPromise.current) return listPromise.current

      const requestId = ++listRequestId.current
      const pending = api.list()
        .then((tasks) => {
          if (requestId === listRequestId.current) {
            setListState({
              status: 'ready',
              tasks: newestFirst(tasks),
              error: null,
            })
          }
          return tasks
        })
        .catch((error: unknown) => {
          if (requestId === listRequestId.current) {
            setListState((current) => ({
              ...current,
              status: 'error',
              error: errorMessage(error),
            }))
          }
          throw error
        })
      listPromise.current = pending
      return pending
    },
    [api],
  )

  useEffect(() => {
    void loadTasks().catch(() => undefined)
  }, [loadTasks])

  const refreshTasks = useCallback(async () => {
    setListState((current) => ({
      ...current,
      status: 'loading',
      error: null,
    }))
    await loadTasks(true)
  }, [loadTasks])

  const getTask = useCallback(
    (taskId: string, force = false): Promise<TaskResponse> => {
      const cached = taskCache.current.get(taskId)
      if (cached && !force) return Promise.resolve(cached)

      const inFlight = taskRequests.current.get(taskId)
      if (inFlight) return inFlight

      const pending = api.get(taskId)
        .then((task) => {
          taskCache.current.set(task.id, task)
          setListState((current) => ({
            ...current,
            tasks: current.tasks.some((item) => item.id === task.id)
              ? current.tasks.map((item) => item.id === task.id ? task : item)
              : current.tasks,
          }))
          return task
        })
        .finally(() => {
          taskRequests.current.delete(taskId)
        })
      taskRequests.current.set(taskId, pending)
      return pending
    },
    [api],
  )

  const getActiveProtocols = useCallback(() => {
    if (protocolCache.current) return Promise.resolve(protocolCache.current)
    if (protocolRequest.current) return protocolRequest.current

    const pending = api.listActiveProtocols()
      .then((protocols) => {
        protocolCache.current = protocols.filter((protocol) => protocol.is_active)
        return protocolCache.current
      })
      .finally(() => {
        protocolRequest.current = null
      })
    protocolRequest.current = pending
    return pending
  }, [api])

  const createTask = useCallback(
    async (input: TaskCreateInput) => {
      const task = await api.create(input)
      taskCache.current.set(task.id, task)
      setListState((current) => ({
        status: 'ready',
        tasks: newestFirst([task, ...current.tasks.filter((item) => item.id !== task.id)]),
        error: null,
      }))
      return task
    },
    [api],
  )

  const updateTask = useCallback(
    async (taskId: string, input: TaskUpdateInput) => {
      const task = await api.update(taskId, input)
      taskCache.current.set(task.id, task)
      setListState((current) => ({
        ...current,
        tasks: current.tasks.map((item) => item.id === task.id ? task : item),
      }))
      return task
    },
    [api],
  )

  const value = useMemo(
    () => ({
      ...listState,
      refreshTasks,
      getTask,
      getActiveProtocols,
      createTask,
      updateTask,
    }),
    [
      listState,
      refreshTasks,
      getTask,
      getActiveProtocols,
      createTask,
      updateTask,
    ],
  )

  return <TasksContext.Provider value={value}>{children}</TasksContext.Provider>
}
