"""Send one tiny request to each candidate model to see whether it answers.

Each probe goes through the same executor real requests use, with the
model's fallbacks, retry rounds and stall timeout turned off, so a success
means that exact model answered. Probes run a few at a time and stop early on
the first output, so a probe costs one short request per model.
"""

import asyncio
import uuid
from collections.abc import Iterable
from dataclasses import replace

from loguru import logger

from anyroute.application.errors import ApplicationError
from anyroute.application.execution import ProviderExecutor
from anyroute.application.model_recommendation import Health
from anyroute.application.ports import RequestRuntimeLease
from anyroute.application.routing import ModelRouter, supports_native_messages
from anyroute.core.anthropic import MessagesRequest, get_token_count
from anyroute.core.failures import ExecutionFailure, FailureKind
from anyroute.core.stream_delivery import StreamDeliveryState, bind_stream_delivery

from .dependencies import resolve_provider

PROBE_TIMEOUT_SECONDS = 20.0
# Answering later than this counts as slow: it moves behind quick models.
FAST_ANSWER_SECONDS = 8.0
_BUSY_KINDS = frozenset(
    {
        FailureKind.RATE_LIMIT,
        FailureKind.OVERLOADED,
        FailureKind.TIMEOUT,
        FailureKind.UNAVAILABLE,
    }
)


def _probe_request(ref: str) -> MessagesRequest:
    return MessagesRequest.model_validate(
        {
            "model": ref,
            "max_tokens": 8,
            "messages": [{"role": "user", "content": "Reply with OK."}],
        }
    )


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
    routed = router.resolve_messages_request(_probe_request(ref))
    # Test this model alone: no fallbacks, retry rounds or stall hand-over.
    routed = replace(
        routed,
        resolved=replace(
            routed.resolved,
            fallbacks=(),
            retry_rounds=0,
            stall_timeout_seconds=0,
            thinking_timeout_seconds=0,
        ),
    )
    started = asyncio.get_running_loop().time()
    try:
        with bind_stream_delivery(StreamDeliveryState()):
            async with asyncio.timeout(PROBE_TIMEOUT_SECONDS):
                stream = executor.stream_messages(
                    routed, raw_log_payload=dict, request_id=f"probe_{uuid.uuid4().hex}"
                )
                answered = False
                try:
                    async for chunk in stream:
                        if any(chunk.frames):
                            answered = True
                            break
                finally:
                    close = getattr(stream, "aclose", None)
                    if close is not None:
                        await close()
        if answered:
            seconds = asyncio.get_running_loop().time() - started
            if seconds > FAST_ANSWER_SECONDS:
                return Health.BUSY, f"slow: answered in {seconds:.0f}s"
            return Health.OK, f"answered in {seconds:.1f}s"
        return Health.BROKEN, "returned nothing"
    except TimeoutError:
        return Health.BUSY, f"slow: no answer within {PROBE_TIMEOUT_SECONDS:.0f}s"
    except ExecutionFailure as failure:
        state = (
            Health.BUSY
            if failure.retryable or failure.kind in _BUSY_KINDS
            else Health.BROKEN
        )
        return state, failure.kind.value.replace("_", " ")
    except ApplicationError as error:
        return Health.BROKEN, error.message
    except Exception as exc:  # A probe must never break the recommendation.
        logger.warning("Model probe failed: ref={} error={}", ref, type(exc).__name__)
        return Health.BROKEN, type(exc).__name__


async def probe_models(
    refs: Iterable[str], lease: RequestRuntimeLease
) -> dict[str, tuple[Health, str]]:
    """Probe each model once; providers in parallel, each at its own pace.

    A provider admits only PROVIDER_MAX_CONCURRENCY requests at once, so more
    probes than that would wait in its queue and time out without the model
    ever being asked. The timeout starts when a probe actually begins.
    """
    router = ModelRouter(lease.settings)
    per_provider = max(1, lease.settings.provider_max_concurrency)
    gates: dict[str, asyncio.Semaphore] = {}

    async def run(ref: str) -> tuple[str, tuple[Health, str]]:
        gate = gates.setdefault(ref.partition("/")[0], asyncio.Semaphore(per_provider))
        async with gate:
            return ref, await _probe_one(ref, lease, router)

    unique = list(dict.fromkeys(refs))
    return dict(await asyncio.gather(*(run(ref) for ref in unique)))
