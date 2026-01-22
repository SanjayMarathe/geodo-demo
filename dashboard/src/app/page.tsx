'use client'

import { useEffect, useState } from 'react'
import WorkflowCard from '@/components/WorkflowCard'
import SessionCard from '@/components/SessionCard'
import { fetchWorkflows, fetchSessions, Workflow, Session } from '@/lib/api'

export default function Dashboard() {
  const [workflows, setWorkflows] = useState<Workflow[]>([])
  const [sessions, setSessions] = useState<Session[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    loadData()
  }, [])

  async function loadData() {
    try {
      setLoading(true)
      const [workflowsData, sessionsData] = await Promise.all([
        fetchWorkflows(),
        fetchSessions()
      ])
      setWorkflows(workflowsData)
      setSessions(sessionsData)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data')
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-pulse text-gray-400">Loading...</div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4">
        <p className="text-red-400">{error}</p>
        <button
          onClick={loadData}
          className="mt-2 text-sm text-primary hover:underline"
        >
          Retry
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold gradient-text">Dashboard</h1>
        <p className="text-gray-400 mt-1">Manage your automations and recordings</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <StatCard
          title="Total Workflows"
          value={workflows.length}
          icon="⚡"
        />
        <StatCard
          title="Recordings"
          value={sessions.length}
          icon="🎬"
        />
        <StatCard
          title="Executions Today"
          value={0}
          icon="▶️"
        />
      </div>

      {/* Workflows Section */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-semibold">Workflows</h2>
          <span className="text-sm text-gray-400">{workflows.length} total</span>
        </div>
        {workflows.length === 0 ? (
          <EmptyState
            message="No workflows yet"
            hint="Record a session and analyze it to create your first workflow"
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {workflows.map((workflow) => (
              <WorkflowCard key={workflow.workflow_id} workflow={workflow} onRefresh={loadData} />
            ))}
          </div>
        )}
      </section>

      {/* Recent Sessions Section */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-semibold">Recent Recordings</h2>
          <span className="text-sm text-gray-400">{sessions.length} total</span>
        </div>
        {sessions.length === 0 ? (
          <EmptyState
            message="No recordings yet"
            hint="Use the Geodo app to record your first session"
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {sessions.slice(0, 6).map((session) => (
              <SessionCard key={session.session_id} session={session} onRefresh={loadData} />
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

function StatCard({ title, value, icon }: { title: string; value: number; icon: string }) {
  return (
    <div className="bg-white/5 backdrop-blur-sm rounded-xl p-6 border border-white/10">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-gray-400 text-sm">{title}</p>
          <p className="text-3xl font-bold mt-1">{value}</p>
        </div>
        <span className="text-3xl">{icon}</span>
      </div>
    </div>
  )
}

function EmptyState({ message, hint }: { message: string; hint: string }) {
  return (
    <div className="bg-white/5 backdrop-blur-sm rounded-xl p-8 border border-white/10 text-center">
      <p className="text-gray-300">{message}</p>
      <p className="text-gray-500 text-sm mt-1">{hint}</p>
    </div>
  )
}
