/**
 * BingoGrid — renders the NxN bingo board.
 *
 * Each cell shows the current (unsolved) problem. Solved cells
 * are colour-coded by team.
 */

import Cell from './Cell'

export default function BingoGrid({ cells, cardSize }) {
  if (!cells || cells.length === 0) {
    return <div style={styles.empty}>No board data</div>
  }

  // Build a 2D grid from flat cell list
  const grid = Array.from({ length: cardSize }, () =>
    Array.from({ length: cardSize }, () => null)
  )

  for (const cell of cells) {
    if (cell.row < cardSize && cell.col < cardSize) {
      grid[cell.row][cell.col] = cell
    }
  }

  return (
    <div
      style={{
        ...styles.grid,
        gridTemplateColumns: `repeat(${cardSize}, 1fr)`,
      }}
    >
      {grid.flat().map((cell, i) =>
        cell ? (
          <Cell key={cell.id || i} cell={cell} />
        ) : (
          <div key={i} style={styles.emptyCell} />
        )
      )}
    </div>
  )
}

const styles = {
  grid: {
    display: 'grid',
    gap: 6,
    width: '100%',
    maxWidth: 720,
    margin: '0 auto',
  },
  empty: {
    textAlign: 'center',
    color: 'var(--text-muted)',
    padding: 40,
  },
  emptyCell: {
    aspectRatio: '1',
    background: 'rgba(255,255,255,0.02)',
    borderRadius: 'var(--radius-sm)',
    border: '1px solid var(--border-glass)',
  },
}
