/**
 * WinBanner — overlay shown briefly when a bingo is hit.
 */

export default function WinBanner({ winner, scores }) {
  if (!winner) return null

  const label =
    winner === 'DRAW' ? "It's a Draw!" :
    winner === 'A' ? '🎉 Team A — BINGO!' :
    '🎉 Team B — BINGO!'

  const color =
    winner === 'A' ? 'var(--team-a-light)' :
    winner === 'B' ? 'var(--team-b-light)' :
    'var(--accent)'

  return (
    <div style={styles.overlay}>
      <div style={styles.banner} className="glass-card">
        <h2 style={{ ...styles.text, color }}>{label}</h2>
        <p style={styles.subtext}>
          Team A: {scores?.A ?? 0} — Team B: {scores?.B ?? 0}
        </p>
        <p style={styles.hint}>Redirecting to results…</p>
      </div>
    </div>
  )
}

const styles = {
  overlay: {
    position: 'fixed',
    inset: 0,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    background: 'rgba(0, 0, 0, 0.6)',
    backdropFilter: 'blur(8px)',
    zIndex: 1000,
    animation: 'fadeIn 0.3s ease-out',
  },
  banner: {
    padding: '48px 64px',
    textAlign: 'center',
    animation: 'scaleIn 0.4s ease-out',
  },
  text: {
    fontSize: 36,
    fontWeight: 900,
    marginBottom: 12,
  },
  subtext: {
    fontSize: 18,
    color: 'var(--text-secondary)',
    fontFamily: 'var(--font-mono)',
    marginBottom: 16,
  },
  hint: {
    fontSize: 13,
    color: 'var(--text-muted)',
  },
}
