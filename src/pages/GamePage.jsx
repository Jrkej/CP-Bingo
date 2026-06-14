/**
 * GamePage — the live bingo board.
 *
 * Fetches board on mount, subscribes to Pusher for real-time updates,
 * and triggers solve-detection polling every 15s.
 */

import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useGame, useGameDispatch } from '../context/GameContext'
import { getBoard } from '../api/client'
import { usePusherChannel } from '../hooks/usePusher'
import { usePoll } from '../hooks/usePoll'
import BingoGrid from '../components/BingoGrid'
import ScoreBoard from '../components/ScoreBoard'
import TimerBar from '../components/TimerBar'
import WinBanner from '../components/WinBanner'

export default function GamePage() {
  const { sessionId } = useParams()
  const navigate = useNavigate()
  const game = useGame()
  const dispatch = useGameDispatch()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const isActive = game.status === 'active'

  // Fetch full board on mount (or reconnect)
  useEffect(() => {
    async function fetchBoard() {
      try {
        const board = await getBoard(sessionId)
        dispatch({ type: 'SET_BOARD', payload: board })
        dispatch({
          type: 'SET_SESSION',
          payload: {
            session_id: sessionId,
            status: board.status,
            started_at: board.started_at,
            duration: board.duration,
            card_size: board.card_size,
          },
        })

        if (board.status === 'finished') {
          navigate(`/result/${sessionId}`, { replace: true })
        }
      } catch (err) {
        setError(err.response?.data?.detail || 'Failed to load board')
      } finally {
        setLoading(false)
      }
    }
    fetchBoard()
  }, [sessionId])

  // Subscribe to Pusher for real-time events
  usePusherChannel(sessionId, {
    'board-update': (data) => {
      dispatch({ type: 'BOARD_UPDATE', payload: data })
    },
    'game-over': (data) => {
      dispatch({ type: 'GAME_OVER', payload: data })
    },
  })

  // Poll for solve detection every 15s
  usePoll(sessionId, isActive)

  // Navigate to result page on game over
  useEffect(() => {
    if (game.status === 'finished' && game.winner) {
      const timer = setTimeout(() => {
        navigate(`/result/${sessionId}`)
      }, 3000) // show WinBanner for 3s then navigate
      return () => clearTimeout(timer)
    }
  }, [game.status, game.winner])

  if (loading) {
    return (
      <div style={styles.center}>
        <div className="pulse" style={styles.loadingDot}>●</div>
        <p style={styles.loadingText}>Loading board…</p>
      </div>
    )
  }

  if (error) {
    return (
      <div style={styles.center}>
        <div style={styles.errorBox}>{error}</div>
        <button onClick={() => navigate('/')} style={styles.backBtn}>
          ← Back to Setup
        </button>
      </div>
    )
  }

  return (
    <div style={styles.container} className="fade-in">
      <header style={styles.header}>
        <h1 style={styles.title}>
          <span style={styles.titleAccent}>CP</span> Bingo
        </h1>
        <TimerBar startedAt={game.startedAt} duration={game.duration} />
      </header>

      <ScoreBoard scores={game.scores} />

      <BingoGrid cells={game.cells} cardSize={game.cardSize} />

      {game.status === 'finished' && (
        <WinBanner winner={game.winner} scores={game.scores} />
      )}
    </div>
  )
}

const styles = {
  container: {
    maxWidth: 900,
    margin: '0 auto',
    padding: '24px 16px',
    display: 'flex',
    flexDirection: 'column',
    gap: 20,
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: 12,
  },
  title: {
    fontSize: 28,
    fontWeight: 800,
    margin: 0,
  },
  titleAccent: {
    background: 'var(--gradient-hero)',
    WebkitBackgroundClip: 'text',
    WebkitTextFillColor: 'transparent',
  },
  center: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: '80vh',
    gap: 16,
  },
  loadingDot: {
    fontSize: 48,
    color: 'var(--accent)',
  },
  loadingText: {
    color: 'var(--text-secondary)',
    fontSize: 16,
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
