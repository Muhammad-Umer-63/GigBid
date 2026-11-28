import { useState } from 'react'
import { api, errorMessage, type Checkpoint, type ReviewInput, type Run } from '../lib/api/client'

const labels: Record<string, string> = {
  scout: 'Scout', analyst: 'Job analyst', risk_assessor: 'Risk assessor', fit_matcher: 'Fit matcher',
  decision: 'Bid decision', decide: 'Bid decision', pricing: 'Pricing strategist', writer: 'Proposal writer',
  claim_verification: 'Claim verification', critic: 'Critic', revise: 'Revision requested',
  compliance: 'Compliance guard', dry_run: 'Draft preview', human_approval: 'Human review',
  save_local_draft: 'Local draft saved', client_liaison: 'Client liaison', verify_edit: 'Verify edit',
  block: 'Needs attention', price_skip: 'Price check',
}

const statusLabels: Record<Run['status'], string> = {
  running: 'Running', pending_approval: 'Awaiting approval', needs_attention: 'Needs attention',
  skipped: 'Skipped', approved: 'Saving draft', rejected: 'Rejected', saved: 'Local draft saved',
}

export function Status({ status }: { status: Run['status'] }) {
  return <span className={'badge status-' + status}>{statusLabels[status]}</span>
}

function describe(event: NonNullable<Run['state']['trace']>[number]): string {
  if (typeof event.tokens === 'number') {
    return [typeof event.removed_sentences === 'number' ? event.removed_sentences + ' sentences removed' : '',
      event.tokens + ' tokens'].filter(Boolean).join(' · ')
  }
  if (typeof event.score === 'number') return Math.round(event.score * 100) + '% score'
  if (typeof event.action === 'string') return event.action
  if (typeof event.tool === 'string') return event.tool.replaceAll('_', ' ')
  if (typeof event.intent === 'string') return event.intent
  if (typeof event.accepted === 'boolean') return event.accepted ? 'Passed' : 'Revision needed'
  if (typeof event.allowed === 'boolean') return event.allowed ? 'Passed' : 'Blocked'
  return ''
}

export function Timeline({ run }: { run: Run }) {
  const [history, setHistory] = useState<Checkpoint[]>()
  const [historyError, setHistoryError] = useState('')
  const [loading, setLoading] = useState(false)

  async function loadHistory() {
    setLoading(true)
    setHistoryError('')
    try { setHistory(await api.history(run.kind, run.thread_id)) }
    catch (problem) { setHistoryError(errorMessage(problem)) }
    finally { setLoading(false) }
  }

  return (
    <section className="panel" aria-label="Agent execution timeline">
      <div className="section-heading"><h2>Agent timeline</h2><Status status={run.status} /></div>
      {run.state.reason && <p className="muted">{run.state.reason}</p>}
      <ol className="timeline">
        {(run.state.trace ?? []).map((event, index) => (
          <li key={event.node + index}><span>{labels[event.node] ?? event.node}</span><small>{describe(event)}</small></li>
        ))}
        {run.status === 'running' && run.next_nodes.length > 0 && (
          <li className="working"><span>{run.next_nodes.map(node => labels[node] ?? node).join(', ')}</span><small>In progress</small></li>
        )}
      </ol>
      <button className="button quiet" onClick={() => void loadHistory()} disabled={loading}>
        {loading ? 'Loading checkpoints…' : 'Load checkpoint history'}
      </button>
      {historyError && <p className="error" role="alert">{historyError}</p>}
      {history && <ol className="checkpoints" aria-label="Checkpoint history">
        {[...history].reverse().map((step, index) => <li key={index}>
          <strong>Step {step.step ?? '–'}</strong> {step.active_tasks.map(node => labels[node] ?? node).join(', ') || 'Checkpoint'}
        </li>)}
      </ol>}
    </section>
  )
}

type Action = Omit<ReviewInput, 'interrupt_id'>

export function Studio({ run, busy, onReview }: { run: Run; busy: boolean; onReview: (input: ReviewInput) => Promise<void> }) {
  const pending = run.pending[0]
  const receipt = run.state.draft_receipt
  const draft = pending?.value.preview ?? receipt
  const proposal = draft?.payload && 'cover_letter' in draft.payload ? draft.payload : undefined
  const message = draft?.payload && 'body' in draft.payload ? draft.payload : undefined
  const [form, setForm] = useState<'edit' | 'reject'>()
  const [text, setText] = useState(proposal?.cover_letter ?? message?.body ?? '')
  const [reason, setReason] = useState('')

  if (!draft) return null
  function submit(input: Action) {
    if (pending) void onReview({ ...input, interrupt_id: pending.id })
  }
  return (
    <section className="panel studio" aria-label={run.kind === 'bid' ? 'Proposal studio' : 'Reply studio'}>
      <div className="section-heading">
        <h2>{run.kind === 'bid' ? 'Proposal studio' : 'Reply studio'}</h2>
        <Status status={run.status} />
      </div>
      <div className="draft-body">
        <p>{proposal?.cover_letter ?? message?.body}</p>
        {proposal?.screening_answers?.map((answer, index) => (
          <div key={index} className="answer"><strong>{pending?.value.job?.screening_questions?.[index] ?? 'Screening answer'}</strong><p>{answer}</p></div>
        ))}
      </div>
      <p className="muted">{receipt
        ? 'Draft saved to the local marketplace. No Connects spent.'
        : draft.connects_if_submitted > 0
          ? draft.connects_if_submitted + ' hypothetical Connects · 0 spent'
          : 'Preview for local review'}</p>
      {receipt?.draft_id && <code className="identifier">{receipt.draft_id}</code>}
      {pending && <div className="actions">
        <button className="button primary" disabled={busy} onClick={() => submit({ action: 'approve' })}>Approve local draft</button>
        <button className="button" disabled={busy} onClick={() => setForm(form === 'edit' ? undefined : 'edit')}>Edit draft</button>
        <button className="button danger" disabled={busy} onClick={() => setForm(form === 'reject' ? undefined : 'reject')}>Reject draft</button>
      </div>}
      {pending && form === 'edit' && (
        <form className="review-form" onSubmit={event => { event.preventDefault(); submit({ action: 'edit', text }) }}>
          <label htmlFor="editedDraft">{run.kind === 'bid' ? 'Edit cover letter' : 'Edit reply'}</label>
          <textarea id="editedDraft" rows={6} value={text} onChange={event => setText(event.target.value)} required maxLength={6000} />
          <button className="button primary" disabled={busy || !text.trim()}>Recheck edit</button>
        </form>
      )}
      {pending && form === 'reject' && (
        <form className="review-form" onSubmit={event => { event.preventDefault(); submit({ action: 'reject', reason }) }}>
          <label htmlFor="rejection">Rejection reason (optional)</label>
          <input id="rejection" value={reason} onChange={event => setReason(event.target.value)} maxLength={600} />
          <button className="button danger" disabled={busy}>Confirm rejection</button>
        </form>
      )}
    </section>
  )
}
