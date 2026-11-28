import { useEffect, useState } from 'react'
import { Studio, Timeline } from '../components/RunPanel'
import { api, errorMessage, type Job, type RagReport, type ReviewInput, type Run } from '../lib/api/client'
import { useRun } from './useRun'

type View = 'jobs' | 'conversation' | 'evaluation'

const navigation: { view: View; label: string; icon: string }[] = [
  { view: 'jobs', label: 'Job inbox', icon: '▤' },
  { view: 'conversation', label: 'Conversations', icon: '◫' },
  { view: 'evaluation', label: 'RAG evaluation', icon: '▥' },
]

const money = (value: number, currency: string) =>
  new Intl.NumberFormat('en', { style: 'currency', currency, maximumFractionDigits: 0 }).format(value)

function readLocation() {
  const params = new URLSearchParams(window.location.search)
  const view = params.get('view')
  return {
    view: view === 'conversation' || view === 'evaluation' ? view : 'jobs' as View,
    job: params.get('job') ?? '', bid: params.get('bid') ?? '', reply: params.get('reply') ?? '',
  }
}

function Assessments({ run }: { run: Run }) {
  const { risk_report: risk, fit_report: fit, price_quote: quote } = run.state
  if (!risk && !fit && !quote) return null
  return (
    <div className="metrics assessment">
      {risk && <article className="stat"><span>Risk assessment</span><strong className={risk.score >= .7 ? 'warn-text' : ''}>{Math.round(risk.score * 100)}%</strong>
        <p>{risk.flags?.length ? risk.flags.map(flag => flag.replaceAll('_', ' ')).join(' · ') : 'No configured flags'}</p>
        <small>{risk.explanation}</small>
      </article>}
      {fit && <article className="stat"><span>Portfolio fit</span><strong>{Math.round(fit.score * 100)}%</strong>
        <p>{fit.matched_skills?.join(' · ') || 'No skills matched'}</p>
        {!!fit.missing_skills?.length && <small>Missing {fit.missing_skills.join(', ')}</small>}
      </article>}
      {quote && <article className="stat"><span>Suggested bid</span><strong>{quote.amount != null ? money(quote.amount, quote.currency) : '—'}</strong>
        <p>{quote.connects_required} hypothetical Connects</p><small>{quote.rationale}</small>
      </article>}
    </div>
  )
}

function PortfolioEvidence({ run }: { run: Run }) {
  const evidence = run.state.evidence ?? []
  const claims = run.state.claim_verification ?? {}
  if (!evidence.length) return null
  return <section className="panel">
    <div className="section-heading"><h2>Retrieved evidence</h2><span className="count">{evidence.length}</span></div>
    {evidence.map(item => <article className="evidence" key={item.evidence_id}>
      <p className="evidence-id"><code>{item.evidence_id}</code><span>{item.type.replaceAll('_', ' ')}</span></p>
      <h3>{item.title}</h3><p>{item.summary}</p><small>{item.source}</small>
    </article>)}
    {Object.values(claims).some(items => items.length > 0) && (
      <details><summary>Claim verification</summary>
        {Object.entries(claims).flatMap(([section, items]) => items.map((item, i) => (
          <div className="claim" key={section + i}>
            <strong>{item.status.replaceAll('_', ' ')}</strong><p>{item.text}</p>
            <small>{item.support_quote || item.reason}</small>
          </div>
        )))}
      </details>
    )}
  </section>
}

function Evaluation({ report, error }: { report?: RagReport; error: string }) {
  return <section className="panel evaluation">
    <div className="section-heading"><h2>Retrieval benchmark</h2><span className="badge neutral">Synthetic data</span></div>
    {error && <p className="error" role="alert">{error}</p>}
    {!report && !error && <p role="status" className="muted">Loading measured results…</p>}
    {report && <>
      <p className="muted">{report.evidence_count} evidence items · {report.chunk_count} chunks · {report.positive_queries} labeled queries · {report.negative_queries} unrelated queries</p>
      <div className="table-scroll"><table>
        <thead><tr><th scope="col">Variant</th><th scope="col">Recall@5</th><th scope="col">MRR@10</th><th scope="col">nDCG@10</th><th scope="col">Abstentions</th></tr></thead>
        <tbody>{Object.entries(report.variants).map(([name, variant]) => <tr key={name}>
          <th scope="row">{name.toUpperCase()}</th>
          <td>{variant.aggregate.recall_at_5.toFixed(3)}</td>
          <td>{variant.aggregate.mrr_at_10.toFixed(3)}</td>
          <td>{variant.aggregate.ndcg_at_10.toFixed(3)}</td>
          <td>{variant.aggregate.negative_abstentions}/{report.negative_queries}</td>
        </tr>)}</tbody>
      </table></div>
      <p className="muted">Embedding model <code>{report.embedding_model}</code></p>
    </>}
  </section>
}

export function App() {
  const [initial] = useState(readLocation)
  const [view, setView] = useState<View>(initial.view)
  const [jobId, setJobId] = useState(initial.job)
  const [bidId, setBidId] = useState(initial.bid)
  const [replyId, setReplyId] = useState(initial.reply)
  const [jobs, setJobs] = useState<Job[]>()
  const [jobDetail, setJobDetail] = useState<Job>()
  const [loadError, setLoadError] = useState('')
  const [detailError, setDetailError] = useState('')
  const [actionError, setActionError] = useState('')
  const [retryReview, setRetryReview] = useState<{ run: Run; input: ReviewInput }>()
  const [working, setWorking] = useState<'bid' | 'conversation'>()
  const [report, setReport] = useState<RagReport>()
  const [reportError, setReportError] = useState('')
  const [incoming, setIncoming] = useState('')
  const [interviewDay, setInterviewDay] = useState('')
  const bid = useRun('bid', bidId, working === 'bid', !!actionError)
  const conversation = useRun('conversation', replyId, working === 'conversation', !!actionError)

  async function loadJobs() {
    setLoadError('')
    try {
      const items = await api.jobs()
      setJobs(items)
      setJobId(current => items.some(item => item.job_id === current) ? current : (items[0]?.job_id ?? ''))
    } catch (problem) { setLoadError(errorMessage(problem)) }
  }

  useEffect(() => { void loadJobs() }, [])
  useEffect(() => {
    const values = new URLSearchParams({ view })
    if (jobId) values.set('job', jobId)
    if (bidId) values.set('bid', bidId)
    if (replyId) values.set('reply', replyId)
    window.history.replaceState(null, '', '?' + values.toString())
  }, [view, jobId, bidId, replyId])

  useEffect(() => {
    if (!jobId) return
    let ignore = false
    setDetailError('')
    void api.job(jobId).then(item => { if (!ignore) setJobDetail(item) })
      .catch(problem => { if (!ignore) setDetailError(errorMessage(problem)) })
    return () => { ignore = true }
  }, [jobId])

  useEffect(() => {
    if (view !== 'evaluation') return
    let ignore = false
    setReportError('')
    void api.rag().then(value => { if (!ignore) setReport(value) })
      .catch(problem => { if (!ignore) setReportError(errorMessage(problem)) })
    return () => { ignore = true }
  }, [view])

  function selectJob(id: string) {
    if (id === jobId) return
    setJobId(id)
    setBidId('')
    setReplyId('')
    setActionError('')
    setRetryReview(undefined)
  }

  async function start(kind: 'bid' | 'conversation') {
    if (!jobId || working) return
    const thread = window.crypto.randomUUID()
    setWorking(kind)
    setActionError('')
    setRetryReview(undefined)
    if (kind === 'bid') setBidId(thread)
    else setReplyId(thread)
    try {
      if (kind === 'bid') bid.setRun(await api.bid(jobId, thread))
      else conversation.setRun(await api.conversation(jobId, thread, incoming, interviewDay || undefined))
    } catch (problem) { setActionError(errorMessage(problem)) }
    finally { setWorking(undefined) }
  }

  async function review(run: Run, input: ReviewInput) {
    if (working) return
    setWorking(run.kind)
    setActionError('')
    setRetryReview(undefined)
    try {
      const updated = await api.review(run.kind, run.thread_id, input)
      if (run.kind === 'bid') bid.setRun(updated)
      else conversation.setRun(updated)
    } catch (problem) {
      if (input.action === 'approve') setRetryReview({ run, input })
      setActionError(errorMessage(problem))
    }
    finally { setWorking(undefined) }
  }

  function runPanels(run: Run) {
    return <div className="run-panels">
      {run.kind === 'bid' && <Assessments run={run} />}
      <div className="run-grid">
        <div className="stack">
          <Studio key={run.pending[0]?.id ?? run.status} run={run} busy={!!working} onReview={input => review(run, input)} />
          {run.kind === 'bid' && <PortfolioEvidence run={run} />}
          {run.kind === 'conversation' && run.state.liaison_report && <section className="panel">
            <h2>Message analysis</h2><p className="muted">Intent <strong>{run.state.liaison_report.intent}</strong></p>
            {run.state.incoming_message && <blockquote>{run.state.incoming_message}</blockquote>}
            {run.state.liaison_report.available_slots.length > 0 && <ul>
              {run.state.liaison_report.available_slots.map(slot => <li key={slot.slot_id}>
                {slot.start.slice(0, 10)} · {slot.start.slice(11, 16)}–{slot.end.slice(11, 16)} PKT
              </li>)}
            </ul>}
          </section>}
        </div>
        <Timeline key={run.thread_id} run={run} />
      </div>
    </div>
  }

  const selected = jobDetail?.job_id === jobId ? jobDetail : undefined
  const pageHeading = navigation.find(item => item.view === view)!.label
  function retryButton(thread: string) {
    return retryReview?.run.thread_id === thread
      ? <button className="button" onClick={() => void review(retryReview.run, retryReview.input)}>Retry local save</button>
      : null
  }
  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark">G</div><div><strong>GigBid</strong><span>Freelancer workspace</span></div></div>
      <nav aria-label="Workspace navigation">{navigation.map(item => (
        <button key={item.view} className={view === item.view ? 'nav-item active' : 'nav-item'}
          aria-current={view === item.view ? 'page' : undefined} onClick={() => { setView(item.view); setActionError('') }}>
          <span aria-hidden="true">{item.icon}</span>{item.label}
        </button>
      ))}</nav>
      <div className="sidebar-foot"><span className="mode-dot" /> Synthetic marketplace</div>
    </aside>
    <main className="workbench">
      <header className="topbar"><span>Workspace / {pageHeading}</span><span className="mode"><span className="mode-dot" /> local_mock</span></header>
      <div className="workspace">
        <div className="page-heading"><h1>{pageHeading}</h1></div>
        {view === 'jobs' && <>
          {loadError && <div className="error" role="alert">{loadError} <button className="button" onClick={() => void loadJobs()}>Retry jobs</button></div>}
          {!jobs && !loadError && <p className="panel muted" role="status">Loading marketplace jobs…</p>}
          {jobs && <div className="inbox">
            <section className="panel jobs" aria-label="Marketplace jobs">
              <div className="section-heading"><h2>Available jobs</h2><span className="count">{jobs.length}</span></div>
              {jobs.length === 0 && <p className="muted">No local jobs available.</p>}
              {jobs.map(job => <button className={'job-card ' + (jobId === job.job_id ? 'selected' : '')}
                key={job.job_id} aria-pressed={jobId === job.job_id} disabled={!!working} onClick={() => selectJob(job.job_id)}>
                <span className={job.warning_signals.length ? 'badge status-skipped' : 'badge neutral'}>
                  {job.warning_signals.length ? 'Fixture has risk flags' : 'Open job'}
                </span>
                <strong>{job.title}</strong>
                <small>{money(job.budget.min, job.budget.currency)}–{money(job.budget.max, job.budget.currency)} · {job.connects_cost} Connects</small>
              </button>)}
            </section>
            <div className="stack">
              {detailError && <p className="error" role="alert">{detailError}</p>}
              {jobId && !selected && !detailError && <p className="panel muted" role="status">Loading job details…</p>}
              {selected && <section className="panel job-detail">
                <div className="section-heading"><h2>{selected.title}</h2><code className="identifier">{selected.job_id}</code></div>
                <p>{selected.description}</p>
                <div className="chips">{selected.required_skills.map(skill => <span key={skill}>{skill}</span>)}</div>
                <p className="muted">{selected.duration_days} days · {money(selected.budget.min, selected.budget.currency)}–{money(selected.budget.max, selected.budget.currency)} budget</p>
                <button className="button primary" disabled={!!working || bid.run?.status === 'pending_approval'}
                  onClick={() => void start('bid')}>{bid.run ? 'Start new analysis' : 'Analyze job'}</button>
              </section>}
              {working === 'bid' && <p className="progress" role="status"><span /> {bid.run ? 'Updating bid workflow…' : 'Starting bid workflow…'}</p>}
              {(actionError || (bidId && bid.error)) && <p className="error" role="alert">{actionError || bid.error} {retryButton(bidId)}</p>}
              {bidId && !bid.run && !working && !bid.error && !actionError && <p className="muted" role="status">Restoring saved thread…</p>}
              {bid.run && runPanels(bid.run)}
            </div>
          </div>}
        </>}
        {view === 'conversation' && <div className="stack">
          <section className="panel">
            <h2>Analyze client message</h2>
            <form className="conversation-form" onSubmit={event => { event.preventDefault(); void start('conversation') }}>
              <label htmlFor="conversationJob">Job</label>
              <select id="conversationJob" value={jobId} onChange={event => selectJob(event.target.value)} disabled={!!working}>
                <option value="">Choose a job</option>
                {jobs?.map(job => <option value={job.job_id} key={job.job_id}>{job.title}</option>)}
              </select>
              <label htmlFor="incoming">Incoming client message</label>
              <textarea id="incoming" rows={4} required maxLength={6000} placeholder="Can we schedule an interview?" value={incoming}
                onChange={event => setIncoming(event.target.value)} />
              <label htmlFor="interviewDay">Interview date (optional)</label>
              <input id="interviewDay" type="date" value={interviewDay} onChange={event => setInterviewDay(event.target.value)} />
              <button className="button primary" disabled={!jobId || !incoming.trim() || !!working || conversation.run?.status === 'pending_approval'}>
                Analyze message
              </button>
            </form>
          </section>
          {working === 'conversation' && <p className="progress" role="status"><span /> Updating conversation…</p>}
          {(actionError || loadError || (replyId && conversation.error)) && <p className="error" role="alert">{actionError || loadError || conversation.error} {retryButton(replyId)}</p>}
          {replyId && !conversation.run && !working && !conversation.error && !actionError && <p className="muted" role="status">Restoring saved thread…</p>}
          {conversation.run && runPanels(conversation.run)}
        </div>}
        {view === 'evaluation' && <Evaluation report={report} error={reportError} />}
      </div>
    </main>
  </div>
}
