/**
 * ScoreBoard — shows team scores side by side.
 */

export default function ScoreBoard({ scores }) {
  return (
    <div style={styles.container} className="glass-card">
      {/* Team A */}
      <div style={styles.team}>
        <div style={{ ...styles.indicator, background: 'var(--gradient-team-a)' }} />
        <span style={{ ...styles.label, color: 'var(--team-a-light)' }}>Team A</span>
        <span style={styles.score}>{scores?.A ?? 0}</span>
      </div>

      <div style={styles.divider} />

      {/* Team B */}
      <div style={styles.team}>
        <div style={{ ...styles.indicator, background: 'var(--gradient-team-b)' }} />
        <span style={{ ...styles.label, color: 'var(--team-b-light)' }}>Team B</span>
        <span style={styles.score}>{scores?.B ?? 0}</span>
      </div>
    </div>
  )
}

const styles = {
  container: {
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 32,
    padding: '14px 32px',
    maxWidth: 400,
    margin: '0 auto',
  },
  team: {
    display: 'flex',
    alignItems: 'center',
    gap: 10,
  },
  indicator: {
    width: 10,
    height: 10,
    borderRadius: '50%',
  },
  label: {
    fontSize: 13,
    fontWeight: 600,
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
  },
  score: {
    fontSize: 28,
    fontWeight: 900,
    fontFamily: 'var(--font-mono)',
    color: 'var(--text-primary)',
  },
  divider: {
    width: 1,
    height: 40,
    background: 'var(--border-glass)',
  },
}
