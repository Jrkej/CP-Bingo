import { Routes, Route } from 'react-router-dom'
import { GameProvider } from './context/GameContext'
import SetupPage from './pages/SetupPage'
import GamePage from './pages/GamePage'
import ResultPage from './pages/ResultPage'

export default function App() {
  return (
    <GameProvider>
      <Routes>
        <Route path="/" element={<SetupPage />} />
        <Route path="/game/:sessionId" element={<GamePage />} />
        <Route path="/result/:sessionId" element={<ResultPage />} />
      </Routes>
    </GameProvider>
  )
}
