/**
 * usePoll — triggers POST /api/poll/{sessionId} on a 15s interval.
 *
 * This replaces a server-side background poller since Vercel
 * serverless functions cannot run persistent tasks.
 */

import { useEffect, useRef } from 'react'
import { pollSession } from '../api/client'

/**
 * @param {string} sessionId - Game session ID
 * @param {boolean} active - Whether polling is active (stops on game over)
 * @param {number} intervalMs - Polling interval (default 15000ms)
 */
export function usePoll(sessionId, active = true, intervalMs = 15000) {
  const intervalRef = useRef(null)

  useEffect(() => {
    if (!sessionId || !active) return

    // Immediate first poll
    pollSession(sessionId).catch(console.warn)

    // Set interval for subsequent polls
    intervalRef.current = setInterval(() => {
      pollSession(sessionId).catch(console.warn)
    }, intervalMs)

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current)
      }
    }
  }, [sessionId, active, intervalMs])
}
