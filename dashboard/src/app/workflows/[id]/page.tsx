'use client'

import { useEffect, useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import Link from 'next/link'
import { fetchWorkflow, executeWorkflow, deleteWorkflow, Workflow, formatDate } from '@/lib/api'

export default function WorkflowDetailPage() {
  const params = useParams()
  const router = useRouter()
  const workflowId = params.id as string

  const [workflow, setWorkflow] = useState<Workflow | null>(null)
  const [loading, setLoading] = useState(true)
  const [executing, setExecuting] = useState(false)
  const [executionResult, setExecutionResult] = useState<any>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    loadWorkflow()
  }, [workflowId])

  async function loadWorkflow() {
    try {
      setLoading(true)
      const data = await fetchWorkflow(workflowId)
      setWorkflow(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load workflow')
    } finally {
      setLoading(false)
    }
  }

  async function handleExecute(dryRun = false) {
    try {
      setExecuting(true)
      setExecutionResult(null)
      setError(null)
      const result = await executeWorkflow(workflowId, dryRun)
      setExecutionResult(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Execution failed')
    } finally {
      setExecuting(false)
    }
  }

  async function handleDelete() {
    if (!confirm(`Delete workflow "${workflow?.name}"? This cannot be undone.`)) return
    try {
      await deleteWorkflow(workflowId)
      router.push('/workflows')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed')
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-pulse text-gray-400">Loading workflow...</div>
      </div>
    )
  }

  if (error && !workflow) {
    return (
      <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4">
        <p className="text-red-400">{error}</p>
        <Link href="/workflows" className="mt-2 text-sm text-primary hover:underline">
          Back to workflows
        </Link>
      </div>
    )
  }

  if (!workflow) return null

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-sm text-gray-400">
        <Link href="/workflows" className="hover:text-white">Workflows</Link>
        <span>/</span>
        <span className="text-white">{workflow.name}</span>
      </div>

      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-3xl font-bold">{workflow.name}</h1>
          <p className="text-gray-400 mt-2">{workflow.description}</p>
          {workflow.created_at && (
            <p className="text-sm text-gray-500 mt-2">
              Created {formatDate(workflow.created_at)}
            </p>
          )}
        </div>
        <div className="flex gap-3">
          <button
            onClick={handleDelete}
            className="px-4 py-2 bg-red-500/10 text-red-400 rounded-lg hover:bg-red-500/20 transition-colors"
          >
            🗑 Delete
          </button>
          <button
            onClick={() => handleExecute(true)}
            disabled={executing}
            className="px-4 py-2 bg-white/10 text-white rounded-lg hover:bg-white/20 transition-colors disabled:opacity-50"
          >
            🔍 Dry Run
          </button>
          <button
            onClick={() => handleExecute(false)}
            disabled={executing}
            className="px-6 py-2 bg-secondary text-dark-100 font-semibold rounded-lg hover:bg-secondary/90 transition-colors disabled:opacity-50"
          >
            {executing ? 'Running...' : '▶ Execute'}
          </button>
        </div>
      </div>

      {/* Execution Result */}
      {executionResult && (
        <div className={`p-4 rounded-lg ${executionResult.success ? 'bg-green-500/10 border border-green-500/20' : 'bg-red-500/10 border border-red-500/20'}`}>
          <div className="flex items-center gap-2">
            <span>{executionResult.success ? '✅' : '❌'}</span>
            <span className={executionResult.success ? 'text-green-400' : 'text-red-400'}>
              {executionResult.success ? 'Execution completed' : 'Execution failed'}
            </span>
          </div>
          <p className="text-sm text-gray-400 mt-1">
            {executionResult.steps_completed} steps completed • State: {executionResult.state}
          </p>
          {executionResult.error && (
            <p className="text-sm text-red-400 mt-1">{executionResult.error}</p>
          )}
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4">
          <p className="text-red-400">{error}</p>
        </div>
      )}

      {/* Steps */}
      <div>
        <h2 className="text-xl font-semibold mb-4">Steps ({workflow.steps?.length || 0})</h2>
        <div className="space-y-3">
          {workflow.steps?.map((step, index) => (
            <div
              key={index}
              className="bg-white/5 backdrop-blur-sm rounded-lg p-4 border border-white/10"
            >
              <div className="flex items-center gap-4">
                <div className="w-8 h-8 rounded-full bg-primary/20 text-primary flex items-center justify-center text-sm font-bold">
                  {index + 1}
                </div>
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 bg-white/10 rounded text-xs font-mono uppercase">
                      {step.action}
                    </span>
                    {step.app_context && (
                      <span className="text-xs text-gray-500">in {step.app_context}</span>
                    )}
                  </div>
                  <p className="text-gray-300 mt-1">{step.target}</p>
                  {step.value && (
                    <p className="text-sm text-gray-500 mt-1">Value: "{step.value}"</p>
                  )}
                </div>
              </div>
            </div>
          ))}
          {(!workflow.steps || workflow.steps.length === 0) && (
            <p className="text-gray-500 text-center py-8">No steps defined</p>
          )}
        </div>
      </div>

      {/* Metadata */}
      <div className="bg-white/5 backdrop-blur-sm rounded-lg p-4 border border-white/10">
        <h3 className="text-sm font-semibold text-gray-400 mb-2">Workflow ID</h3>
        <code className="text-xs text-gray-500 font-mono">{workflow.workflow_id}</code>
        {workflow.source_session && (
          <>
            <h3 className="text-sm font-semibold text-gray-400 mb-2 mt-4">Source Session</h3>
            <Link
              href={`/sessions/${workflow.source_session}`}
              className="text-xs text-primary hover:underline font-mono"
            >
              {workflow.source_session}
            </Link>
          </>
        )}
      </div>
    </div>
  )
}
