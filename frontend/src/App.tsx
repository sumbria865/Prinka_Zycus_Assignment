import { lazy, Suspense, useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import type { Session } from '@supabase/supabase-js'
import {
  Activity, ArrowDownToLine, ArrowLeft, ArrowRight, Bell, BookOpenCheck, Check,
  CheckCircle2, ChevronDown, CircleHelp, Clock3, FileCheck2, FileText, Filter,
  LayoutDashboard, LockKeyhole, LogOut, Menu, Plus, Search, Settings2, Shield,
  ShieldAlert, Sparkles, Upload, X,
} from 'lucide-react'
import { toast, Toaster } from 'sonner'
import { api } from './lib/api'
import { demoMode, supabase } from './lib/supabase'
import { Badge } from './components/ui/badge'
import { Button } from './components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from './components/ui/card'

const ActivityChart = lazy(() => import('./components/ActivityChart'))

type Screen = 'overview' | 'contracts' | 'new' | 'review' | 'queue' | 'playbook' | 'settings'
type Finding = {
  id: string
  rule: string
  category: string
  clause: number | null
  requirement: string
  severity: string
  status: string
  reason: string
  replacement: string
  review: boolean
  evidence?: string
  confidence?: number
  confidence_explanation?: string
  decision?: 'accepted' | 'rejected' | 'escalated' | 'pending'
  note?: string
}
type Analysis = {
  id: string
  name: string
  createdAt: string
  clauses: string[]
  findings: Finding[]
  steps: string[]
  stages?: { stage: string; status: string }[]
  provider?: string
  playbook_version?: string
  analysis_id?: string
}
type DashboardStats = {
  contracts: number
  findings: number
  awaiting_review: number
  decisions: number
}

const storageKey = 'clauseguard-demo-reviews-v1'
const navItems: { id: Screen; label: string; icon: typeof LayoutDashboard }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'contracts', label: 'All contracts', icon: FileText },
  { id: 'queue', label: 'Review queue', icon: ShieldAlert },
  { id: 'playbook', label: 'Playbook', icon: BookOpenCheck },
]

function readDemoReviews(): Analysis[] {
  try {
    const saved = localStorage.getItem(storageKey)
    return saved ? JSON.parse(saved) as Analysis[] : []
  } catch {
    return []
  }
}

function App() {
  const [session, setSession] = useState<Session | null>(null)
  const [authReady, setAuthReady] = useState(!supabase)
  const [recoveringPassword, setRecoveringPassword] = useState(false)
  const [demo, setDemo] = useState(false)
  const [screen, setScreen] = useState<Screen>('overview')
  const [reviews, setReviews] = useState<Analysis[]>([])
  const [remoteStats, setRemoteStats] = useState<DashboardStats | null>(null)
  const [active, setActive] = useState<Analysis | null>(null)
  const [mobileNav, setMobileNav] = useState(false)

  useEffect(() => {
    if (demoMode) {
      setDemo(true)
      setReviews(readDemoReviews())
    }
    if (!supabase) return
    void supabase.auth.getSession().then(({ data, error }) => {
      if (error) toast.error(error.message)
      setSession(data.session)
      setAuthReady(true)
    })
    const { data: listener } = supabase.auth.onAuthStateChange((event, nextSession) => {
      setSession(nextSession)
      if (nextSession) setDemo(false)
      if (event === 'PASSWORD_RECOVERY') setRecoveringPassword(true)
    })
    return () => listener.subscription.unsubscribe()
  }, [])

  useEffect(() => {
    if (demo) localStorage.setItem(storageKey, JSON.stringify(reviews))
  }, [demo, reviews])

  useEffect(() => {
    if (!session || demo) return
    let activeRequest = true
    void api<Analysis[]>('/api/contracts').then((items) => {
      if (activeRequest) setReviews(items)
    }).catch((error: unknown) => {
      if (activeRequest) toast.error(error instanceof Error ? error.message : 'Could not load contracts.')
    })
    return () => { activeRequest = false }
  }, [session, demo])

  useEffect(() => {
    if (!session || demo) {
      setRemoteStats(null)
      return
    }
    let activeRequest = true
    void api<DashboardStats>('/api/dashboard/stats').then((stats) => {
      if (activeRequest) setRemoteStats(stats)
    }).catch((error: unknown) => {
      if (activeRequest) toast.error(error instanceof Error ? error.message : 'Could not load dashboard statistics.')
    })
    return () => { activeRequest = false }
  }, [session, demo, reviews])

  const openReview = (review: Analysis) => {
    setActive(review)
    setScreen('review')
  }

  if (!authReady) return <LoadingScreen />
  if (recoveringPassword) return <PasswordRecovery onComplete={() => setRecoveringPassword(false)} />
  if (!session && !demo) return <AuthScreen onDemo={() => setDemo(true)} />

  const userName = demo ? 'Demo workspace' : session?.user.email?.split('@')[0] ?? 'Workspace'
  const setPage = (next: Screen) => {
    setScreen(next)
    setMobileNav(false)
  }

  return (
    <div className="app-shell">
      <Toaster position="bottom-right" richColors />
      {mobileNav && <button className="nav-scrim" aria-label="Close navigation" onClick={() => setMobileNav(false)} />}
      <aside className={`sidebar ${mobileNav ? 'sidebar-open' : ''}`}>
        <div className="brand-lockup">
          <div className="brand-mark"><Shield size={20} strokeWidth={2.5} /></div>
          <div><strong>clauseguard</strong><span>CONTRACT INTELLIGENCE</span></div>
          <button className="mobile-close" aria-label="Close menu" onClick={() => setMobileNav(false)}><X size={18} /></button>
        </div>
        <div className="workspace-switch">
          <div className="workspace-avatar">L</div>
          <div className="workspace-copy"><strong>Legal workspace</strong><span>{demo ? 'Local demo' : 'Personal workspace'}</span></div>
          <ChevronDown size={16} className="text-muted" />
        </div>
        <div className="nav-group-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navItems.map(({ id, label, icon: Icon }) => (
            <button key={id} onClick={() => setPage(id)} className={`nav-link ${screen === id ? 'nav-active' : ''}`}>
              <Icon size={18} strokeWidth={1.8} /><span>{label}</span>
              {id === 'queue' && pendingCount(reviews) > 0 && <span className="nav-count">{pendingCount(reviews)}</span>}
            </button>
          ))}
        </nav>
        <div className="nav-group-label nav-spaced">TOOLS</div>
        <button className={`nav-link ${screen === 'settings' ? 'nav-active' : ''}`} onClick={() => setPage('settings')}>
          <Settings2 size={18} strokeWidth={1.8} /><span>Settings</span>
        </button>
        <div className="sidebar-bottom">
          <div className="help-card"><div className="help-icon"><CircleHelp size={17} /></div><strong>Need a hand?</strong><p>Learn how ClauseGuard reviews agreements.</p><button onClick={() => toast.info('Review guidance is available in the setup guide.')}>View guide <ArrowRight size={14} /></button></div>
          <div className="profile-row">
            <div className="profile-avatar">{userName.slice(0, 1).toUpperCase()}</div>
            <div className="profile-copy"><strong>{userName}</strong><span>{demo ? 'Demo mode' : session?.user.email}</span></div>
            <button title="Sign out" className="profile-action" onClick={() => {
              if (demo) { setDemo(false); setReviews([]) }
              else void supabase?.auth.signOut()
            }}><LogOut size={16} /></button>
          </div>
        </div>
      </aside>

      <main className="main-shell">
        <header className="topbar">
          <button className="mobile-menu" aria-label="Open menu" onClick={() => setMobileNav(true)}><Menu size={20} /></button>
          <div className="breadcrumb"><span>Workspace</span><span className="crumb-slash">/</span><strong>{pageTitle(screen)}</strong></div>
          <div className="topbar-actions">
            {demo && <span className="demo-pill"><span /> DEMO DATA</span>}
            <button className="icon-button" aria-label="Notifications" onClick={() => toast.info('You’re all caught up.')}><Bell size={18} /><i /></button>
            <Button size="sm" onClick={() => setPage('new')}><Plus size={16} /> New review</Button>
          </div>
        </header>

        <div className="page-wrap">
          {screen === 'overview' && <Dashboard reviews={reviews} stats={demo ? null : remoteStats} onOpen={openReview} onNew={() => setPage('new')} />}
          {screen === 'contracts' && <ContractList reviews={reviews} onOpen={openReview} onNew={() => setPage('new')} />}
          {screen === 'new' && <NewReview onComplete={(review) => {
            setReviews((current) => [review, ...current])
            openReview(review)
          }} />}
          {screen === 'review' && active && <ReviewWorkspace review={active} demo={demo} onUpdate={(updated) => {
            setActive(updated)
            setReviews((current) => current.map((item) => item.id === updated.id ? updated : item))
          }} onDelete={() => {
            setReviews((current) => current.filter((item) => item.id !== active.id))
            setActive(null)
            setPage('contracts')
          }} onBack={() => setPage('contracts')} />}
          {screen === 'review' && !active && <EmptyReview onNew={() => setPage('new')} />}
          {screen === 'queue' && <ReviewQueue reviews={reviews} onOpen={openReview} />}
          {screen === 'playbook' && <Playbook />}
          {screen === 'settings' && <SettingsPage demo={demo} email={session?.user.email} />}
        </div>
        <footer className="page-footer"><span>ClauseGuard AI · AI-assisted review, not legal advice.</span><span>Playbook v1.0</span></footer>
      </main>
    </div>
  )
}

function pageTitle(screen: Screen) {
  return ({
    overview: 'Overview', contracts: 'All contracts', new: 'New review', review: 'Contract review',
    queue: 'Review queue', playbook: 'Playbook', settings: 'Settings',
  })[screen]
}

function pendingCount(reviews: Analysis[]) {
  return reviews.reduce((total, review) => total + review.findings.filter((finding) =>
    finding.review && (!finding.decision || finding.decision === 'pending' || finding.decision === 'escalated')).length, 0)
}

function Dashboard({ reviews, stats, onOpen, onNew }: { reviews: Analysis[]; stats: DashboardStats | null; onOpen: (review: Analysis) => void; onNew: () => void }) {
  const totalFindings = stats?.findings ?? reviews.reduce((sum, review) => sum + review.findings.length, 0)
  const resolved = stats?.decisions ?? reviews.reduce((sum, review) => sum + review.findings.filter((finding) =>
    finding.decision === 'accepted' || finding.decision === 'rejected').length, 0)
  const needsReview = stats?.awaiting_review ?? pendingCount(reviews)
  const totalContracts = stats?.contracts ?? reviews.length
  const chartData = useMemo(() => {
    const days = Array.from({ length: 7 }, (_, index) => {
      const date = new Date()
      date.setDate(date.getDate() - 6 + index)
      const key = date.toLocaleDateString('en-CA')
      return { day: date.toLocaleDateString('en-US', { weekday: 'short' }), count: reviews.filter((review) => review.createdAt.slice(0, 10) === key).length }
    })
    return days
  }, [reviews])

  return (
    <>
      <section className="welcome-row">
        <div><div className="eyebrow"><span className="eyebrow-dot" /> CONTRACT INTELLIGENCE</div><h1>Your contracts, <em>clearer.</em></h1><p>Review obligations, surface risk, and keep every decision with your team.</p></div>
        <Button size="lg" onClick={onNew}><Plus size={17} /> Start a contract review</Button>
      </section>
      <section className="stats-grid" aria-label="Workspace statistics">
        <StatCard label="Contracts reviewed" value={totalContracts} detail="In this workspace" icon={FileCheck2} tone="indigo" />
        <StatCard label="Findings identified" value={totalFindings} detail="Across all contracts" icon={Activity} tone="blue" />
        <StatCard label="Awaiting review" value={needsReview} detail="Need a human decision" icon={Clock3} tone="amber" />
        <StatCard label="Decisions made" value={resolved} detail="Accepted or rejected" icon={CheckCircle2} tone="green" />
      </section>
      <section className="dashboard-grid">
        <Card className="activity-card">
          <CardHeader className="card-heading-row"><div><CardTitle>Review activity</CardTitle><p className="card-subtitle">Contracts analyzed over the last 7 days</p></div><span className="chart-label"><span /> Reviews</span></CardHeader>
          <CardContent>
            {reviews.length ? <Suspense fallback={<div className="chart-wrap" />}><ActivityChart data={chartData} /></Suspense> : <EmptyChart onNew={onNew} />}
          </CardContent>
        </Card>
        <Card className="quick-card">
          <CardHeader><CardTitle>Start a review</CardTitle><p className="card-subtitle">Bring clarity to your next agreement.</p></CardHeader>
          <CardContent>
            <div className="quick-illustration"><div className="quick-sheet"><div /><div /><div /><div className="sheet-mark"><Shield size={18} /></div></div><div className="quick-spark"><Sparkles size={16} /></div></div>
            <div className="quick-points"><span><Check size={14} /> PDF, DOCX and TXT</span><span><Check size={14} /> Playbook-based analysis</span><span><Check size={14} /> Human-approved changes</span></div>
            <Button className="w-full" onClick={onNew}>Upload a contract <ArrowRight size={16} /></Button>
          </CardContent>
        </Card>
      </section>
      <section className="recent-section">
        <div className="section-title-row"><div><h2>Recent contracts</h2><p>Your latest contract activity</p></div><button className="text-link" onClick={() => { if (reviews[0]) onOpen(reviews[0]) }} disabled={!reviews.length}>View all <ArrowRight size={15} /></button></div>
        {reviews.length ? <div className="contract-table">
          <div className="table-head"><span>CONTRACT</span><span>DATE ADDED</span><span>FINDINGS</span><span>STATUS</span><span /></div>
          {reviews.slice(0, 4).map((review) => <ContractRow key={review.id} review={review} onClick={() => onOpen(review)} />)}
        </div> : <div className="empty-table"><div className="empty-icon"><FileText size={20} /></div><strong>No contracts yet</strong><p>Upload an agreement to see findings and review activity here.</p><Button variant="outline" size="sm" onClick={onNew}><Plus size={15} /> Add your first contract</Button></div>}
      </section>
    </>
  )
}

function StatCard({ label, value, detail, icon: Icon, tone }: { label: string; value: number; detail: string; icon: typeof FileText; tone: string }) {
  return <Card className="stat-card"><div className={`stat-icon ${tone}`}><Icon size={19} /></div><div className="stat-value">{value}</div><div className="stat-label">{label}</div><div className="stat-detail">{detail}</div></Card>
}

function EmptyChart({ onNew }: { onNew: () => void }) {
  return <div className="chart-empty"><div className="chart-empty-icon"><Activity size={21} /></div><strong>Your activity will appear here</strong><p>Analyze a contract to start building your review history.</p><button className="text-link" onClick={onNew}>Start a review <ArrowRight size={14} /></button></div>
}

function ContractRow({ review, onClick }: { review: Analysis; onClick: () => void }) {
  const open = review.findings.filter((finding) => !finding.decision || finding.decision === 'pending' || finding.decision === 'escalated').length
  return <button className="table-row" onClick={onClick}>
    <span className="contract-name-cell"><span className="file-icon"><FileText size={17} /></span><span><strong>{review.name}</strong><small>{review.clauses.length} clauses analyzed</small></span></span>
    <span className="table-date">{new Date(review.createdAt).toLocaleDateString()}</span>
    <span className="table-findings">{review.findings.length} <small>findings</small></span>
    <span>{open ? <Badge className="status-review">{open} to review</Badge> : <Badge className="status-done"><Check size={12} /> Reviewed</Badge>}</span>
    <ArrowRight size={16} className="row-arrow" />
  </button>
}

function ContractList({ reviews, onOpen, onNew }: { reviews: Analysis[]; onOpen: (review: Analysis) => void; onNew: () => void }) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const filtered = reviews.filter((review) => review.name.toLowerCase().includes(query.toLowerCase()))
    .filter((review) => filter === 'all' || (filter === 'open' ? pendingCount([review]) > 0 : pendingCount([review]) === 0))
  return <><PageHeading eyebrow="CONTRACT LIBRARY" title="All contracts" description="A single view of agreements analyzed in this workspace." action={<Button onClick={onNew}><Plus size={16} /> New review</Button>} />
    <Card className="list-card"><div className="list-toolbar"><label className="search-field"><Search size={16} /><input placeholder="Search contracts..." value={query} onChange={(event) => setQuery(event.target.value)} /></label><label className="filter-field"><Filter size={15} /><select value={filter} onChange={(event) => setFilter(event.target.value)}><option value="all">All statuses</option><option value="open">Needs review</option><option value="done">Reviewed</option></select></label></div>
      {filtered.length ? <div className="contract-table"><div className="table-head"><span>CONTRACT</span><span>DATE ADDED</span><span>FINDINGS</span><span>STATUS</span><span /></div>{filtered.map((review) => <ContractRow key={review.id} review={review} onClick={() => onOpen(review)} />)}</div> : <div className="empty-table"><div className="empty-icon"><Search size={20} /></div><strong>{reviews.length ? 'No matching contracts' : 'Your library is ready'}</strong><p>{reviews.length ? 'Try another search or status filter.' : 'Your analyzed contracts will be saved here.'}</p>{!reviews.length && <Button variant="outline" size="sm" onClick={onNew}>Upload contract <ArrowRight size={15} /></Button>}</div>}
    </Card>
  </>
}

function NewReview({ onComplete }: { onComplete: (review: Analysis) => void }) {
  const [text, setText] = useState('')
  const [name, setName] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [step, setStep] = useState('')
  const [error, setError] = useState('')
  const loadSample = async () => {
    setError('')
    try {
      const sample = await api<{ text: string; filename: string }>('/api/sample')
      setText(sample.text)
      setName(sample.filename)
      setFile(null)
      toast.success('Local demo agreement loaded')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not load the sample agreement.')
    }
  }
  const start = async () => {
    if (!file && !text.trim()) { setError('Choose a document or paste contract text first.'); return }
    setBusy(true)
    setError('')
    try {
      let contractText = text
      let title = name || file?.name || 'Pasted contract'
      if (file) {
        setStep('Extracting document text...')
        const form = new FormData()
        form.append('file', file)
        const extracted = await api<{ text: string }>('/api/extract', { method: 'POST', body: form })
        contractText = extracted.text
        title = file.name
      }
      setStep('Checking clauses against the playbook...')
      const result = await api<Partial<Analysis> & Omit<Analysis, 'id' | 'name' | 'createdAt'>>('/api/analyze', {
        method: 'POST', body: JSON.stringify({ text: contractText, name: title, source_filename: file?.name ?? null }),
      })
      onComplete({
        ...result,
        id: result.id ?? crypto.randomUUID(),
        name: result.name ?? title,
        createdAt: result.createdAt ?? new Date().toISOString(),
      })
      toast.success('Analysis complete')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Analysis could not be completed.')
    } finally {
      setBusy(false)
      setStep('')
    }
  }
  return <><PageHeading eyebrow="NEW ANALYSIS" title="Review a contract" description="Upload an agreement or paste its text to begin a structured review." />
    <div className="upload-layout"><Card className="upload-card"><CardContent className="upload-content">
      <div className={`drop-zone ${file ? 'drop-zone-ready' : ''}`} onDragOver={(event) => event.preventDefault()} onDrop={(event) => {
        event.preventDefault()
        const dropped = event.dataTransfer.files[0]
        if (dropped) { setFile(dropped); setName(dropped.name); setError('') }
      }}>
        <input id="contract-upload" type="file" accept=".pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain" hidden onChange={(event) => {
          const selected = event.target.files?.[0]
          if (selected) { setFile(selected); setName(selected.name); setError('') }
        }} />
        <div className="upload-icon"><Upload size={23} /></div>
        <strong>{file ? file.name : 'Drop your contract here'}</strong>
        <span>{file ? `${(file.size / 1024 / 1024).toFixed(2)} MB · Ready to analyze` : 'or choose a file from your computer'}</span>
        <Button variant="outline" size="sm" onClick={() => document.getElementById('contract-upload')?.click()}>{file ? 'Replace file' : 'Choose file'}</Button>
        <small>PDF, DOCX or TXT · Up to 10 MB</small>
      </div>
      <div className="or-divider"><span /> OR PASTE CONTRACT TEXT <span /></div>
      <label className="field-label" htmlFor="contract-text">Agreement text</label>
      <textarea id="contract-text" className="contract-textarea" rows={8} placeholder="Paste the contract text you would like to review..." value={text} onChange={(event) => { setText(event.target.value); setFile(null) }} />
      {error && <div role="alert" className="error-banner"><ShieldAlert size={16} />{error}</div>}
      {step && <div className="progress-banner"><span className="spinner" />{step}</div>}
      <div className="upload-actions"><Button variant="ghost" onClick={() => void loadSample()}><Sparkles size={15} /> Load local demo agreement</Button><Button size="lg" disabled={busy} onClick={() => void start()}>{busy ? 'Analyzing...' : 'Analyze contract'} <ArrowRight size={16} /></Button></div>
    </CardContent></Card>
      <aside className="upload-aside"><div className="aside-section"><div className="aside-icon"><Shield size={18} /></div><h3>Playbook-guided review</h3><p>Findings are compared against defined contract standards and routed to a person when evidence is unclear.</p></div><div className="aside-rule" /><div className="aside-section"><div className="aside-icon"><LockKeyhole size={18} /></div><h3>Your document stays yours</h3><p>Contract content is treated as untrusted input. Never upload sensitive documents in local demo mode.</p></div><div className="aside-note"><strong>Before you begin</strong><p>AI findings are suggestions for review—not legal advice. Every proposed edit should be checked by a qualified reviewer.</p></div></aside>
    </div>
  </>
}

function ReviewWorkspace({ review, demo, onUpdate, onDelete, onBack }: { review: Analysis; demo: boolean; onUpdate: (review: Analysis) => void; onDelete: () => void; onBack: () => void }) {
  const [selected, setSelected] = useState(0)
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const findingMatches = (finding: Finding) => (filter === 'all' || finding.status === filter) &&
    `${finding.category} ${finding.reason} ${finding.requirement}`.toLowerCase().includes(query.toLowerCase())
  const findings = review.findings.filter(findingMatches)
  const focus = findings[Math.min(selected, Math.max(findings.length - 1, 0))]
  const updateFinding = (findingId: string, patch: Partial<Finding>) => {
    const finding = review.findings.find((item) => item.id === findingId)
    if (!finding) return
    if (!demo && patch.decision) {
      void api<{ decision: Finding['decision']; reviewer_comment: string; replacement: string }>(
        `/api/findings/${findingId}/decision`,
        {
          method: 'PATCH',
          body: JSON.stringify({
            decision: patch.decision,
            replacement: patch.replacement ?? finding.replacement,
            reviewer_comment: patch.note ?? finding.note ?? '',
          }),
        },
      ).then((saved) => {
        onUpdate({ ...review, findings: review.findings.map((item) => item.id === findingId ? {
          ...item,
          ...patch,
          decision: saved.decision,
          note: saved.reviewer_comment,
          replacement: saved.replacement,
        } : item) })
        toast.success('Review decision saved')
      }).catch((error: unknown) => {
        toast.error(error instanceof Error ? error.message : 'Could not save this decision.')
      })
      return
    }
    onUpdate({ ...review, findings: review.findings.map((item) => item.id === findingId ? { ...item, ...patch } : item) })
  }
  const exportDocx = async () => {
    if (pendingCount([review]) && !window.confirm('There are unresolved findings. Export without applying those suggestions?')) return
    if (!demo) {
      try {
        const session = supabase ? (await supabase.auth.getSession()).data.session : null
        const response = await fetch(`${import.meta.env.VITE_API_URL ?? ''}/api/contracts/${review.id}/export`, {
          headers: session?.access_token ? { Authorization: `Bearer ${session.access_token}` } : {},
        })
        if (!response.ok) {
          const error = await response.json().catch(() => ({})) as { detail?: string }
          throw new Error(error.detail ?? 'The revised document could not be exported.')
        }
        const blob = await response.blob()
        const anchor = document.createElement('a')
        anchor.href = URL.createObjectURL(blob)
        anchor.download = `${review.name.replace(/\.[^.]+$/, '')}-reviewed.docx`
        anchor.click()
        URL.revokeObjectURL(anchor.href)
      } catch (reason) { toast.error(reason instanceof Error ? reason.message : 'Export failed.') }
      return
    }
    const edits: Record<number, string> = {}
    review.findings.filter((finding) => finding.decision === 'accepted' && finding.clause !== null).forEach((finding) => { edits[finding.clause!] = finding.replacement })
    try {
      const response = await fetch(`${import.meta.env.VITE_API_URL ?? ''}/api/export`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ clauses: review.clauses, edits }),
      })
      if (!response.ok) throw new Error('The revised document could not be exported.')
      const blob = await response.blob()
      const anchor = document.createElement('a')
      anchor.href = URL.createObjectURL(blob)
      anchor.download = `${review.name.replace(/\.[^.]+$/, '')}-reviewed.docx`
      anchor.click()
      URL.revokeObjectURL(anchor.href)
    } catch (reason) { toast.error(reason instanceof Error ? reason.message : 'Export failed.') }
  }
  const exportReport = async () => {
    try {
      let blob: Blob
      if (demo) {
        const lines = [
          'ClauseGuard AI — Contract review report',
          `Contract: ${review.name}`,
          'AI-assisted review only; not a substitute for professional legal review.',
          '',
          ...review.findings.flatMap((finding) => [
            `${finding.category} (${finding.rule}) — ${finding.status} / ${finding.severity}`,
            `Explanation: ${finding.reason}`,
            `Evidence: ${finding.evidence || 'None verified'}`,
            `Decision: ${finding.decision ?? 'pending'}`,
            `Reviewer comment: ${finding.note || 'None'}`,
            '',
          ]),
        ]
        blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' })
      } else {
        const session = supabase ? (await supabase.auth.getSession()).data.session : null
        const response = await fetch(`${import.meta.env.VITE_API_URL ?? ''}/api/contracts/${review.id}/report`, {
          headers: session?.access_token ? { Authorization: `Bearer ${session.access_token}` } : {},
        })
        if (!response.ok) {
          const error = await response.json().catch(() => ({})) as { detail?: string }
          throw new Error(error.detail ?? 'The review report could not be exported.')
        }
        blob = await response.blob()
      }
      const anchor = document.createElement('a')
      anchor.href = URL.createObjectURL(blob)
      anchor.download = `${review.name.replace(/\.[^.]+$/, '')}-review.txt`
      anchor.click()
      URL.revokeObjectURL(anchor.href)
    } catch (reason) { toast.error(reason instanceof Error ? reason.message : 'Report export failed.') }
  }
  const deleteReview = async () => {
    if (!window.confirm(`Delete "${review.name}" and its review history? This cannot be undone.`)) return
    try {
      if (!demo) await api<void>(`/api/contracts/${review.id}`, { method: 'DELETE' })
      onDelete()
      toast.success('Contract deleted')
    } catch (reason) {
      toast.error(reason instanceof Error ? reason.message : 'Could not delete the contract.')
    }
  }
  const goToFinding = (delta: number) => setSelected((value) => Math.min(Math.max(value + delta, 0), findings.length - 1))
  return <>
    <div className="review-toolbar"><button className="back-link" onClick={onBack}><ArrowLeft size={16} /> Contracts</button><div className="review-title"><div className="file-icon"><FileText size={17} /></div><div><h1>{review.name}</h1><span>{review.clauses.length} clauses · analyzed {new Date(review.createdAt).toLocaleString()}</span></div></div><Button variant="danger" size="sm" onClick={() => void deleteReview()}><X size={14} /> Delete</Button><Button variant="ghost" size="sm" onClick={() => void exportReport()}>Review report</Button><Button variant="outline" size="sm" onClick={() => void exportDocx()}><ArrowDownToLine size={15} /> Export revised DOCX</Button></div>
    <div className="review-summary"><div><span className="summary-dot risk" />{review.findings.filter((item) => item.status === 'violation').length} deviations</div><div><span className="summary-dot caution" />{review.findings.filter((item) => item.review).length} need human review</div><div><span className="summary-dot clear" />{review.findings.filter((item) => item.status === 'compliant').length} compliant</div><div className="summary-progress"><span>{review.findings.filter((item) => item.decision === 'accepted' || item.decision === 'rejected').length} of {review.findings.length} decisions</span><div><i style={{ width: `${review.findings.length ? review.findings.filter((item) => item.decision === 'accepted' || item.decision === 'rejected').length / review.findings.length * 100 : 0}%` }} /></div></div></div>
    {review.stages?.length ? <div className="stage-progress"><span className="stage-progress-label">ANALYSIS STAGES</span>{review.stages.map((stage) => <span className={`stage-item ${stage.status === 'completed' ? 'stage-complete' : stage.status.includes('demo') || stage.status === 'not_needed' ? 'stage-demo' : 'stage-pending'}`} key={stage.stage}><i />{stage.stage}<small>{stage.status.replaceAll('_', ' ')}</small></span>)}</div> : null}
    <div className="workspace-controls"><label className="search-field"><Search size={15} /><input placeholder="Search findings..." value={query} onChange={(event) => { setQuery(event.target.value); setSelected(0) }} /></label><label className="filter-field"><Filter size={14} /><select value={filter} onChange={(event) => { setFilter(event.target.value); setSelected(0) }}><option value="all">All findings</option><option value="violation">Deviations</option><option value="uncertain">Uncertain</option><option value="compliant">Compliant</option><option value="insufficient">Missing</option></select></label><div className="finding-nav"><span>{findings.length ? selected + 1 : 0} / {findings.length}</span><button aria-label="Previous finding" disabled={selected <= 0} onClick={() => goToFinding(-1)}><ArrowLeft size={15} /></button><button aria-label="Next finding" disabled={selected >= findings.length - 1} onClick={() => goToFinding(1)}><ArrowRight size={15} /></button></div></div>
    <div className="review-panes"><section className="document-pane"><div className="pane-heading"><div><FileText size={16} /><strong>Original contract</strong></div><Badge className="neutral-badge">{review.clauses.length} clauses</Badge></div><div className="document-content">{review.clauses.map((clause, index) => {
      const clauseFindings = review.findings.filter((finding) => finding.clause === index)
      const hasIssue = clauseFindings.some((finding) => finding.status === 'violation' || finding.status === 'uncertain')
      return <button key={`${review.id}-${index}`} className={`clause-block ${focus?.clause === index ? 'clause-selected' : ''} ${hasIssue ? 'clause-flagged' : ''}`} onClick={() => { const match = findings.findIndex((finding) => finding.clause === index); if (match >= 0) setSelected(match) }}><span className="clause-index">{String(index + 1).padStart(2, '0')}</span><span>{clause}</span>{hasIssue && <span className="clause-marker"><ShieldAlert size={14} /></span>}</button>
    })}</div></section>
      <section className="findings-pane"><div className="pane-heading"><div><Sparkles size={16} /><strong>Findings</strong></div><Badge className="neutral-badge">{findings.length} results</Badge></div>
        {focus ? <FindingDetail key={focus.id} finding={focus} onSave={(patch) => updateFinding(focus.id, patch)} /> : <div className="no-findings"><Search size={22} /><strong>No findings match</strong><span>Try changing your search or filters.</span></div>}
      </section>
    </div>
  </>
}

function FindingDetail({ finding, onSave }: { finding: Finding; onSave: (patch: Partial<Finding>) => void }) {
  const [replacement, setReplacement] = useState(finding.replacement)
  const [note, setNote] = useState(finding.note ?? '')
  useEffect(() => { setReplacement(finding.replacement); setNote(finding.note ?? '') }, [finding.id, finding.replacement, finding.note])
  const severityClass = finding.severity === 'high' ? 'severity-high' : finding.severity === 'medium' ? 'severity-medium' : 'severity-low'
  const statusClass = finding.status === 'violation' ? 'status-violation' : finding.status === 'compliant' ? 'status-compliant' : 'status-uncertain'
  return <div className="finding-detail">
    <div className="finding-category-row"><Badge className={severityClass}>{finding.severity} risk</Badge><Badge className={statusClass}>{finding.status}</Badge><span className="finding-rule">Rule {finding.rule}</span></div>
    <h2>{finding.category}</h2><p className="finding-reason">{finding.reason}</p>
    <div className="evidence-box"><div className="evidence-label"><span /> SUPPORTING EVIDENCE</div><blockquote>{finding.evidence || (finding.clause !== null ? 'Clause identified for review. Confirm the quoted source language against the original contract.' : 'No matching clause was found in the provided document.')}</blockquote></div>
    <div className="rule-reference"><BookOpenCheck size={16} /><div><strong>Playbook requirement</strong><span>{finding.requirement}</span></div></div>
    {finding.confidence !== undefined && <div className="confidence-box"><div className="confidence-head"><span>Confidence heuristic</span><strong>{finding.confidence}%</strong></div><div className="confidence-track"><i style={{ width: `${finding.confidence}%` }} /></div><p>{finding.confidence_explanation || 'A heuristic score based on evidence, rule match and ambiguity—not a calibrated probability.'}</p></div>}
    {finding.status !== 'compliant' && finding.clause !== null && <div className="replacement-block"><label htmlFor={`replacement-${finding.id}`}>Suggested replacement</label><textarea id={`replacement-${finding.id}`} rows={4} value={replacement} onChange={(event) => setReplacement(event.target.value)} placeholder="Review or edit the suggested language..." /><label htmlFor={`note-${finding.id}`}>Reviewer note{finding.review ? ' · required for decision' : ''}</label><textarea id={`note-${finding.id}`} rows={2} value={note} onChange={(event) => setNote(event.target.value)} placeholder="Add context for your decision..." /></div>}
    <div className="decision-row"><span>Decision: <strong>{finding.decision ?? 'Pending'}</strong></span>{finding.status !== 'compliant' && finding.clause !== null && <div><Button variant="ghost" size="sm" onClick={() => onSave({ decision: 'pending', replacement: finding.replacement, note: '' })}>Undo</Button><Button variant="danger" size="sm" onClick={() => {
      if (finding.review && !note.trim()) { toast.error('Add a reviewer note before deciding on this finding.'); return }
      onSave({ decision: 'rejected', note })
    }}><X size={14} /> Reject</Button><Button variant="secondary" size="sm" onClick={() => onSave({ decision: 'escalated', note })}>Escalate</Button><Button size="sm" onClick={() => {
      if (finding.review && !note.trim()) { toast.error('Add a reviewer note before deciding on this finding.'); return }
      if (!replacement.trim()) { toast.error('Replacement wording cannot be empty.'); return }
      onSave({ decision: 'accepted', replacement, note })
    }}><Check size={14} /> Accept</Button></div>}</div>
  </div>
}

function ReviewQueue({ reviews, onOpen }: { reviews: Analysis[]; onOpen: (review: Analysis) => void }) {
  const queue = reviews.flatMap((review) => review.findings.filter((finding) => finding.review && (!finding.decision || finding.decision === 'pending' || finding.decision === 'escalated')).map((finding) => ({ review, finding })))
  return <><PageHeading eyebrow="HUMAN-IN-THE-LOOP" title="Review queue" description="Ambiguous or unsupported findings stay with a human reviewer." />
    {queue.length ? <div className="queue-list">{queue.map(({ review, finding }) => <button key={`${review.id}-${finding.id}`} className="queue-item" onClick={() => onOpen(review)}><div className="queue-item-icon"><ShieldAlert size={17} /></div><div className="queue-item-copy"><strong>{finding.category}</strong><span>{review.name} · {finding.reason}</span></div><Badge className={finding.severity === 'high' ? 'severity-high' : 'severity-medium'}>{finding.severity} risk</Badge><ArrowRight size={16} className="row-arrow" /></button>)}</div> : <div className="empty-table queue-empty"><div className="empty-icon success"><CheckCircle2 size={21} /></div><strong>Queue is clear</strong><p>No findings currently require a human decision.</p></div>}
  </>
}

function Playbook() {
  const [rules, setRules] = useState<Array<{
    rule_id: string
    category: string
    description: string
    severity: string
    explanation: string
    version?: string
  }>>([])
  const [version, setVersion] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    let activeRequest = true
    void api<Array<{ version: string; rules: typeof rules }>>('/api/playbooks').then((playbooks) => {
      if (activeRequest) {
        setRules(playbooks[0]?.rules ?? [])
        setVersion(playbooks[0]?.version ?? '')
      }
    }).catch((reason: unknown) => {
      if (activeRequest) setError(reason instanceof Error ? reason.message : 'Could not load playbook rules.')
    })
    return () => { activeRequest = false }
  }, [])
  return <><PageHeading eyebrow="REVIEW STANDARDS" title="Contract playbook" description="The standards used to evaluate a contract. Ambiguity is surfaced, never silently resolved." action={<Badge className="neutral-badge version-badge">Version {version || '—'} · {rules.length} rules</Badge>} />
    <div className="playbook-callout"><div><BookOpenCheck size={19} /></div><p><strong>Human judgment stays in the loop.</strong> Rules guide analysis; legal interpretation, ambiguous terms and conflicting requirements are routed for review.</p></div>
    {error && <div role="alert" className="error-banner">{error}</div>}
    {!rules.length && !error && <Card className="empty-table"><span className="spinner" /><strong>Loading playbook…</strong></Card>}
    <div className="rule-grid">{rules.map((rule) => <Card key={rule.rule_id} className="rule-card"><div className="rule-id">{rule.rule_id}</div><div className="rule-card-body"><div className="rule-card-title"><h3>{rule.category}</h3><Badge className={rule.severity === 'high' ? 'severity-high' : rule.severity === 'medium' ? 'severity-medium' : 'severity-low'}>{rule.severity} risk</Badge></div><p>{rule.description}</p><span>Rule {rule.rule_id} · Playbook v{rule.version ?? '1.0'}</span></div></Card>)}</div>
    <div className="liability-note"><ShieldAlert size={17} /><div><strong>Known rule ambiguity</strong><p>The written playbook sets a 12-month maximum. A separate assignment note describes a 12-month minimum. Shorter caps are flagged for human review; the written maximum is not silently changed.</p></div></div>
  </>
}

function SettingsPage({ demo, email }: { demo: boolean; email?: string }) {
  return <><PageHeading eyebrow="PREFERENCES" title="Settings" description="Manage workspace access and application preferences." />
    <div className="settings-grid"><Card><CardHeader><CardTitle>Account</CardTitle><p className="card-subtitle">Identity for this workspace</p></CardHeader><CardContent><div className="settings-field"><span>Signed in as</span><strong>{demo ? 'Local demo workspace' : email ?? 'Unknown account'}</strong></div><div className="settings-field"><span>Workspace mode</span><Badge className={demo ? 'status-review' : 'status-done'}>{demo ? 'Local demo · browser only' : 'Authenticated'}</Badge></div></CardContent></Card><Card><CardHeader><CardTitle>Privacy & safety</CardTitle><p className="card-subtitle">How contract content is handled</p></CardHeader><CardContent><div className="privacy-row"><LockKeyhole size={18} /><p><strong>Review before sharing</strong><span>Do not upload confidential contracts while using local demo mode. Demo reviews are stored in this browser only.</span></p></div><div className="privacy-row"><Shield size={18} /><p><strong>AI is not legal advice</strong><span>Every suggested change requires human review before it is applied to an export.</span></p></div></CardContent></Card></div>
  </>
}

function PageHeading({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: ReactNode }) {
  return <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-dot" />{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{action}</div>
}

function EmptyReview({ onNew }: { onNew: () => void }) {
  return <div className="empty-table standalone-empty"><div className="empty-icon"><FileCheck2 size={20} /></div><strong>No contract selected</strong><p>Choose a contract from your library or start a new review.</p><Button onClick={onNew}><Plus size={15} /> Start a review</Button></div>
}

function LoadingScreen() {
  return <div className="auth-page"><div className="auth-loading"><span className="spinner" /> Loading your workspace...</div></div>
}

function AuthScreen({ onDemo }: { onDemo: () => void }) {
  const [mode, setMode] = useState<'login' | 'register' | 'reset' | 'resend'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const authRedirectUrl = (import.meta.env.VITE_AUTH_REDIRECT_URL || location.origin).replace(/\/+$/, '')
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setMessage('')
    if (!supabase) { setError('Authentication is not configured. Add the Supabase values to frontend/.env.'); return }
    setBusy(true)
    try {
      if (mode === 'register') {
        const { data, error: authError } = await supabase.auth.signUp({
          email,
          password,
          options: { emailRedirectTo: authRedirectUrl },
        })
        if (authError) throw authError
        setMessage(data.session ? 'Account created.' : 'Check your email to verify your account.')
      } else if (mode === 'resend') {
        const { error: authError } = await supabase.auth.resend({
          type: 'signup',
          email,
          options: { emailRedirectTo: authRedirectUrl },
        })
        if (authError) throw authError
        setMessage('If this account needs verification, a new confirmation email is on its way.')
      } else if (mode === 'reset') {
        const { error: authError } = await supabase.auth.resetPasswordForEmail(email, { redirectTo: `${authRedirectUrl}/reset-password` })
        if (authError) throw authError
        setMessage('If the address is registered, a reset link is on its way.')
      } else {
        const { error: authError } = await supabase.auth.signInWithPassword({ email, password })
        if (authError) throw authError
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Authentication failed.')
    } finally { setBusy(false) }
  }
  const title = mode === 'register' ? 'Create your account' : mode === 'reset' ? 'Reset your password' : mode === 'resend' ? 'Resend verification email' : 'Welcome back'
  const emailOnly = mode === 'reset' || mode === 'resend'
  return <div className="auth-page"><Toaster position="bottom-right" richColors /><div className="auth-brand"><div className="brand-mark"><Shield size={20} strokeWidth={2.5} /></div><div><strong>clauseguard</strong><span>CONTRACT INTELLIGENCE</span></div></div><div className="auth-layout"><div className="auth-story"><div className="eyebrow"><span className="eyebrow-dot" /> BETTER REVIEWS START HERE</div><h1>Bring clarity<br />to every <em>clause.</em></h1><p>Understand contract risk faster with structured playbook checks and decisions your team can trust.</p><div className="auth-proof"><div className="proof-icon"><Shield size={17} /></div><span>Evidence-led findings. Human-approved edits.</span></div></div>
    <Card className="auth-card"><CardHeader><div className="auth-card-icon"><LockKeyhole size={19} /></div><CardTitle>{title}</CardTitle><p className="card-subtitle">{mode === 'reset' ? 'Enter your email and we’ll send a secure reset link.' : mode === 'resend' ? 'Enter your email and we’ll send a fresh confirmation link if it needs verification.' : mode === 'register' ? 'Create a secure workspace account to get started.' : 'Sign in to continue to your workspace.'}</p></CardHeader><CardContent><form onSubmit={(event) => void submit(event)} className="auth-form"><label className="field-label" htmlFor="auth-email">Work email</label><input id="auth-email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@company.com" />{!emailOnly && <><label className="field-label" htmlFor="auth-password">Password</label><input id="auth-password" type="password" autoComplete={mode === 'register' ? 'new-password' : 'current-password'} required minLength={8} value={password} onChange={(event) => setPassword(event.target.value)} placeholder="At least 8 characters" /></>}{error && <div role="alert" className="error-banner">{error}</div>}{message && <div className="success-banner">{message}</div>}<Button className="w-full" size="lg" disabled={busy}>{busy ? 'Please wait...' : mode === 'register' ? 'Create account' : mode === 'reset' ? 'Send reset link' : mode === 'resend' ? 'Resend verification email' : 'Sign in'} <ArrowRight size={16} /></Button></form><div className="auth-switch">{mode === 'login' ? <><button onClick={() => setMode('reset')}>Forgot password?</button><button onClick={() => setMode('resend')}>Resend verification email</button><span>New to ClauseGuard? <button onClick={() => setMode('register')}>Create account</button></span></> : <button onClick={() => setMode('login')}><ArrowLeft size={14} /> Back to sign in</button>}</div>{demoMode && <><div className="auth-divider"><span /> OR <span /></div><Button variant="outline" className="w-full" onClick={onDemo}><Sparkles size={16} /> Explore local demo</Button><p className="demo-disclaimer">Demo data stays in this browser and is separate from signed-in accounts.</p></>}</CardContent></Card>
  </div><div className="auth-footer"><span>© {new Date().getFullYear()} ClauseGuard AI</span><span>AI-assisted review · Not legal advice</span></div></div>
}

function PasswordRecovery({ onComplete }: { onComplete: () => void }) {
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!supabase) { setError('Authentication is not configured.'); return }
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const { error: updateError } = await supabase.auth.updateUser({ password })
      if (updateError) throw updateError
      setMessage('Password updated. Your workspace is ready.')
      window.setTimeout(onComplete, 700)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not update your password.')
    } finally { setBusy(false) }
  }
  return <div className="auth-page"><div className="auth-brand"><div className="brand-mark"><Shield size={20} strokeWidth={2.5} /></div><div><strong>clauseguard</strong><span>CONTRACT INTELLIGENCE</span></div></div><div className="auth-layout"><div className="auth-story"><div className="eyebrow"><span className="eyebrow-dot" /> SECURE ACCOUNT RECOVERY</div><h1>One step<br />back to your <em>work.</em></h1><p>Choose a new password to restore access to your contract workspace.</p></div><Card className="auth-card"><CardHeader><div className="auth-card-icon"><LockKeyhole size={19} /></div><CardTitle>Set a new password</CardTitle><p className="card-subtitle">Use at least eight characters.</p></CardHeader><CardContent><form onSubmit={(event) => void submit(event)} className="auth-form"><label className="field-label" htmlFor="new-password">New password</label><input id="new-password" type="password" autoComplete="new-password" minLength={8} required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="At least 8 characters" />{error && <div role="alert" className="error-banner">{error}</div>}{message && <div className="success-banner">{message}</div>}<Button className="w-full" size="lg" disabled={busy}>{busy ? 'Updating...' : 'Update password'} <ArrowRight size={16} /></Button></form></CardContent></Card></div><div className="auth-footer"><span>© {new Date().getFullYear()} ClauseGuard AI</span><span>AI-assisted review · Not legal advice</span></div></div>
}

export default App
