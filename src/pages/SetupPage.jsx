/**
 * SetupPage — game session creation form.
 *
 * Collects: team handles, rating, card size, duration.
 * Two-phase flow: create → build → navigate to /game/{id}.
 */

import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useGameDispatch } from '../context/GameContext'
import { createSession, buildSession } from '../api/client'

const RATINGS = Array.from({ length: 28 }, (_, i) => 800 + i * 100)
const DURATIONS = [
  { label: '10 min', value: 600 },
  { label: '15 min', value: 900 },
  { label: '20 min', value: 1200 },
  { label: '30 min', value: 1800 },
  { label: '45 min', value: 2700 },
  { label: '60 min', value: 3600 },
]

export default function SetupPage() {
  const navigate = useNavigate()
  const dispatch = useGameDispatch()

  const [teamA, setTeamA] = useState('')
  const [teamB, setTeamB] = useState('')
  const [rating, setRating] = useState(1200)
  const [cardSize, setCardSize] = useState(5)
  const [duration, setDuration] = useState(1800)
  const [loading, setLoading] = useState(false)
  const [loadingMsg, setLoadingMsg] = useState('')
  const [error, setError] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')

    const handlesA = teamA.split(',').map(h => h.trim()).filter(Boolean)
    const handlesB = teamB.split(',').map(h => h.trim()).filter(Boolean)

    if (handlesA.length === 0 || handlesB.length === 0) {
      setError('Each team needs at least one player')
      return
    }

    try {
      setLoading(true)

      // Phase 1: create session skeleton
      setLoadingMsg('Creating session…')
      const { session_id } = await createSession({
        team_a: handlesA,
        team_b: handlesB,
        rating,
        card_size: cardSize,
        duration,
      })

      // Phase 2: build pool + board (may take a while)
      setLoadingMsg('Fetching Codeforces data & building board…')
      const board = await buildSession(session_id)

      dispatch({ type: 'SET_BOARD', payload: board })
      dispatch({
        type: 'SET_SESSION',
        payload: {
          session_id,
          status: 'active',
          team_a: handlesA,
          team_b: handlesB,
          rating,
          card_size: cardSize,
          duration,
          started_at: board.started_at,
        },
      })

      navigate(`/game/${session_id}`)
    } catch (err) {
      const msg = err.response?.data?.detail || err.message
      setError(msg)
    } finally {
      setLoading(false)
      setLoadingMsg('')
    }
  }

  return (
    <div style={styles.container}>
      <div style={styles.hero}>
        <h1 style={styles.title}>
          <span style={styles.titleAccent}>CP</span> Bingo
        </h1>
        <p style={styles.subtitle}>
          Race to solve Codeforces problems on a bingo card. First team to complete a line wins!
        </p>
      </div>

      <form onSubmit={handleSubmit} style={styles.form} className="glass-card fade-in">
        <div style={styles.formGrid}>
          {/* Team A */}
          <div style={styles.field}>
            <label style={{ ...styles.label, color: 'var(--team-a-light)' }}>
              ⚔️ Team A — Handles
            </label>
            <textarea
              id="team-a-input"
              value={teamA}
              onChange={e => setTeamA(e.target.value)}
              placeholder="tourist, jiangly, ecnerwala"
              style={styles.textarea}
              rows={2}
              disabled={loading}
            />
          </div>

          {/* Team B */}
          <div style={styles.field}>
            <label style={{ ...styles.label, color: 'var(--team-b-light)' }}>
              🛡️ Team B — Handles
            </label>
            <textarea
              id="team-b-input"
              value={teamB}
              onChange={e => setTeamB(e.target.value)}
              placeholder="Um_nik, Benq, maroonrk"
              style={styles.textarea}
              rows={2}
              disabled={loading}
            />
          </div>

          {/* Rating */}
          <div style={styles.field}>
            <label style={styles.label}>📊 Problem Rating</label>
            <select
              id="rating-select"
              value={rating}
              onChange={e => setRating(Number(e.target.value))}
              style={styles.select}
              disabled={loading}
            >
              {RATINGS.map(r => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </div>

          {/* Card Size */}
          <div style={styles.field}>
            <label style={styles.label}>🎯 Card Size</label>
            <div style={styles.sizeButtons}>
              {[3, 4, 5].map(s => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setCardSize(s)}
                  style={{
                    ...styles.sizeBtn,
                    ...(cardSize === s ? styles.sizeBtnActive : {}),
                  }}
                  disabled={loading}
                >
                  {s}×{s}
                </button>
              ))}
            </div>
          </div>

          {/* Duration */}
          <div style={styles.field}>
            <label style={styles.label}>⏱️ Duration</label>
            <select
              id="duration-select"
              value={duration}
              onChange={e => setDuration(Number(e.target.value))}
              style={styles.select}
              disabled={loading}
            >
              {DURATIONS.map(d => (
                <option key={d.value} value={d.value}>{d.label}</option>
              ))}
            </select>
          </div>
        </div>

        {error && <div style={styles.error}>{error}</div>}

        <button
          id="start-game-btn"
          type="submit"
          style={styles.submitBtn}
          disabled={loading}
        >
          {loading ? (
            <span style={styles.loadingText}>
              <span className="pulse">●</span> {loadingMsg}
            </span>
          ) : (
            '🚀 Start Game'
          )}
        </button>
      </form>
    </div>
  )
}

const styles = {
  container: {
    maxWidth: 680,
    margin: '0 auto',
    padding: '48px 24px',
    display: 'flex',
    flexDirection: 'column',
    gap: 32,
  },
  hero: {
    textAlign: 'center',
  },
  title: {
    fontSize: 48,
    fontWeight: 900,
    letterSpacing: '-0.03em',
    marginBottom: 8,
  },
  titleAccent: {
    background: 'var(--gradient-hero)',
    WebkitBackgroundClip: 'text',
    WebkitTextFillColor: 'transparent',
  },
  subtitle: {
    fontSize: 16,
    color: 'var(--text-secondary)',
    maxWidth: 420,
    margin: '0 auto',
  },
  form: {
    padding: 32,
    display: 'flex',
    flexDirection: 'column',
    gap: 24,
  },
  formGrid: {
    display: 'flex',
    flexDirection: 'column',
    gap: 20,
  },
  field: {
    display: 'flex',
    flexDirection: 'column',
    gap: 6,
  },
  label: {
    fontSize: 13,
    fontWeight: 600,
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
    color: 'var(--text-secondary)',
  },
  textarea: {
    background: 'rgba(255,255,255,0.05)',
    border: '1px solid var(--border-glass)',
    borderRadius: 'var(--radius-sm)',
    padding: '10px 14px',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    fontSize: 14,
    resize: 'vertical',
    outline: 'none',
    transition: 'border-color 0.2s',
  },
  select: {
    background: 'rgba(255,255,255,0.05)',
    border: '1px solid var(--border-glass)',
    borderRadius: 'var(--radius-sm)',
    padding: '10px 14px',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-sans)',
    fontSize: 14,
    outline: 'none',
    cursor: 'pointer',
  },
  sizeButtons: {
    display: 'flex',
    gap: 8,
  },
  sizeBtn: {
    flex: 1,
    padding: '10px 0',
    borderRadius: 'var(--radius-sm)',
    border: '1px solid var(--border-glass)',
    background: 'rgba(255,255,255,0.05)',
    color: 'var(--text-secondary)',
    fontWeight: 600,
    fontSize: 14,
    transition: 'all 0.2s',
  },
  sizeBtnActive: {
    background: 'var(--team-a)',
    borderColor: 'var(--team-a)',
    color: '#fff',
    boxShadow: 'var(--shadow-glow-a)',
  },
  error: {
    background: 'rgba(239, 68, 68, 0.15)',
    border: '1px solid rgba(239, 68, 68, 0.3)',
    borderRadius: 'var(--radius-sm)',
    padding: '10px 14px',
    color: '#fca5a5',
    fontSize: 13,
  },
  submitBtn: {
    background: 'var(--gradient-hero)',
    border: 'none',
    borderRadius: 'var(--radius-md)',
    padding: '14px 28px',
    color: '#fff',
    fontSize: 16,
    fontWeight: 700,
    letterSpacing: '0.02em',
    transition: 'opacity 0.2s, transform 0.2s',
    boxShadow: '0 4px 20px rgba(99, 102, 241, 0.4)',
  },
  loadingText: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
}
