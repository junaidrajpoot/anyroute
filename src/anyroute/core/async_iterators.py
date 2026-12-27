"""Minimal lifecycle helpers for composed asynchronous iterators."""

import asyncio
from types import TracebackType
from typing import Protocol, override, runtime_checkable


@runtime_checkable
class AsyncCloseable(Protocol):
    """An object whose asynchronous iteration resources can be released."""

    async def aclose(self) -> None: ...


async def try_close_async_iterator(value: object) -> Exception | None:
    """Close ``value`` when supported, returning ordinary cleanup failures.

    Cancellation remains control flow and propagates to the caller. Returning
    ordinary exceptions lets an owner observe cleanup failure without replacing
    the stream outcome that was already established.
    """
    if not isinstance(value, AsyncCloseable):
        return None
    try:
        await value.aclose()
    except Exception as exc:
        return exc
    return None


class GeneratorTaskGroup(asyncio.TaskGroup):
    """A task group that an async generator can hold open across ``yield``.

    Closing such a generator early raises GeneratorExit inside the group. A plain
    TaskGroup wraps it in an exception group, which makes ``aclose()`` fail.
    """

    @override
    async def __aexit__(
        self,
        et: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        try:
            await super().__aexit__(et, exc, tb)
        except BaseExceptionGroup as group:
            if group.exceptions != (exc,) or not isinstance(exc, GeneratorExit):
                raise
            # Children are stopped; let the original GeneratorExit continue.
