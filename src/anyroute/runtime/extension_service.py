"""Serve Claude Code plugin and tool actions to the Admin API."""

import asyncio
from collections.abc import Callable
from functools import partial

from anyroute.application.errors import (
    ApplicationUnavailableError,
    InvalidRequestError,
)
from anyroute.config.paths import config_dir_path
from anyroute.core.async_tasks import run_sync_owned
from anyroute.core.json_types import JsonObject
from anyroute.harnesses.claude_extensions import (
    ClaudeExtensions,
    ExtensionError,
    PluginAction,
)


class ExtensionService:
    """Run one change at a time: Claude Code rewrites whole settings files."""

    def __init__(self) -> None:
        self._extensions = ClaudeExtensions(config_dir_path())
        self._changes = asyncio.Lock()

    async def overview(self) -> JsonObject:
        return await self._read(self._extensions.overview)

    async def search(self, query: str) -> JsonObject:
        return await self._read(partial(self._extensions.search, query))

    async def add_marketplace(self) -> JsonObject:
        return await self._change(self._extensions.add_marketplace)

    async def change_plugin(self, action: PluginAction, plugin_id: str) -> JsonObject:
        return await self._change(
            partial(self._extensions.change_plugin, action, plugin_id)
        )

    async def connect_app(self, app_id: str) -> JsonObject:
        return await self._change(partial(self._extensions.connect_app, app_id))

    async def check_tool(self, name: str) -> JsonObject:
        return await self._change(partial(self._extensions.check_tool, name))

    async def remove_tool(self, name: str) -> JsonObject:
        return await self._change(partial(self._extensions.remove_tool, name))

    async def _change(self, operation: Callable[[], str | None]) -> JsonObject:
        def operate() -> JsonObject:
            return {"status": operation() or "done"}

        async with self._changes:
            return await self._read(operate)

    async def _read(self, operation: Callable[[], JsonObject]) -> JsonObject:
        try:
            return await run_sync_owned(operation)
        except ExtensionError as error:
            raise InvalidRequestError(str(error)) from None
        except OSError:
            raise ApplicationUnavailableError(
                "Could not run Claude Code. Check that it is installed and try again."
            ) from None
