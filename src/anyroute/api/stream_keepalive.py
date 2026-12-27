"""Keep a waiting client connected while a model is still silent."""

import asyncio
from collections.abc import AsyncIterator

from anyroute.core.async_iterators import try_close_async_iterator


class KeepaliveStream(AsyncIterator[str]):
    """Repeat ``keepalive`` whenever ``body`` stays silent for ``interval`` seconds.

    One task owns every read, because a provider stream may hold task-bound
    resources. It reads only on demand: the body never runs ahead of the client.
    """

    def __init__(
        self, body: AsyncIterator[str], *, keepalive: str, interval: float
    ) -> None:
        self.body = body
        self._keepalive = keepalive
        self._interval = interval
        self._wanted: asyncio.Queue[asyncio.Future[str]] = asyncio.Queue()
        self._pending: asyncio.Future[str] | None = None
        self._reader: asyncio.Task[None] | None = None
        self._stopped = False
        self._closed = False
        self._close_error: BaseException | None = None

    def __aiter__(self) -> KeepaliveStream:
        return self

    async def __anext__(self) -> str:
        if self._stopped:
            raise StopAsyncIteration
        if self._reader is None:
            self._reader = asyncio.create_task(self._read(), name="ar-stream-reader")
        if self._pending is None:
            self._pending = asyncio.get_running_loop().create_future()
            self._wanted.put_nowait(self._pending)
        # Unlike a timeout, this leaves the read running when time is up.
        try:
            done, _ = await asyncio.wait((self._pending,), timeout=self._interval)
        except asyncio.CancelledError:
            # The client is gone: stop the provider now, not at cleanup.
            await self._stop()
            raise
        if not done:
            return self._keepalive
        result, self._pending = self._pending, None
        return result.result()

    async def _read(self) -> None:
        while True:
            wanted = await self._wanted.get()
            try:
                chunk = await anext(self.body)
            except asyncio.CancelledError:
                wanted.cancel()
                raise
            except BaseException as exc:
                wanted.set_exception(exc)
                return
            wanted.set_result(chunk)

    async def _stop(self) -> None:
        """End the read and the body. A read may not have reached the body yet."""
        if self._stopped:
            return
        self._stopped = True
        if self._reader is not None:
            await cancel_and_settle(self._reader)
        pending, self._pending = self._pending, None
        if pending is not None and pending.done() and not pending.cancelled():
            pending.exception()  # Nobody is left to receive it.
        self._close_error = await try_close_async_iterator(self.body)

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self._stop()
        if self._close_error is not None:
            raise self._close_error


async def cancel_and_settle(task: asyncio.Task[object]) -> None:
    """Stop a task and wait for it, leaving its outcome to nobody."""
    task.cancel()
    await asyncio.wait((task,))
    if not task.cancelled():
        task.exception()
