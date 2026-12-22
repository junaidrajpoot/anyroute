"""Whether the model being tried has another model behind it in its chain.

A provider normally retries a rate limit or overload with backoff. When the
fallback chain has a next model, that wait is wasted: the next model should
take over at once, and the busy one is tried again on a later request.
"""

from collections.abc import Awaitable
from contextvars import ContextVar

_HAS_NEXT_MODEL: ContextVar[bool] = ContextVar("has_next_model", default=False)


def next_model_waiting() -> bool:
    """True while the model being tried has a successor in its chain."""
    return _HAS_NEXT_MODEL.get()


async def with_next_model[T](has_next: bool, awaitable: Awaitable[T]) -> T:
    """Await ``awaitable`` with :func:`next_model_waiting` set to ``has_next``.

    An outer ``True`` stays in force: a caller testing a single model also wants
    its refusal at once.
    """
    token = _HAS_NEXT_MODEL.set(has_next or _HAS_NEXT_MODEL.get())
    try:
        return await awaitable
    finally:
        _HAS_NEXT_MODEL.reset(token)
