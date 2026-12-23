"""Break the loop of a model that repeats a question Claude Code rejects."""

from collections.abc import Sequence

from anyroute.core.tool_input_repair import ASK_TOOL

from .models import (
    ContentBlockToolResult,
    ContentBlockToolUse,
    Message,
    MessagesRequest,
)

REJECTIONS = 3


def without_stuck_question_tool(request: MessagesRequest) -> MessagesRequest:
    """Withdraw the question tool once its last calls were all rejected.

    The model then has to carry on with the task or ask in plain text. A single
    answered question, or any other tool call, resets the count.
    """
    if (
        not request.tools
        or (request.tool_choice or {}).get("name") == ASK_TOOL
        or _rejected_in_a_row(request.messages) < REJECTIONS
    ):
        return request
    kept = [tool for tool in request.tools if tool.name != ASK_TOOL]
    if len(kept) == len(request.tools) or not kept:
        return request
    return request.model_copy(update={"tools": kept})


def _rejected_in_a_row(messages: Sequence[Message]) -> int:
    failed: dict[str, bool] = {}
    count = 0
    for message in reversed(messages):
        if isinstance(message.content, str):
            if message.role == "user":
                break
            continue
        for block in reversed(message.content):
            if isinstance(block, ContentBlockToolResult):
                failed[block.tool_use_id] = bool(
                    (block.model_extra or {}).get("is_error")
                )
            elif isinstance(block, ContentBlockToolUse):
                if block.name != ASK_TOOL or not failed.get(block.id, False):
                    return count
                count += 1
    return count
