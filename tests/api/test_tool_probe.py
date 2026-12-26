"""The tool test passes only a model that really does the job."""

import json
from collections.abc import AsyncIterator
from typing import override
from unittest.mock import patch

import pytest

from anyroute.api.tool_probe import (
    LIST_TOOL,
    MAX_REQUESTS,
    RUN_TOOL,
    FakeServer,
    probe_tool_use,
)
from anyroute.application.ports import ProviderCall
from anyroute.config.loader import settings_from_env
from anyroute.core.anthropic import MessagesRequest
from anyroute.core.anthropic.streaming import format_sse_event
from anyroute.core.failures import ExecutionFailure, FailureKind
from anyroute.core.json_types import JsonObject
from anyroute.core.stream_output import StreamOutput
from tests.api.model_fallback_support import ControlledFallbackProvider, text_stream
from tests.api.support import create_test_app, provider_manager_for_app

REF = "groq/some-model"
WORKSPACE = "b81f6c2e-5d07"
GOOD_CODE = (
    "workspace.Score.Value += 5\n"
    'workspace.OldDoor.Name = "FrontDoor"\n'
    "return workspace.Score.Value, workspace.FrontDoor.Name"
)

type Step = str | tuple[str, JsonObject]


def _run(code: str) -> JsonObject:
    return {"workspace_id": WORKSPACE, "mode": "Edit", "code": code}


def _tool_stream(name: str, arguments: JsonObject, *, model: str) -> list[str]:
    start, *_middle, stop = text_stream("", model=model)
    return [
        start,
        format_sse_event(
            "content_block_start",
            {
                "type": "content_block_start",
                "index": 0,
                "content_block": {
                    "type": "tool_use",
                    "id": "toolu_1",
                    "name": name,
                    "input": {},
                },
            },
        ),
        format_sse_event(
            "content_block_delta",
            {
                "type": "content_block_delta",
                "index": 0,
                "delta": {
                    "type": "input_json_delta",
                    "partial_json": json.dumps(arguments),
                },
            },
        ),
        format_sse_event(
            "content_block_stop", {"type": "content_block_stop", "index": 0}
        ),
        format_sse_event(
            "message_delta",
            {
                "type": "message_delta",
                "delta": {"stop_reason": "tool_use", "stop_sequence": None},
                "usage": {"input_tokens": 3, "output_tokens": 4},
            },
        ),
        stop,
    ]


class ScriptedProvider(ControlledFallbackProvider):
    """Plays one step per request and repeats the last one."""

    def __init__(self, *steps: Step) -> None:
        super().__init__(text="unused")
        self._steps = steps

    @override
    async def stream_messages(
        self, request: MessagesRequest, call: ProviderCall
    ) -> AsyncIterator[StreamOutput]:
        step = self._steps[min(len(self.requests), len(self._steps) - 1)]
        self.requests.append(request.model_copy(deep=True))
        model = call.response_model or request.model
        frames = (
            text_stream(step, model=model)
            if isinstance(step, str)
            else _tool_stream(step[0], step[1], model=model)
        )
        for frame in frames:
            yield StreamOutput((frame,))


async def _probe(provider: ControlledFallbackProvider) -> tuple[str, str]:
    app = create_test_app(settings_from_env({"GROQ_API_KEY": "key", "MODEL": REF}))
    lease = await provider_manager_for_app(app).acquire()
    try:
        with patch("anyroute.api.tool_probe.resolve_provider", return_value=provider):
            state, reason = (await probe_tool_use([REF], lease))[REF]
    finally:
        await lease.release()
    return str(state), reason


@pytest.mark.asyncio
async def test_a_model_that_does_the_job_passes() -> None:
    provider = ScriptedProvider(
        (LIST_TOOL, {}),
        (RUN_TOOL, _run(GOOD_CODE)),
        "Done. The new number is 42.",
    )
    state, reason = await _probe(provider)
    assert state == "ok"
    assert reason.startswith("passed the tool test, answered in ")
    assert len(provider.requests) == 3


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("steps", "reason"),
    [
        (("Here is the code: ...",), "did not use the tools"),
        # Nemotron 3 Nano: claims the change without a call that made it.
        (((LIST_TOOL, {}), "Done, it is 42."), "stopped before the work was done"),
        # It adds to a copy: the answer says 42, the workspace still has 37.
        (
            (
                (
                    RUN_TOOL,
                    _run("local s = workspace.Score.Value + 5\nreturn s -- Score"),
                ),
                "The new number is 42.",
            ),
            "stopped before the work was done",
        ),
        (((RUN_TOOL, _run(GOOD_CODE)), "All done."), "reported the wrong result"),
        # Small models drop the mcp__server__ prefix and repeat the call.
        ((("list_workspaces", {}),), "kept repeating without finishing"),
    ],
)
async def test_a_model_that_does_not_do_the_job_fails(
    steps: tuple[Step, ...], reason: str
) -> None:
    provider = ScriptedProvider(*steps)
    assert await _probe(provider) == ("broken", f"tool test: {reason}")
    assert len(provider.requests) <= MAX_REQUESTS


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "kind", "expected"),
    [
        (402, FailureKind.PERMISSION, ("broken", "needs payment")),
        (429, FailureKind.RATE_LIMIT, ("refused", "rate limit")),
    ],
)
async def test_unpaid_and_busy_models_are_told_apart(
    status: int, kind: FailureKind, expected: tuple[str, str]
) -> None:
    failure = ExecutionFailure(kind, status, "no", retryable=status == 429)
    assert await _probe(ControlledFallbackProvider(failure=failure)) == expected


def test_the_fake_server_answers_like_studio() -> None:
    server = FakeServer()
    assert server.run(RUN_TOOL, {"code": "return 1"})[1] is True
    assert server.run(RUN_TOOL, {**_run("return 1"), "workspace_id": "x"})[1] is True
    assert server.run(RUN_TOOL, _run("print(workspace.Score.Value)")) == ("nil", False)
    assert server.run(RUN_TOOL, _run("return workspace.Score.Value == 42")) == (
        '{"Score": 37}',
        False,
    )
    assert not server.done
    server.run(RUN_TOOL, _run("-- workspace.Score.Value = 42 + 5"))
    assert server.value == 37
    assert server.run(RUN_TOOL, _run(GOOD_CODE))[1] is False
    assert server.done
