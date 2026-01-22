const API_BASE = '/api'

export interface Session {
  session_id: string
  created_at: string
  name: string | null
  duration_ms: number
  event_count: number
}

export interface Workflow {
  workflow_id: string
  name: string
  description: string
  steps_count?: number
  steps?: WorkflowStep[]
  created_at?: string
  source_session?: string
}

export interface WorkflowStep {
  action: string
  target: string
  value?: string
  app_context?: string
}

export interface ExecuteResult {
  success: boolean
  state: string
  steps_completed: number
  error: string | null
}

export async function fetchSessions(): Promise<Session[]> {
  const res = await fetch(`${API_BASE}/sessions`)
  if (!res.ok) throw new Error('Failed to fetch sessions')
  return res.json()
}

export async function fetchSession(sessionId: string): Promise<Session & { events: any[] }> {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}`)
  if (!res.ok) throw new Error('Failed to fetch session')
  return res.json()
}

export async function deleteSession(sessionId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}`, { method: 'DELETE' })
  if (!res.ok) throw new Error('Failed to delete session')
}

export async function fetchWorkflows(): Promise<Workflow[]> {
  const res = await fetch(`${API_BASE}/workflows`)
  if (!res.ok) throw new Error('Failed to fetch workflows')
  return res.json()
}

export async function fetchWorkflow(workflowId: string): Promise<Workflow> {
  const res = await fetch(`${API_BASE}/workflows/${workflowId}`)
  if (!res.ok) throw new Error('Failed to fetch workflow')
  return res.json()
}

export async function deleteWorkflow(workflowId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/workflows/${workflowId}`, { method: 'DELETE' })
  if (!res.ok) throw new Error('Failed to delete workflow')
}

export async function analyzeSession(sessionId: string): Promise<{
  workflow_id: string
  name: string
  description: string
  steps_count: number
}> {
  const res = await fetch(`${API_BASE}/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId })
  })
  if (!res.ok) {
    const error = await res.json()
    throw new Error(error.detail || 'Failed to analyze session')
  }
  return res.json()
}

export async function executeWorkflow(workflowId: string, dryRun = false): Promise<ExecuteResult> {
  const res = await fetch(`${API_BASE}/execute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ workflow_id: workflowId, dry_run: dryRun })
  })
  if (!res.ok) {
    const error = await res.json()
    throw new Error(error.detail || 'Failed to execute workflow')
  }
  return res.json()
}

export function formatDuration(ms: number): string {
  const seconds = Math.floor(ms / 1000)
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  if (mins > 0) {
    return `${mins}m ${secs}s`
  }
  return `${secs}s`
}

export function formatDate(isoString: string): string {
  const date = new Date(isoString)
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })
}
