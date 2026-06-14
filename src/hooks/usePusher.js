/**
 * usePusher — subscribes to a Pusher channel for real-time game events.
 *
 * Events:
 *   - board-update: new cell solve + replacement
 *   - game-over: bingo or timer expiry
 */

import { useEffect, useRef } from 'react'
import Pusher from 'pusher-js'

// Singleton Pusher instance (shared across all hook instances)
let pusherInstance = null

function getPusher() {
  if (!pusherInstance) {
    const key = import.meta.env.VITE_PUSHER_KEY
    const cluster = import.meta.env.VITE_PUSHER_CLUSTER || 'ap2'

    if (!key) {
      console.warn('VITE_PUSHER_KEY not set — real-time updates disabled')
      return null
    }

    pusherInstance = new Pusher(key, { cluster })
  }
  return pusherInstance
}

/**
 * @param {string} sessionId - Game session ID
 * @param {Object} handlers - { 'event-name': callbackFn }
 */
export function usePusherChannel(sessionId, handlers) {
  const handlersRef = useRef(handlers)
  handlersRef.current = handlers

  useEffect(() => {
    if (!sessionId) return

    const pusher = getPusher()
    if (!pusher) return

    const channelName = `game-${sessionId}`
    const channel = pusher.subscribe(channelName)

    // Bind all handlers
    const boundEvents = Object.keys(handlersRef.current)
    for (const event of boundEvents) {
      channel.bind(event, (data) => {
        handlersRef.current[event]?.(data)
      })
    }

    return () => {
      pusher.unsubscribe(channelName)
    }
  }, [sessionId])
}
