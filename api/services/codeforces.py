"""
Codeforces API wrapper with rate-limit awareness and TTL caching.

Public functions:
  - validate_handles(handles) → dict of {input_handle: canonical_handle}
  - fetch_all_submissions(handle, since_ts) → list of submission dicts
  - build_exclusion_set(handles) → set of "contestId+index" strings
  - fetch_problems(min_rating, max_rating) → list of problem dicts
"""

import time
import logging
import httpx

logger = logging.getLogger(__name__)

CF_BASE = "https://codeforces.com/api"
_RATE_LIMIT_SLEEP = 0.3   # seconds between consecutive CF API calls
_MAX_RETRIES = 2

# ---------------------------------------------------------------------------
# Simple TTL cache for problemset (avoids re-fetching within 60s)
# ---------------------------------------------------------------------------
_problem_cache: dict = {"data": None, "ts": 0}
_PROBLEM_CACHE_TTL = 60  # seconds


class CodeforcesAPIError(Exception):
    """Raised when CF API returns status=FAILED or HTTP error."""
    pass


# ---------------------------------------------------------------------------
# Low-level HTTP helper
# ---------------------------------------------------------------------------

def cf_get(endpoint: str, params: dict | None = None) -> dict:
    """
    Call a Codeforces API endpoint.
    Retries once on rate-limit (429 or CF "Call limit exceeded").
    """
    url = f"{CF_BASE}/{endpoint}"
    for attempt in range(_MAX_RETRIES):
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(url, params=params or {})

            if resp.status_code == 429:
                logger.warning("CF rate limit hit, backing off…")
                time.sleep(2 ** attempt)
                continue

            data = resp.json()
            if data.get("status") == "FAILED":
                comment = data.get("comment", "")
                if "limit" in comment.lower():
                    logger.warning("CF call limit exceeded, backing off…")
                    time.sleep(2 ** attempt)
                    continue
                raise CodeforcesAPIError(f"CF API error: {comment}")

            return data

        except httpx.HTTPError as e:
            logger.error(f"HTTP error calling CF: {e}")
            if attempt < _MAX_RETRIES - 1:
                time.sleep(1)
                continue
            raise CodeforcesAPIError(f"HTTP error: {e}")

    raise CodeforcesAPIError("CF API rate limit exceeded after retries")


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------

def validate_handles(handles: list[str]) -> dict[str, str]:
    """
    Validate CF handles and return mapping {input → canonical}.
    Raises CodeforcesAPIError with per-handle details on failure.
    """
    if not handles:
        return {}

    joined = ";".join(handles)
    data = cf_get("user.info", {"handles": joined})

    canonical = {}
    for user_info in data["result"]:
        canonical[user_info["handle"].lower()] = user_info["handle"]

    # Map original inputs to canonical
    result = {}
    for h in handles:
        canon = canonical.get(h.lower())
        if not canon:
            raise CodeforcesAPIError(f"Handle not found: '{h}'")
        result[h] = canon

    return result


def fetch_all_submissions(
    handle: str,
    since_ts: int = 0,
    max_count: int = 500
) -> list[dict]:
    """
    Fetch submission history for a user.
    Stops when submissions are older than since_ts or max_count reached.
    Returns list of submission dicts.
    """
    all_subs: list[dict] = []
    page_size = 100
    start = 1

    while len(all_subs) < max_count:
        time.sleep(_RATE_LIMIT_SLEEP)
        data = cf_get("user.status", {
            "handle": handle,
            "from": start,
            "count": page_size,
        })

        results = data.get("result", [])
        if not results:
            break

        for sub in results:
            if sub.get("creationTimeSeconds", 0) < since_ts:
                return all_subs
            all_subs.append(sub)

        if len(results) < page_size:
            break  # no more pages

        start += page_size

    return all_subs


def build_exclusion_set(handles: list[str]) -> set[str]:
    """
    Build a set of problem IDs (e.g. "1900A") that any user has attempted.
    Used to exclude previously-seen problems from the board.
    """
    exclusion: set[str] = set()

    for handle in handles:
        try:
            subs = fetch_all_submissions(handle, since_ts=0, max_count=500)
            for sub in subs:
                problem = sub.get("problem", {})
                contest_id = problem.get("contestId")
                index = problem.get("index")
                if contest_id and index:
                    exclusion.add(f"{contest_id}{index}")
        except CodeforcesAPIError as e:
            logger.error(f"Failed to fetch submissions for {handle}: {e}")
            # Continue with other handles; partial exclusion is better than none

    return exclusion


def fetch_problems(min_rating: int, max_rating: int) -> list[dict]:
    """
    Fetch CF problems in a rating range.
    Returns list of {id, name, url, rating} dicts.
    Uses a 60s TTL cache for the raw problemset.
    """
    global _problem_cache
    now = time.time()

    # Fetch full problemset if cache is stale
    if _problem_cache["data"] is None or (now - _problem_cache["ts"]) > _PROBLEM_CACHE_TTL:
        data = cf_get("problemset.problems")
        _problem_cache = {"data": data, "ts": now}

    problems = _problem_cache["data"].get("result", {}).get("problems", [])

    filtered = []
    for p in problems:
        rating = p.get("rating")
        if rating is None:
            continue
        if min_rating <= rating <= max_rating:
            tags = p.get("tags", [])
            # Filter out special/interactive problems to ensure standard languages/compilers are available
            if "special" in tags or "interactive" in tags:
                continue
            contest_id = p.get("contestId")
            index = p.get("index", "")
            name = p.get("name", "")
            if contest_id:
                filtered.append({
                    "id": f"{contest_id}{index}",
                    "name": name,
                    "url": f"https://codeforces.com/problemset/problem/{contest_id}/{index}",
                    "rating": rating,
                })

    return filtered
