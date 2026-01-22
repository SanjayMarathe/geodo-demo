'use client'

import { useEffect, useState } from 'react'
import WorkflowCard from '@/components/WorkflowCard'
import { fetchWorkflows, Workflow } from '@/lib/api'

export default function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<Workflow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    loadWorkflows()
  }, [])

  async function loadWorkflows() {
    try {
      setLoading(true)
      const data = await fetchWorkflows()
      setWorkflows(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load workflows')
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-pulse text-gray-400">Loading workflows...</div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold gradient-text">Workflows</h1>
        <p className="text-gray-400 mt-1">Your automated task sequences</p>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4">
          <p className="text-red-400">{error}</p>
          <button onClick={loadWorkflows} className="mt-2 text-sm text-primary hover:underline">
            Retry
          </button>
        </div>
      )}

      {/* Workflows Grid */}
      {workflows.length === 0 ? (
        <div className="bg-white/5 backdrop-blur-sm rounded-xl p-12 border border-white/10 text-center">
          <span className="text-5xl mb-4 block">⚡</span>
          <h3 className="text-xl font-semibold mb-2">No workflows yet</h3>
          <p className="text-gray-400">
            Record a session and analyze it to create your first workflow
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {workflows.map((workflow) => (
            <WorkflowCard key={workflow.workflow_id} workflow={workflow} onRefresh={loadWorkflows} />
          ))}
        </div>
      )}
    </div>
  )
}
