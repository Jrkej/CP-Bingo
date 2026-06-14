/**
 * GameContext — global game state managed with useReducer.
 *
 * Stores:
 *   - session metadata (id, status, teams, timer info)
 *   - board cells
 *   - scores
 *   - game result
 *
 * Actions are dispatched from REST responses and Pusher events.
 */

import { createContext, useContext, useReducer } from 'react'

const GameContext = createContext(null)
const GameDispatchContext = createContext(null)

const initialState = {
  sessionId: null,
  status: null,        // initializing | active | finished
  teamA: [],
  teamB: [],
  rating: 1200,
  cardSize: 5,
  duration: 1800,
  startedAt: 0,
  cells: [],
  scores: { A: 0, B: 0 },
  winner: null,
}

function gameReducer(state, action) {
  switch (action.type) {
    case 'SET_SESSION':
      return {
        ...state,
        sessionId: action.payload.session_id || action.payload.sessionId,
        status: action.payload.status,
        teamA: action.payload.team_a || state.teamA,
        teamB: action.payload.team_b || state.teamB,
        rating: action.payload.rating ?? state.rating,
        cardSize: action.payload.card_size ?? action.payload.cardSize ?? state.cardSize,
        duration: action.payload.duration ?? state.duration,
        startedAt: action.payload.started_at ?? action.payload.startedAt ?? state.startedAt,
      }

    case 'SET_BOARD':
      return {
        ...state,
        cells: action.payload.cells || [],
        scores: action.payload.scores || state.scores,
        status: action.payload.status || state.status,
        startedAt: action.payload.started_at ?? action.payload.startedAt ?? state.startedAt,
        duration: action.payload.duration ?? state.duration,
        cardSize: action.payload.card_size ?? action.payload.cardSize ?? state.cardSize,
      }

    case 'BOARD_UPDATE':
      return {
        ...state,
        cells: action.payload.cells || state.cells,
        scores: action.payload.scores || state.scores,
      }

    case 'GAME_OVER':
      return {
        ...state,
        status: 'finished',
        winner: action.payload.winner,
        scores: action.payload.scores || state.scores,
      }

    case 'RESET':
      return { ...initialState }

    default:
      return state
  }
}

export function GameProvider({ children }) {
  const [state, dispatch] = useReducer(gameReducer, initialState)

  return (
    <GameContext.Provider value={state}>
      <GameDispatchContext.Provider value={dispatch}>
        {children}
      </GameDispatchContext.Provider>
    </GameContext.Provider>
  )
}

export function useGame() {
  return useContext(GameContext)
}

export function useGameDispatch() {
  return useContext(GameDispatchContext)
}
