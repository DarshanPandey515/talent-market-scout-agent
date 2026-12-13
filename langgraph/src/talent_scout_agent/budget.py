import time
from contextvars import ContextVar

execution_deadline: ContextVar[float | None] = ContextVar(
    "execution_deadline", default=None
)


def remaining_seconds() -> float:
    deadline = execution_deadline.get()
    if deadline is None:
        return 90.0
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Run execution deadline exceeded")
    return remaining
