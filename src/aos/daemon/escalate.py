from __future__ import annotations

import re

# When a message mentions file/action intent, the turn hands itself to a
# full agent instead of returning a quick answer.
_ACTION_RE = re.compile(
    r"\b(write|create|save|read|open|list|enumerate|build|make|summarize|"
    r"task|draft|compile|generate|organize)\b",
    re.IGNORECASE,
)
_ESCALATE_LENGTH = 80


def should_escalate(text: str) -> bool:
    """One-surface chat: quick answers stay on the fast path; anything that
    looks like real work escalates to the supervisor."""
    if not text.strip():
        return False
    if len(text) > _ESCALATE_LENGTH:
        return True
    return _ACTION_RE.search(text) is not None
