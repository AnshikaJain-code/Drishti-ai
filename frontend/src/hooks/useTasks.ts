import { useContext } from 'react'
import { TasksContext } from '../lib/tasksContext'

export function useTasks() {
  const context = useContext(TasksContext)
  if (!context) throw new Error('useTasks must be used within TasksProvider')
  return context
}
