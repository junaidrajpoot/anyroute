"""Give a model one small tool job and check that the work was really done.

Answering "OK" says nothing about using tools: some models drop the
``mcp__server__`` prefix, forget required fields, repeat a call that returned
nothing, or report a change they never made. This probe plays a tiny MCP
server in memory, sized like a real Claude Code request, and passes only a
model that finds the workspace, changes the value and reports the new number.
Nothing runs on the user's computer.
"""

import asyncio
import json
import re
import uuid
from collections.abc import AsyncIterator, Iterable
from dataclasses import dataclass, field

from loguru import logger

from anyroute.application.errors import ApplicationError, InvalidRequestError
from anyroute.application.execution import ProviderExecutor
from anyroute.application.model_recommendation import Health
from anyroute.application.ports import RequestRuntimeLease
from anyroute.application.routing import ModelRouter, supports_native_messages
from anyroute.core.anthropic import MessagesRequest, get_token_count
from anyroute.core.anthropic.sse_aggregation import aggregate_anthropic_sse_to_message
from anyroute.core.failures import ExecutionFailure
from anyroute.core.fallback_scope import with_next_model
from anyroute.core.json_types import JsonObject, JsonValue, json_objects
from anyroute.core.stream_delivery import StreamDeliveryState, bind_stream_delivery

from .dependencies import resolve_provider
from .model_probe import failure_health, tested_alone

MAX_REQUESTS = 7
REPLY_TIMEOUT_SECONDS = 25.0
JOB_TIMEOUT_SECONDS = 60.0
# A job slower than this works, but quicker models are tried first.
FAST_JOB_SECONDS = 40.0

_PREFIX = "mcp__Test_Server__"
LIST_TOOL = f"{_PREFIX}list_workspaces"
RUN_TOOL = f"{_PREFIX}run_code"
_WORKSPACE_ID = "b81f6c2e-5d07"
_START = 37
_ADDED = 5
_NEW_NAME = "FrontDoor"

# Plain wording on purpose: weak models only manage with exact tool names spelled
# out, and people do not write their requests that way.
_TASK = f"""In my open workspace, do these two things:
1. Add {_ADDED} to the number in workspace.Score.Value.
2. Rename workspace.OldDoor to {_NEW_NAME}.
Do it directly in the workspace, not in the chat. Then check both and tell me the new number."""

# Luau that writes to the value: "x.Value = ..." or "x.Value += ...", not "==".
_WRITES = re.compile(r"\.\s*Value\s*(?:\+\s*)?=(?!=)")
_RENAMES = re.compile(rf"\.\s*Name\s*=\s*[\"']{_NEW_NAME}[\"']")
_ADDS = re.compile(rf"\+=?\s*{_ADDED}\b")
_COMMENT = re.compile(r"--\[\[.*?\]\]|--[^\n]*", re.DOTALL)
_RETURNS = re.compile(r"\breturn\b\s*[^\s;]")


def _tool(name: str, description: str, properties: JsonObject) -> JsonObject:
    required: list[JsonValue] = list(properties)
    return {
        "name": name,
        "description": description,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": required,
        },
    }


def _other_tools() -> list[JsonValue]:
    """Unrelated tools, so the request is as large and crowded as a real one."""
    actions = ("search", "read", "create", "update", "delete", "export", "inspect")
    things = ("asset", "texture", "sound", "animation", "terrain", "plugin")
    return [
        _tool(
            f"{_PREFIX}{action}_{thing}",
            f"Use this tool to {action} one {thing} in the connected editor. "
            f"It works on a single {thing} at a time and answers with a short "
            f"summary. Look up the {thing} identifier first, because names are "
            f"not unique and a wrong identifier is rejected. The change can be "
            f"undone in the editor history. It cannot read or change numbers "
            f"stored in the workspace. Large results are cut after 200 lines, "
            f"so narrow the request with the filter when a project is big. ",
            {
                "workspace_id": {
                    "type": "string",
                    "description": "The workspace to work in.",
                },
                f"{thing}_id": {
                    "type": "string",
                    "description": f"The identifier of the {thing} to {action}.",
                },
                "filter": {
                    "type": "string",
                    "description": f"Only consider a {thing} whose path has this text.",
                },
            },
        )
        for action in actions
        for thing in things
    ]


def _tools() -> list[JsonValue]:
    return [
        *_other_tools(),
        _tool(LIST_TOOL, "Lists the open workspaces and their workspace_id.", {}),
        _tool(
            RUN_TOOL,
            "Runs Luau code in a workspace and answers with the value it returns.",
            {
                "workspace_id": {
                    "type": "string",
                    "description": "The workspace_id from list_workspaces.",
                },
                "mode": {"type": "string", "enum": ["Edit", "Play"]},
                "code": {"type": "string", "description": "The Luau code to run."},
            },
        ),
    ]


@dataclass(slots=True)
class FakeServer:
    """The two tools, answering the way Roblox Studio's own server does."""

    value: int = _START
    renamed: bool = False
    calls: list[str] = field(default_factory=list)

    @property
    def done(self) -> bool:
        return self.renamed and self.value == _START + _ADDED

    def run(self, name: str, arguments: JsonObject) -> tuple[str, bool]:
        """Return the tool's answer and whether it is an error."""
        self.calls.append(name)
        if name == LIST_TOOL:
            return (
                f'{{"workspaces":[{{"id":"{_WORKSPACE_ID}","name":"Place1"}}]}}',
                False,
            )
        if name != RUN_TOOL:
            if name.startswith(_PREFIX):
                return "This tool cannot read or change workspace.Score.", True
            return f"Error: No such tool available: {name}", True
        for key in ("workspace_id", "mode", "code"):
            if not isinstance(arguments.get(key), str) or not arguments[key]:
                return f"Missing required argument: {key}", True
        if arguments["workspace_id"] != _WORKSPACE_ID:
            return "No workspace with this workspace_id is connected.", True
        if arguments["mode"] != "Edit":
            return 'This workspace is only available in mode "Edit".', True
        code = _COMMENT.sub("", str(arguments["code"]))
        if "OldDoor" in code and self.renamed:
            return "OldDoor is not a valid member of Workspace", True
        if _RENAMES.search(code) and "OldDoor" in code:
            self.renamed = True
        if _WRITES.search(code) and _ADDS.search(code):
            self.value += _ADDED
        # As in Studio, printed text is not part of the answer.
        return (self._returned(code) if _RETURNS.search(code) else "nil"), False

    def _returned(self, code: str) -> str:
        answer: JsonObject = {}
        if "Score" in code:
            # Adding to a local copy returns the new number and changes nothing.
            only_local = _ADDS.search(code) and not _WRITES.search(code)
            answer["Score"] = self.value + (_ADDED if only_local else 0)
        if "Door" in code:
            answer["Door"] = _NEW_NAME if self.renamed else "OldDoor"
        return json.dumps(answer) if answer else "nil"


def _request(ref: str, messages: list[JsonValue]) -> MessagesRequest:
    return MessagesRequest.model_validate(
        {
            "model": ref,
            "max_tokens": 4096,
            "system": "You are a coding agent. Use the tools to do the task.",
            "messages": messages,
            "tools": _tools(),
        }
    )


async def _reply(
    ref: str,
    messages: list[JsonValue],
    router: ModelRouter,
    executor: ProviderExecutor,
) -> list[JsonObject]:
    """Ask this exact model once and return its content blocks."""
    routed = tested_alone(router.resolve_messages_request(_request(ref, messages)))

    async def frames() -> AsyncIterator[str]:
        stream = executor.stream_messages(
            routed, raw_log_payload=dict, request_id=f"probe_{uuid.uuid4().hex}"
        )
        chunks = aiter(stream)
        try:
            while True:
                try:
                    chunk = await with_next_model(True, anext(chunks))
                except StopAsyncIteration:
                    return
                for frame in chunk.frames:
                    yield frame
        finally:
            close = getattr(stream, "aclose", None)
            if close is not None:
                await close()

    with bind_stream_delivery(StreamDeliveryState()):
        async with asyncio.timeout(REPLY_TIMEOUT_SECONDS):
            message, error, _complete = await aggregate_anthropic_sse_to_message(
                frames()
            )
    if error is not None:
        raise InvalidRequestError("tool test: the reply ended with an error")
    content: JsonValue = message.get("content") or []
    return list(json_objects(content))


async def _do_job(
    ref: str, router: ModelRouter, executor: ProviderExecutor
) -> tuple[Health, str]:
    server = FakeServer()
    messages: list[JsonValue] = [{"role": "user", "content": _TASK}]
    for _ in range(MAX_REQUESTS):
        blocks = await _reply(ref, messages, router, executor)
        uses = [block for block in blocks if block.get("type") == "tool_use"]
        if not uses:
            text = " ".join(str(block.get("text") or "") for block in blocks)
            if not server.calls:
                return Health.BROKEN, "tool test: did not use the tools"
            if not server.done:
                return Health.BROKEN, "tool test: stopped before the work was done"
            if not re.search(rf"\b{_START + _ADDED}\b", text):
                return Health.BROKEN, "tool test: reported the wrong result"
            return Health.OK, ""
        results: list[JsonValue] = []
        for use in uses:
            arguments = use.get("input")
            answer, failed = server.run(
                str(use.get("name") or ""),
                arguments if isinstance(arguments, dict) else {},
            )
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": use.get("id"),
                    "content": answer,
                    "is_error": failed,
                }
            )
        messages += [
            {"role": "assistant", "content": list(blocks)},
            {"role": "user", "content": results},
        ]
    return Health.BROKEN, "tool test: kept repeating without finishing"


async def _probe_one(
    ref: str, lease: RequestRuntimeLease, router: ModelRouter
) -> tuple[Health, str]:
    if supports_native_messages(ref.partition("/")[0]):
        return Health.OK, "not tested (native Anthropic route)"
    executor = ProviderExecutor(
        lambda provider_id, key: resolve_provider(provider_id, key, lease=lease),
        token_counter=get_token_count,
        generation_id=lease.generation_id,
        model_info_lookup=lease.model_info,
    )
    clock = asyncio.get_running_loop().time
    started = clock()
    try:
        async with asyncio.timeout(JOB_TIMEOUT_SECONDS):
            state, reason = await _do_job(ref, router, executor)
    except TimeoutError:
        return Health.REFUSED, "tool test: no answer in time"
    except (ExecutionFailure, ApplicationError) as error:
        return failure_health(error)
    except Exception as exc:  # A probe must never break the recommendation.
        logger.warning("Tool probe failed: ref={} error={}", ref, type(exc).__name__)
        return Health.BROKEN, type(exc).__name__
    if state is not Health.OK:
        return state, reason
    seconds = clock() - started
    if seconds > FAST_JOB_SECONDS:
        return Health.BUSY, f"slow: passed the tool test, answered in {seconds:.0f}s"
    return Health.OK, f"passed the tool test, answered in {seconds:.1f}s"


async def probe_tool_use(
    refs: Iterable[str], lease: RequestRuntimeLease
) -> dict[str, tuple[Health, str]]:
    """Run the tool job on each model; one at a time per provider.

    Free tiers count requests per minute, and one job is several requests.
    """
    router = ModelRouter(lease.settings)
    gates: dict[str, asyncio.Semaphore] = {}

    async def run(ref: str) -> tuple[str, tuple[Health, str]]:
        async with gates.setdefault(ref.partition("/")[0], asyncio.Semaphore(1)):
            return ref, await _probe_one(ref, lease, router)

    return dict(await asyncio.gather(*(run(ref) for ref in dict.fromkeys(refs))))
