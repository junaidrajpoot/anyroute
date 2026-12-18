"""GPT 6 Astra, GPT 6.3 Astra and GPT 6 Luna work like the Claude tier slots."""

import json

import pytest

from free_claude_code.application.routing import ModelRouter
from free_claude_code.config.model_slots import match_model_slot
from free_claude_code.config.reasoning import ReasoningPreference
from free_claude_code.config.settings import Settings


def _settings(**values: str) -> Settings:
    return Settings.model_validate({"MODEL": "nvidia_nim/default/model", **values})


@pytest.mark.parametrize(
    ("requested", "slot"),
    [
        ("gpt-6-astra", "gpt_6_astra"),
        ("GPT-6-Astra", "gpt_6_astra"),
        ("claude-gpt-6-astra", "gpt_6_astra"),
        ("gpt-6.3-astra", "gpt_6_3_astra"),
        ("claude-gpt-6-3-astra", "gpt_6_3_astra"),
        ("gpt-6-luna", "gpt_6_luna"),
        ("claude-opus-5-5", "opus"),
        ("claude-sonnet-5-5", "sonnet"),
    ],
)
def test_requested_names_match_their_slot(requested: str, slot: str) -> None:
    matched = match_model_slot(requested)
    assert matched is not None and matched.key == slot


def test_unrelated_names_match_no_slot() -> None:
    assert match_model_slot("gpt-6") is None
    assert match_model_slot("gpt-6.3-luna") is None


def test_gpt_slots_route_to_their_mapped_models() -> None:
    router = ModelRouter(
        _settings(
            MODEL_GPT_6_ASTRA="open_router/free/astra",
            MODEL_GPT_6_3_ASTRA="gemini/astra-63",
            MODEL_GPT_6_LUNA="nvidia_nim/luna/model",
        )
    )
    assert router.resolve("gpt-6-astra").primary.provider_model_ref == (
        "open_router/free/astra"
    )
    assert router.resolve("gpt-6.3-astra").primary.provider_model_ref == (
        "gemini/astra-63"
    )
    assert router.resolve("claude-gpt-6-luna").primary.provider_model_ref == (
        "nvidia_nim/luna/model"
    )


def test_unmapped_gpt_slot_uses_the_default_model() -> None:
    route = ModelRouter(_settings()).resolve("gpt-6-luna")
    assert route.primary.provider_model_ref == "nvidia_nim/default/model"


def test_slot_reasoning_overrides_the_default() -> None:
    route = ModelRouter(_settings(REASONING_GPT_6_ASTRA="high")).resolve("gpt-6-astra")
    assert route.reasoning_preference is ReasoningPreference.HIGH


def test_slot_fallback_chain_replaces_the_global_chain() -> None:
    router = ModelRouter(
        _settings(
            MODEL_FALLBACKS="open_router/global/fallback",
            MODEL_FALLBACKS_GPT_6_ASTRA=json.dumps(
                [{"model": "gemini/astra-fallback"}, {"model": "open_router/two"}]
            ),
        )
    )
    astra = router.resolve("gpt-6-astra")
    assert [c.target.provider_model_ref for c in astra.fallbacks] == [
        "gemini/astra-fallback",
        "open_router/two",
    ]
    opus = router.resolve("claude-opus-5-5")
    assert [c.target.provider_model_ref for c in opus.fallbacks] == [
        "open_router/global/fallback"
    ]


def test_claude_slots_can_have_their_own_chain_too() -> None:
    router = ModelRouter(
        _settings(
            MODEL_FALLBACKS="open_router/global/fallback",
            MODEL_FALLBACKS_SONNET="gemini/sonnet-fallback",
        )
    )
    sonnet = router.resolve("claude-sonnet-5-5")
    assert [c.target.provider_model_ref for c in sonnet.fallbacks] == [
        "gemini/sonnet-fallback"
    ]


def test_route_carries_long_job_policy() -> None:
    route = ModelRouter(
        _settings(MODEL_FALLBACK_RETRY_ROUNDS="4", MODEL_FALLBACK_COOLDOWN_SECONDS="30")
    ).resolve("claude-opus-5-5")
    assert (route.retry_rounds, route.cooldown_seconds) == (4, 30.0)


def test_slot_fallbacks_reject_unknown_providers() -> None:
    with pytest.raises(ValueError, match="MODEL_FALLBACKS_GPT_6_LUNA"):
        _settings(MODEL_FALLBACKS_GPT_6_LUNA="not_a_provider/model")


def test_only_mapped_gpt_slots_are_listed_for_claude_code() -> None:
    from free_claude_code.api.model_catalog import gpt_slot_models

    settings = _settings(MODEL_GPT_6_3_ASTRA="open_router/free/astra")
    cli = gpt_slot_models(settings, desktop=False)
    desktop = gpt_slot_models(settings, desktop=True)
    assert [(m.id, m.display_name) for m in cli] == [("gpt-6.3-astra", "GPT 6.3 Astra")]
    assert [m.id for m in desktop] == ["claude-gpt-6-3-astra"]
    # Desktop's id routes to the same slot.
    route = ModelRouter(settings).resolve(desktop[0].id)
    assert route.primary.provider_model_ref == "open_router/free/astra"
