from __future__ import annotations

import os
import secrets
import string

_ALPHABET = string.ascii_letters + string.digits


def new_id(size: int = 16) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(size))


def new_session_id() -> str:
    return f"ses_{new_id()}"


def new_message_id() -> str:
    return f"msg_{new_id()}"


def new_event_id() -> str:
    return f"evt_{new_id()}"


def new_approval_id() -> str:
    return f"apr_{new_id()}"


def new_fact_id() -> str:
    return f"fac_{new_id()}"
