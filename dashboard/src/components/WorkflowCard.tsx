'use client'

import { useState } from 'react'
import Link from 'next/link'
import { Workflow, executeWorkflow, deleteWorkflow, formatDate } from '@/lib/api'

interface Props {
  workflow: Workflow
  onRefresh?: () => void
}

export default function WorkflowCard({ workflow, onRefresh }: Props) {
  const [executing, setExecuting] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleExecute(dryRun = false) {
    try {
      setExecuting(true)
      setError(null)
      const result = await executeWorkflow(workflow.workflow_id, dryRun)
      if (!result.success) {
        setError(result.error || 'Execution failed')
      }
      onRefresh?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Execution failed')
    } finally {
      setExecuting(false)
    }
  }

  async function handleDelete() {
    if (!confirm(`Delete workflow "${workflow.name}"?`)) return
    try {
      setDeleting(true)
      await deleteWorkflow(workflow.workflow_id)
      onRefresh?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed')
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="bg-white/5 backdrop-blur-sm rounded-xl p-5 border border-white/10 hover:border-primary/30 transition-all group">
      {/* Header */}
      <div className="flex items-start justify-between mb-3">
        <div className="flex-1">
          <Link href={`/workflows/${workflow.workflow_id}`}>
            <h3 className="font-semibold text-white group-hover:text-primary transition-colors">
              {workflow.name}
            </h3>
          </Link>
          <p className="text-sm text-gray-400 mt-1 line-clamp-2">
            {workflow.description}
          </p>
        </div>
        <span className="text-2xl">⚡</span>
      </div>

      {/* Meta */}
      <div className="flex items-center gap-4 text-xs text-gray-500 mb-4">
        <span>{workflow.steps_count || workflow.steps?.length || 0} steps</span>
        {workflow.created_at && (
          <span>{formatDate(workflow.created_at)}</span>
        )}
      </div>

      {/* Error */}
      {error && (
        <div className="text-red-400 text-xs mb-3 p-2 bg-red-500/10 rounded">
          {error}
        </div>
      )}

      {/* Actions */}
      <div className="flex gap-2">
        <button
          onClick={() => handleExecute(false)}
          disabled={executing || deleting}
          className="flex-1 px-3 py-2 bg-secondary/20 text-secondary rounded-lg text-sm font-medium hover:bg-secondary/30 transition-colors disabled:opacity-50"
        >
          {executing ? 'Running...' : '▶ Run'}
        </button>
        <button
          onClick={() => handleExecute(true)}
          disabled={executing || deleting}
          className="px-3 py-2 bg-white/5 text-gray-400 rounded-lg text-sm hover:bg-white/10 transition-colors disabled:opacity-50"
          title="Dry run - preview without executing"
        >
          🔍
        </button>
        <Link
          href={`/workflows/${workflow.workflow_id}`}
          className="px-3 py-2 bg-white/5 text-gray-400 rounded-lg text-sm hover:bg-white/10 transition-colors"
          title="View details"
        >
          →
        </Link>
        <button
          onClick={handleDelete}
          disabled={deleting || executing}
          className="px-3 py-2 bg-red-500/10 text-red-400 rounded-lg text-sm font-medium hover:bg-red-500/20 transition-colors disabled:opacity-50"
          title="Delete workflow"
        >
          {deleting ? '...' : '🗑'}
        </button>
      </div>
    </div>
  )
}
