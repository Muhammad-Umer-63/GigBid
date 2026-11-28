import { useEffect, useState } from 'react'
import { api, ApiError, errorMessage, type Kind, type Run } from '../lib/api/client'

export function useRun(kind: Kind, thread: string, working: boolean, paused = false) {
  const [latest, setLatest] = useState<Run>()
  const [error, setError] = useState('')

  useEffect(() => {
    if (!thread) return
    let stopped = false
    let loading = false
    let timer: number | undefined
    let misses = 0
    const source = new EventSource('/api/runs/' + kind + '/' + encodeURIComponent(thread) + '/events')
    async function poll() {
      if (loading || stopped) return
      loading = true
      window.clearTimeout(timer)
      try {
        const snapshot = await api.run(kind, thread)
        if (stopped) return
        setLatest(snapshot)
        setError('')
        if (!paused && (working || snapshot.status === 'running' || snapshot.status === 'approved')) {
          timer = window.setTimeout(poll, 1800)
        } else {
          source.close()
        }
      } catch (problem) {
        if (stopped) return
        if (problem instanceof ApiError && problem.status === 404 && (working || misses++ < 2)) {
          timer = window.setTimeout(poll, 1000)
          return
        }
        setError(errorMessage(problem))
        source.close()
      } finally {
        loading = false
      }
    }
    source.addEventListener('checkpoint', () => void poll())
    void poll()
    return () => {
      stopped = true
      window.clearTimeout(timer)
      source.close()
    }
  }, [kind, thread, working, paused])

  return { run: latest?.thread_id === thread ? latest : undefined, setRun: setLatest, error }
}
