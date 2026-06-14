/**
 * Cell — a single cell in the bingo grid.
 *
 * Shows problem name, rating badge, and solver info.
 * Colour-coded: Team A (indigo), Team B (amber), unsolved (glass).
 * Problem link opens in a new tab.
 */

export default function Cell({ cell }) {
  const isSolved = !!cell.solved_by
  const isTeamA = cell.team === 'A'
  const isTeamB = cell.team === 'B'

  const bgStyle = isSolved
    ? {
        background: isTeamA
          ? 'linear-gradient(135deg, rgba(99,102,241,0.25) 0%, rgba(99,102,241,0.1) 100%)'
          : 'linear-gradient(135deg, rgba(245,158,11,0.25) 0%, rgba(245,158,11,0.1) 100%)',
        borderColor: isTeamA
          ? 'rgba(99,102,241,0.4)'
          : 'rgba(245,158,11,0.4)',
        boxShadow: isTeamA
          ? '0 0 12px rgba(99,102,241,0.2)'
          : '0 0 12px rgba(245,158,11,0.2)',
      }
    : {}

  return (
    <a
      href={cell.problem_url}
      target="_blank"
      rel="noopener noreferrer"
      style={{ ...styles.cell, ...bgStyle }}
      className="glow-hover"
      title={`${cell.problem_id}: ${cell.problem_name}${isSolved ? ` — solved by ${cell.solved_by}` : ''}`}
    >
      {/* Rating badge */}
      <span style={styles.ratingBadge}>{cell.rating}</span>

      {/* Problem name (truncated) */}
      <span style={styles.name}>
        {cell.problem_name.length > 22
          ? cell.problem_name.slice(0, 20) + '…'
          : cell.problem_name}
      </span>

      {/* Problem ID */}
      <span style={styles.problemId}>{cell.problem_id}</span>

      {/* Solver info */}
      {isSolved && (
        <span
          style={{
            ...styles.solver,
            color: isTeamA ? 'var(--team-a-light)' : 'var(--team-b-light)',
          }}
        >
          ✓ {cell.solved_by}
        </span>
      )}
    </a>
  )
}

const styles = {
  cell: {
    aspectRatio: '1',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
    padding: 8,
    borderRadius: 'var(--radius-sm)',
    border: '1px solid var(--border-glass)',
    background: 'var(--bg-glass)',
    textDecoration: 'none',
    color: 'var(--text-primary)',
    transition: 'all 0.3s ease',
    position: 'relative',
    overflow: 'hidden',
    minHeight: 0,
  },
  ratingBadge: {
    fontSize: 11,
    fontWeight: 700,
    fontFamily: 'var(--font-mono)',
    padding: '2px 8px',
    borderRadius: 99,
    background: 'rgba(255,255,255,0.08)',
    color: 'var(--text-secondary)',
  },
  name: {
    fontSize: 11,
    fontWeight: 500,
    textAlign: 'center',
    lineHeight: 1.3,
    color: 'var(--text-primary)',
    wordBreak: 'break-word',
  },
  problemId: {
    fontSize: 10,
    fontFamily: 'var(--font-mono)',
    color: 'var(--text-muted)',
  },
  solver: {
    fontSize: 10,
    fontWeight: 600,
    fontFamily: 'var(--font-mono)',
    marginTop: 2,
  },
}
