"""A silent model must not look like a dead gateway to Claude clients."""

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator

import pytest
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.responses import Response

from anyroute.api.response_streams import (
    ANTHROPIC_PING_FRAME,
    ManagedStreamingResponse,
    anthropic_sse_streaming_response,
    terminal_execution_error_response,
)
from anyroute.api.stream_keepalive import KeepaliveStream
from anyroute.core.anthropic import anthropic_failure_payload
from anyroute.core.anthropic.sse import parse_sse_text
from anyroute.core.failures import ExecutionFailure, FailureKind
from tests.stream_packets import packets

INTERVAL = 0.02
START = 'event: message_start\ndata: {"type":"message_start","message":{}}\n\n'
BLOCK = (
    'event: content_block_start\ndata: {"type":"content_block_start","index":0,'
    '"content_block":{"type":"text","text":""}}\n\n'
)
TEXT = (
    'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,'
    '"delta":{"type":"text_delta","text":"hi"}}\n\n'
)


def _overloaded() -> ExecutionFailure:
    return ExecutionFailure(
        kind=FailureKind.OVERLOADED,
        status_code=529,
        message="all models are busy",
        retryable=True,
    )


def _error_response(exc: BaseException) -> JSONResponse:
    failure = exc if isinstance(exc, ExecutionFailure) else _overloaded()
    return terminal_execution_error_response(
        status_code=failure.status_code, content=anthropic_failure_payload(failure)
    )


async def _respond(
    body: AsyncIterator[str], *, keepalive_seconds: float = INTERVAL
) -> Response:
    return await anthropic_sse_streaming_response(
        packets(body),
        pre_start_error_response=_error_response,
        request_id="req_keepalive",
        keepalive_seconds=keepalive_seconds,
    )


async def _events(response: Response) -> list[str]:
    assert isinstance(response, StreamingResponse)
    text = "".join([str(chunk) async for chunk in response.body_iterator])
    return [event.event or "" for event in parse_sse_text(text)]


@pytest.mark.asyncio
async def test_slow_first_chunk_is_covered_by_pings() -> None:
    async def body() -> AsyncGenerator[str]:
        await asyncio.sleep(INTERVAL * 5)
        for frame in (START, BLOCK, TEXT):
            yield frame

    events = await _events(await _respond(body()))

    assert events[:2] == ["ping", "ping"]
    assert [event for event in events if event != "ping"][:3] == [
        "message_start",
        "content_block_start",
        "content_block_delta",
    ]


@pytest.mark.asyncio
async def test_silence_in_the_middle_of_a_reply_is_covered_by_pings() -> None:
    async def body() -> AsyncGenerator[str]:
        for frame in (START, BLOCK, TEXT):
            yield frame
        await asyncio.sleep(INTERVAL * 5)
        yield TEXT

    events = await _events(await _respond(body()))

    first = events.index("content_block_delta")
    last = len(events) - 1 - events[::-1].index("content_block_delta")
    assert first < last
    assert "ping" in events[first:last]


@pytest.mark.asyncio
async def test_fast_reply_has_no_pings() -> None:
    async def body() -> AsyncGenerator[str]:
        for frame in (START, BLOCK, TEXT):
            yield frame

    assert "ping" not in await _events(await _respond(body(), keepalive_seconds=5))


@pytest.mark.asyncio
async def test_quick_failure_keeps_its_http_status() -> None:
    async def body() -> AsyncGenerator[str]:
        raise _overloaded()
        yield START

    response = await _respond(body(), keepalive_seconds=5)

    assert isinstance(response, JSONResponse)
    assert response.status_code == 529


@pytest.mark.asyncio
@pytest.mark.parametrize("fails", [True, False], ids=["failure", "empty"])
async def test_late_failure_becomes_one_error_event(fails: bool) -> None:
    async def body() -> AsyncGenerator[str]:
        await asyncio.sleep(INTERVAL * 3)
        if fails:
            raise _overloaded()
        return
        yield START

    response = await _respond(body())

    assert isinstance(response, StreamingResponse)
    text = "".join([str(chunk) async for chunk in response.body_iterator])
    events = parse_sse_text(text)
    assert {event.event for event in events[:-1]} == {"ping"}
    assert events[-1].event == "error"
    assert events[-1].data["error"] == {
        "type": "overloaded_error",
        "message": "all models are busy",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("reads", [0, 1, 3])
async def test_disconnect_while_waiting_stops_the_provider(reads: int) -> None:
    closed = asyncio.Event()

    async def body() -> AsyncGenerator[str]:
        try:
            await asyncio.Event().wait()
            yield START
        finally:
            closed.set()

    response = await _respond(body())
    assert isinstance(response, ManagedStreamingResponse)
    iterator = aiter(response.body_iterator)
    for _ in range(reads):
        assert await anext(iterator) == ANTHROPIC_PING_FRAME

    await asyncio.wait_for(response.aclose(), timeout=1)

    assert closed.is_set()


@pytest.mark.asyncio
async def test_cancelled_request_stops_the_first_read() -> None:
    closed = asyncio.Event()

    async def body() -> AsyncGenerator[str]:
        try:
            await asyncio.Event().wait()
            yield START
        finally:
            closed.set()

    task = asyncio.create_task(_respond(body(), keepalive_seconds=5))
    await asyncio.sleep(INTERVAL)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert closed.is_set()


@pytest.mark.asyncio
async def test_reads_stay_on_demand_and_in_one_task() -> None:
    readers: set[asyncio.Task[object] | None] = set()
    produced = 0

    async def body() -> AsyncGenerator[str]:
        nonlocal produced
        for _ in range(3):
            readers.add(asyncio.current_task())
            produced += 1
            yield TEXT

    stream = KeepaliveStream(body(), keepalive="ping", interval=5)
    await anext(stream)
    await asyncio.sleep(0)
    assert produced == 1
    assert [chunk async for chunk in stream] == [TEXT, TEXT]
    assert len(readers) == 1
    await stream.aclose()


@pytest.mark.asyncio
async def test_cancelled_read_stops_the_body_before_cleanup() -> None:
    closed = asyncio.Event()

    async def body() -> AsyncGenerator[str]:
        try:
            yield TEXT
            await asyncio.Event().wait()
        finally:
            closed.set()

    stream = KeepaliveStream(body(), keepalive="ping", interval=5)
    assert await anext(stream) == TEXT
    read = asyncio.ensure_future(anext(stream))
    await asyncio.sleep(INTERVAL)
    read.cancel()
    with pytest.raises(asyncio.CancelledError):
        await read

    assert closed.is_set()
