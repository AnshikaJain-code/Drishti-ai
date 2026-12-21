import { createContext } from 'react'
import type {
  TaskCreateInput,
  TaskProtocolOption,
  TaskResponse,
  TaskUpdateInput,
} from './tasksApi'

export type TaskListState = {
  status: 'loading' | 'ready' | 'error'
  tasks: TaskResponse[]
  error: string | null
}

export type TasksContextValue = TaskListState & {
  refreshTasks: () => Promise<void>
  getTask: (taskId: string, force?: boolean) => Promise<TaskResponse>
  getActiveProtocols: () => Promise<TaskProtocolOption[]>
  createTask: (input: TaskCreateInput) => Promise<TaskResponse>
  updateTask: (taskId: string, input: TaskUpdateInput) => Promise<TaskResponse>
}

export const TasksContext = createContext<TasksContextValue | null>(null)
