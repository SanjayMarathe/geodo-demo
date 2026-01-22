'use client'

import { useState } from 'react'
import Link from 'next/link'
import { Session, analyzeSession, deleteSession, formatDuration, formatDate } from '@/lib/api'

interface Props {
  session: Session
  onRefresh?: () => void
}

export default function SessionCard({ session, onRefresh }: Props) {
  const [analyzing, setAnalyzing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleAnalyze() {
    try {
      setAnalyzing(true)
      setError(null)
      await analyzeSession(session.session_id)
      onRefresh?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed')
    } finally {
      setAnalyzing(false)
    }
  }

  async function handleDelete() {
    if (!confirm('Delete this recording?')) return
    try {
      setDeleting(true)
      await deleteSession(session.session_id)
      onRefresh?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed')
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="bg-white/5 backdrop-blur-sm rounded-xl p-5 border border-white/10 hover:border-secondary/30 transition-all group">
      {/* Header */}
      <div className="flex items-start justify-between mb-3">
        <div className="flex-1">
          <Link href={`/sessions/${session.session_id}`}>
            <h3 className="font-semibold text-white group-hover:text-secondary transition-colors">
              {session.name || 'Untitled Recording'}
            </h3>
          </Link>
          <p className="text-xs text-gray-500 mt-1">
            {session.session_id.slice(0, 8)}...
          </p>
        </div>
        <span className="text-2xl">🎬</span>
      </div>

      {/* Meta */}
      <div className="flex items-center gap-4 text-xs text-gray-500 mb-4">
        <span>⏱ {formatDuration(session.duration_ms)}</span>
        <span>📊 {session.event_count} events</span>
      </div>
      <div className="text-xs text-gray-500 mb-4">
        {formatDate(session.created_at)}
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
          onClick={handleAnalyze}
          disabled={analyzing}
          className="flex-1 px-3 py-2 bg-primary/20 text-primary rounded-lg text-sm font-medium hover:bg-primary/30 transition-colors disabled:opacity-50"
        >
          {analyzing ? 'Analyzing...' : '🧠 Analyze'}
        </button>
        <Link
          href={`/sessions/${session.session_id}`}
          className="px-3 py-2 bg-white/5 text-gray-400 rounded-lg text-sm hover:bg-white/10 transition-colors"
          title="View details"
        >
          👁
        </Link>
        <button
          onClick={handleDelete}
          disabled={deleting}
          className="px-3 py-2 bg-red-500/10 text-red-400 rounded-lg text-sm font-medium hover:bg-red-500/20 transition-colors disabled:opacity-50"
          title="Delete recording"
        >
          {deleting ? '...' : '🗑 Delete'}
        </button>
      </div>
    </div>
  )
}
