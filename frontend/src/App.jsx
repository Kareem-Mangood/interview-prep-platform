import { useEffect, useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const PRESET_ROLES = [
  'Data Scientist',
  'Backend Developer',
  'Machine Learning Engineer',
  'Frontend Developer',
  'DevOps Engineer',
]

function formatApiError(errData, fallback = 'Failed to generate questions.') {
  if (!errData) return fallback
  if (typeof errData === 'string') return errData

  const detail = errData.detail ?? errData.message ?? errData
  if (typeof detail === 'string') return detail

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item === 'string') return item
        const field = Array.isArray(item?.loc) ? item.loc[item.loc.length - 1] : null
        return field ? `${field}: ${item.msg}` : item?.msg
      })
      .filter(Boolean)
    return messages.length ? messages.join(' | ') : fallback
  }

  return fallback
}

export default function App() {
  const [activeTab, setActiveTab] = useState('generate')
  const [jobTitle, setJobTitle] = useState('Data Scientist')
  const [count, setCount] = useState(6)
  const [generated, setGenerated] = useState([])
  const [loadingGen, setLoadingGen] = useState(false)
  const [error, setError] = useState('')
  const [generatedJobTitle, setGeneratedJobTitle] = useState('')

  // Saved questions state
  const [saved, setSaved] = useState([])
  const [totalSaved, setTotalSaved] = useState(0)
  const [page, setPage] = useState(1)
  const [filterJobTitle, setFilterJobTitle] = useState('')
  const [filterType, setFilterType] = useState('')
  const [filterDifficulty, setFilterDifficulty] = useState('')
  const [filterFlagged, setFilterFlagged] = useState(false)
  const [editingAnswerId, setEditingAnswerId] = useState(null)
  const [answerDraft, setAnswerDraft] = useState('')

  // Stats state
  const [stats, setStats] = useState(null)

  const handleTabChange = (tab) => {
    setError('')
    setActiveTab(tab)
  }

  const fetchSaved = async (targetPage = page) => {
    const params = new URLSearchParams({ page: targetPage, page_size: 10 })
    const trimmedFilter = filterJobTitle.trim()
    if (trimmedFilter) params.append('job_title', trimmedFilter)
    if (filterType) params.append('type', filterType)
    if (filterDifficulty) params.append('difficulty', filterDifficulty)
    if (filterFlagged) params.append('flagged', 'true')

    try {
      const res = await fetch(`${API_URL}/api/questions?${params}`)
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(
          formatApiError(data, `Failed to load saved questions (${res.status})`)
        )
      }
      setSaved(data?.items || [])
      setTotalSaved(data?.total || 0)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to load saved questions.'
      )
    }
  }

  const fetchStats = async () => {
    try {
      const res = await fetch(`${API_URL}/api/stats`)
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(data, `Failed to load stats (${res.status})`))
      }
      setStats(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load stats.')
    }
  }

  useEffect(() => {
    if (activeTab === 'saved') fetchSaved(page)
    if (activeTab === 'stats') fetchStats()
  }, [activeTab, page, filterJobTitle, filterType, filterDifficulty, filterFlagged])

  const handleGenerate = async (e) => {
    e.preventDefault()
    const trimmed = jobTitle.trim()

    if (!trimmed) {
      setError('Please enter a job title (spaces-only input is not allowed).')
      return
    }

    if (trimmed.length < 2) {
      setError('Job title must be at least 2 characters long.')
      return
    }

    if (trimmed.length > 150) {
      setError('Job title must be at most 150 characters long.')
      return
    }

    setLoadingGen(true)
    setError('')
    setGenerated([])

    try {
      const res = await fetch(`${API_URL}/api/questions/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_title: trimmed, count: Number(count) }),
      })

      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(data, `Generation failed (${res.status})`))
      }

      setGeneratedJobTitle(trimmed)
      setGenerated(data.questions.map((q) => ({ ...q, saved: false })))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unexpected error occurred.')
    } finally {
      setLoadingGen(false)
    }
  }

  const handleSaveQuestion = async (index, q) => {
    const titleToSave = generatedJobTitle || jobTitle.trim()
    try {
      const res = await fetch(`${API_URL}/api/questions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_title: titleToSave,
          type: q.type,
          question: q.question,
        }),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(data, `Save failed (${res.status})`))
      }
      setGenerated((prev) =>
        prev.map((item, i) => (i === index ? { ...item, saved: true } : item))
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save question.')
    }
  }

  const handleUpdateQuestion = async (id, updates) => {
    try {
      const res = await fetch(`${API_URL}/api/questions/${id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(updates),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(data, `Update failed (${res.status})`))
      }
      setSaved((prev) => prev.map((q) => (q.id === id ? data : q)))
      setEditingAnswerId(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update question.')
    }
  }

  const handleDeleteQuestion = async (id) => {
    try {
      const res = await fetch(`${API_URL}/api/questions/${id}`, {
        method: 'DELETE',
      })
      if (!res.ok) {
        const data = await res.json().catch(() => null)
        throw new Error(formatApiError(data, `Delete failed (${res.status})`))
      }
      if (saved.length === 1 && page > 1) {
        setPage((p) => p - 1)
      } else {
        fetchSaved(page)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete question.')
    }
  }

  return (
    <div className="container">
      <header className="header">
        <h1>Interview Prep Platform</h1>
        <p>AI-powered technical &amp; behavioral interview practice with Gemini</p>
        <nav className="tabs">
          <button
            className={activeTab === 'generate' ? 'tab active' : 'tab'}
            onClick={() => handleTabChange('generate')}
          >
            Generate Questions
          </button>
          <button
            className={activeTab === 'saved' ? 'tab active' : 'tab'}
            onClick={() => handleTabChange('saved')}
          >
            Saved Q&amp;A Sets
          </button>
          <button
            className={activeTab === 'stats' ? 'tab active' : 'tab'}
            onClick={() => handleTabChange('stats')}
          >
            Stats
          </button>
        </nav>
      </header>

      {error && (
        <div className="alert error" role="alert">
          <span>{error}</span>
          <button
            type="button"
            className="alert-dismiss"
            onClick={() => setError('')}
            aria-label="Dismiss error"
          >
            ×
          </button>
        </div>
      )}

      {activeTab === 'generate' && (
        <section className="card">
          <form onSubmit={handleGenerate} className="form-row">
            <input
              type="text"
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
              placeholder="Enter job title (e.g., Data Scientist)"
              maxLength={150}
              className="input"
            />
            <select
              value={count}
              onChange={(e) => setCount(e.target.value)}
              className="select"
            >
              <option value={4}>4 Questions</option>
              <option value={6}>6 Questions</option>
              <option value={8}>8 Questions</option>
              <option value={10}>10 Questions</option>
            </select>
            <button type="submit" className="btn primary" disabled={loadingGen}>
              {loadingGen ? 'Generating...' : 'Generate'}
            </button>
          </form>

          <div className="presets">
            {PRESET_ROLES.map((role) => (
              <button
                key={role}
                type="button"
                className="chip"
                onClick={() => setJobTitle(role)}
              >
                {role}
              </button>
            ))}
          </div>

          {loadingGen && (
            <div className="loader">
              <div className="spinner" />
              <span>Gemini is crafting tailored interview questions...</span>
            </div>
          )}

          <div className="list">
            {generated.map((q, idx) => (
              <div key={idx} className="q-card">
                <div className="q-header">
                  <span className={`badge ${q.type}`}>{q.type}</span>
                  <button
                    className={`btn small ${q.saved ? 'saved' : 'outline'}`}
                    disabled={q.saved}
                    onClick={() => handleSaveQuestion(idx, q)}
                  >
                    {q.saved ? 'Saved ✓' : 'Save to Bank'}
                  </button>
                </div>
                <p className="q-text">{q.question}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {activeTab === 'saved' && (
        <section className="card">
          <div className="filters">
            <input
              type="text"
              value={filterJobTitle}
              onChange={(e) => { setFilterJobTitle(e.target.value); setPage(1) }}
              placeholder="Filter by job title..."
              maxLength={150}
              className="input"
            />

            <select
              value={filterType}
              onChange={(e) => { setFilterType(e.target.value); setPage(1) }}
              className="select"
            >
              <option value="">All Types</option>
              <option value="technical">Technical</option>
              <option value="behavioral">Behavioral</option>
            </select>

            <select
              value={filterDifficulty}
              onChange={(e) => { setFilterDifficulty(e.target.value); setPage(1) }}
              className="select"
            >
              <option value="">All Difficulties</option>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>

            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={filterFlagged}
                onChange={(e) => { setFilterFlagged(e.target.checked); setPage(1) }}
              />
              Flagged Only
            </label>
          </div>

          {saved.length === 0 ? (
            <p className="empty">No saved questions yet. Generate and save some!</p>
          ) : (
            <div className="list">
              {saved.map((q) => (
                <div key={q.id} className="q-card">
                  <div className="q-header">
                    <div className="badges">
                      <span className="badge role">{q.job_title}</span>
                      <span className={`badge ${q.type}`}>{q.type}</span>
                    </div>
                    <div className="actions">
                      <select
                        value={q.difficulty || ''}
                        onChange={(e) =>
                          handleUpdateQuestion(q.id, {
                            difficulty: e.target.value || null,
                          })
                        }
                        className="select small"
                      >
                        <option value="">Rate Difficulty</option>
                        <option value="easy">Easy</option>
                        <option value="medium">Medium</option>
                        <option value="hard">Hard</option>
                      </select>
                      <button
                        className={`btn small ${q.is_flagged ? 'flagged' : 'outline'}`}
                        onClick={() =>
                          handleUpdateQuestion(q.id, { is_flagged: !q.is_flagged })
                        }
                      >
                        {q.is_flagged ? '★ Flagged' : '☆ Flag'}
                      </button>
                      <button
                        className="btn small danger"
                        onClick={() => handleDeleteQuestion(q.id)}
                      >
                        Delete
                      </button>
                    </div>
                  </div>

                  <p className="q-text">{q.question}</p>

                  {editingAnswerId === q.id ? (
                    <div className="answer-box">
                      <textarea
                        rows={3}
                        value={answerDraft}
                        onChange={(e) => setAnswerDraft(e.target.value)}
                        placeholder="Write your practice answer or notes..."
                      />
                      <div className="actions">
                        <button
                          className="btn small primary"
                          onClick={() =>
                            handleUpdateQuestion(q.id, { answer: answerDraft })
                          }
                        >
                          Save Notes
                        </button>
                        <button
                          className="btn small outline"
                          onClick={() => setEditingAnswerId(null)}
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="notes-preview">
                      {q.answer ? <p><strong>Notes:</strong> {q.answer}</p> : null}
                      <button
                        className="link-btn"
                        onClick={() => {
                          setEditingAnswerId(q.id)
                          setAnswerDraft(q.answer || '')
                        }}
                      >
                        {q.answer ? 'Edit Notes' : '+ Add Practice Answer / Notes'}
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {totalSaved > 10 && (
            <div className="pagination">
              <button
                className="btn small outline"
                disabled={page === 1}
                onClick={() => setPage((p) => p - 1)}
              >
                Previous
              </button>
              <span>Page {page} of {Math.ceil(totalSaved / 10)}</span>
              <button
                className="btn small outline"
                disabled={page * 10 >= totalSaved}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </button>
            </div>
          )}
        </section>
      )}

      {activeTab === 'stats' && stats && (
        <section className="stats-grid">
          <div className="stat-card">
            <h3>Total Saved</h3>
            <p className="stat-num">{stats.total_questions}</p>
          </div>
          <div className="stat-card">
            <h3>Flagged</h3>
            <p className="stat-num">{stats.flagged_questions}</p>
          </div>
          <div className="stat-card">
            <h3>By Type</h3>
            {Object.entries(stats.by_type || {}).map(([k, v]) => (
              <p key={k}>{k}: <strong>{v}</strong></p>
            ))}
          </div>
          <div className="stat-card">
            <h3>By Difficulty</h3>
            {Object.entries(stats.by_difficulty || {}).map(([k, v]) => (
              <p key={k}>{k}: <strong>{v}</strong></p>
            ))}
          </div>
          <div className="stat-card full">
            <h3>By Job Title</h3>
            {Object.entries(stats.by_job_title || {}).map(([k, v]) => (
              <p key={k}>{k}: <strong>{v}</strong></p>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}