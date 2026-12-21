import type { ApiRequestOptions } from './apiClient'

export type ApiTaskStatus =
  | 'pending'
  | 'in_progress'
  | 'submitted'
  | 'under_review'
  | 'completed'

export type TaskResponse = {
  id: string
  title: string
  description: string | null
  assigned_worker_id: string | null
  protocol_id: string
  status: ApiTaskStatus
  created_at: string
  updated_at: string
}

export type TaskCreateInput = {
  title: string
  description?: string | null
  assigned_worker_id?: string | null
  protocol_id: string
}

export type TaskUpdateInput = {
  title?: string
  description?: string | null
  assigned_worker_id?: string | null
  protocol_id?: string
  status?: ApiTaskStatus
}

export type TaskProtocolOption = {
  id: string
  name: string
  version: string
  is_active: boolean
}

type AuthenticatedRequest = <T>(
  path: string,
  options?: Omit<ApiRequestOptions, 'token'>,
) => Promise<T>

export function createTasksApi(request: AuthenticatedRequest) {
  return {
    list: async () => {
      const tasks: TaskResponse[] = []
      let skip = 0
      while (true) {
        const page = await request<TaskResponse[]>(
          `/tasks/?skip=${skip}&limit=100`,
        )
        tasks.push(...page)
        if (page.length < 100) return tasks
        skip += page.length
      }
    },
    get: (taskId: string) =>
      request<TaskResponse>(`/tasks/${encodeURIComponent(taskId)}`),
    create: (input: TaskCreateInput) =>
      request<TaskResponse>('/tasks/', {
        method: 'POST',
        body: JSON.stringify(input),
      }),
    update: (taskId: string, input: TaskUpdateInput) =>
      request<TaskResponse>(`/tasks/${encodeURIComponent(taskId)}`, {
        method: 'PATCH',
        body: JSON.stringify(input),
      }),
    listActiveProtocols: () =>
      request<TaskProtocolOption[]>('/protocols/?is_active=true'),
  }
}

export function taskStatusLabel(status: ApiTaskStatus): string {
  switch (status) {
    case 'pending':
      return 'Pending'
    case 'in_progress':
      return 'In progress'
    case 'submitted':
      return 'Submitted'
    case 'under_review':
      return 'Under review'
    case 'completed':
      return 'Completed'
  }
}

export function nextTaskStatus(status: ApiTaskStatus): ApiTaskStatus | null {
  switch (status) {
    case 'pending':
      return 'in_progress'
    case 'in_progress':
      return 'submitted'
    case 'submitted':
      return 'under_review'
    case 'under_review':
      return 'completed'
    case 'completed':
      return null
  }
}
