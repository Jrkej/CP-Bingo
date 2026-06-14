"""
Pusher Service — publishes real-time events to connected game clients.

Uses Pusher Channels as a WebSocket abstraction since Vercel serverless
cannot maintain native WebSocket connections.

Events:
  - board-update: cell solved + replacement placed
  - game-over: bingo or timer expiry
"""

import os
import logging

logger = logging.getLogger(__name__)

# Lazy-init Pusher client (only when needed, avoids import errors when
# env vars are missing in dev/test)
_client = None


def _get_client():
    global _client
    if _client is None:
        try:
            import pusher
            _client = pusher.Pusher(
                app_id=os.environ["PUSHER_APP_ID"],
                key=os.environ["PUSHER_KEY"],
                secret=os.environ["PUSHER_SECRET"],
                cluster=os.environ.get("PUSHER_CLUSTER", "ap2"),
                ssl=True,
            )
        except (KeyError, ImportError) as e:
            logger.warning(f"Pusher not configured: {e}. Events will be logged only.")
            return None
    return _client


def push_board_update(session_id: str, cells: list, scores: dict):
    """Push a board update event to all clients watching this session."""
    payload = {"cells": cells, "scores": scores}

    client = _get_client()
    if client:
        try:
            client.trigger(f"game-{session_id}", "board-update", payload)
        except Exception as e:
            logger.error(f"Failed to push board-update: {e}")
    else:
        logger.info(f"[mock-push] board-update for {session_id}: {scores}")


def push_game_over(session_id: str, winner: str, scores: dict):
    """Push a game-over event to all clients watching this session."""
    payload = {"winner": winner, "scores": scores}

    client = _get_client()
    if client:
        try:
            client.trigger(f"game-{session_id}", "game-over", payload)
        except Exception as e:
            logger.error(f"Failed to push game-over: {e}")
    else:
        logger.info(f"[mock-push] game-over for {session_id}: winner={winner}")
