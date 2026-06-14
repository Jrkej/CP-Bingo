/**
 * ResultPage — final game results.
 *
 * Shows winner, final scores, and the completed bingo board.
 */

import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { getResult } from '../api/client'
import BingoGrid from '../components/BingoGrid'

export default function ResultPage() {
  const { sessionId } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    async function fetchResult() {
      try {
        const result = await getResult(sessionId)
        setData(result)
      } catch (err) {
        setError(err.response?.data?.detail || 'Failed to load results')
      }
    }
    fetchResult()
  }, [sessionId])

  if (error) {
    return (
      <div style={styles.center}>
        <div style={styles.errorBox}>{error}</div>
        <button onClick={() => navigate('/')} style={styles.backBtn}>
          ← New Game
        </button>
      </div>
    )
  }

  if (!data) {
    return (
      <div style={styles.center}>
        <span className="pulse" style={{ fontSize: 48, color: 'var(--accent)' }}>●</span>
        <p style={{ color: 'var(--text-secondary)' }}>Loading results…</p>
      </div>
    )
  }

  const winnerLabel =
    data.winner === 'DRAW' ? "It's a Draw!" :
    data.winner === 'A' ? '🏆 Team A Wins!' :
    '🏆 Team B Wins!'

  const winnerColor =
    data.winner === 'A' ? 'var(--team-a-light)' :
    data.winner === 'B' ? 'var(--team-b-light)' :
    'var(--accent)'

  // Guess card size from cells
  const cardSize = data.cells.length > 0
    ? Math.max(...data.cells.map(c => c.row)) + 1
    : 5

  return (
    <div style={styles.container} className="fade-in">
      {/* Winner banner */}
      <div style={styles.banner} className="glass-card">
        <h1 style={{ ...styles.winText, color: winnerColor }}>{winnerLabel}</h1>
        <div style={styles.scoreRow}>
          <div style={styles.scoreBlock}>
            <span style={{ ...styles.scoreTeam, color: 'var(--team-a-light)' }}>Team A</span>
            <span style={styles.scoreNum}>{data.scores.A ?? 0}</span>
          </div>
          <div style={styles.vs}>vs</div>
          <div style={styles.scoreBlock}>
            <span style={{ ...styles.scoreTeam, color: 'var(--team-b-light)' }}>Team B</span>
            <span style={styles.scoreNum}>{data.scores.B ?? 0}</span>
          </div>
        </div>
      </div>

      {/* Final board */}
      <h2 style={styles.sectionTitle}>Final Board</h2>
      <BingoGrid cells={data.cells} cardSize={cardSize} />

      {/* Actions */}
      <div style={styles.actions}>
        <button onClick={() => navigate('/')} style={styles.newGameBtn}>
          🎮 New Game
        </button>
      </div>
    </div>
  )
}

const styles = {
  container: {
    maxWidth: 900,
    margin: '0 auto',
    padding: '32px 16px',
    display: 'flex',
    flexDirection: 'column',
    gap: 24,
  },
  center: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: '80vh',
    gap: 16,
  },
  banner: {
    padding: '40px 32px',
    textAlign: 'center',
    animation: 'scaleIn 0.5s ease-out',
  },
  winText: {
    fontSize: 40,
    fontWeight: 900,
    marginBottom: 24,
  },
  scoreRow: {
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 40,
  },
  scoreBlock: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    gap: 4,
  },
  scoreTeam: {
    fontSize: 14,
    fontWeight: 600,
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
  },
  scoreNum: {
    fontSize: 48,
    fontWeight: 900,
    fontFamily: 'var(--font-mono)',
    color: 'var(--text-primary)',
  },
  vs: {
    fontSize: 20,
    color: 'var(--text-muted)',
    fontWeight: 700,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: 700,
    color: 'var(--text-secondary)',
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
    textAlign: 'center',
  },
  actions: {
    display: 'flex',
    justifyContent: 'center',
    paddingTop: 16,
  },
  newGameBtn: {
    background: 'var(--gradient-hero)',
    border: 'none',
    borderRadius: 'var(--radius-md)',
    padding: '14px 32px',
    color: '#fff',
    fontSize: 16,
    fontWeight: 700,
    boxShadow: '0 4px 20px rgba(99, 102, 241, 0.4)',
    transition: 'opacity 0.2s',
  },
  errorBox: {
    background: 'rgba(239, 68, 68, 0.15)',
    border: '1px solid rgba(239, 68, 68, 0.3)',
    borderRadius: 'var(--radius-md)',
    padding: '16px 24px',
    color: '#fca5a5',
    maxWidth: 400,
    textAlign: 'center',
  },
  backBtn: {
    background: 'none',
    border: '1px solid var(--border-glass)',
    borderRadius: 'var(--radius-sm)',
    padding: '8px 16px',
    color: 'var(--text-secondary)',
    fontSize: 14,
  },
}
