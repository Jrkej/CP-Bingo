/**
 * TimerBar — client-side countdown timer.
 *
 * Computes remaining time from (startedAt + duration) - now.
 * Timer is cosmetic — the server is authoritative on game end.
 */

import { useState, useEffect } from 'react'

export default function TimerBar({ startedAt, duration }) {
  const [remaining, setRemaining] = useState(0)

  useEffect(() => {
    function update() {
      const now = Math.floor(Date.now() / 1000)
      const end = startedAt + duration
      setRemaining(Math.max(0, end - now))
    }

    update()
    const interval = setInterval(update, 1000)
    return () => clearInterval(interval)
  }, [startedAt, duration])

  const minutes = Math.floor(remaining / 60)
  const seconds = remaining % 60
  const pct = duration > 0 ? (remaining / duration) * 100 : 0
  const isLow = remaining < 60

  return (
    <div style={styles.container} className="glass-card">
      <div style={styles.textRow}>
        <span style={styles.label}>⏱️</span>
        <span
          style={{
            ...styles.time,
            color: isLow ? 'var(--danger)' : 'var(--text-primary)',
          }}
        >
          {String(minutes).padStart(2, '0')}:{String(seconds).padStart(2, '0')}
        </span>
      </div>
      <div style={styles.barTrack}>
        <div
          style={{
            ...styles.barFill,
            width: `${pct}%`,
            background: isLow
              ? 'var(--danger)'
              : 'var(--gradient-hero)',
          }}
        />
      </div>
    </div>
  )
}

const styles = {
  container: {
    padding: '10px 16px',
    display: 'flex',
    flexDirection: 'column',
    gap: 6,
    minWidth: 160,
  },
  textRow: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
  },
  label: {
    fontSize: 14,
  },
  time: {
    fontFamily: 'var(--font-mono)',
    fontSize: 20,
    fontWeight: 700,
    letterSpacing: '0.05em',
  },
  barTrack: {
    height: 4,
    borderRadius: 2,
    background: 'rgba(255,255,255,0.08)',
    overflow: 'hidden',
  },
  barFill: {
    height: '100%',
    borderRadius: 2,
    transition: 'width 1s linear',
  },
}
