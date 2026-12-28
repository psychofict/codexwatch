import json

from codexwatch import pricing
from codexwatch.pricing import RateCard

BUNDLED = json.load(open(pricing.DATA))


def card(**kw):
    return RateCard(BUNDLED, **kw)


def test_cached_and_written_tokens_are_part_of_input():
    c = card()
    # 200K input of which 120K cached and 20K written to cache; 10K output
    usd = c.cost("gpt-6-astra", 200_000, 120_000, 20_000, 10_000)
    assert abs(usd - (60_000 * 10 + 120_000 * 1 + 20_000 * 12.5 + 10_000 * 50) / 1e6) < 1e-9


def test_long_prompts_use_long_context_prices():
    c = card()
    short = c.cost("gpt-6-sol", 272_000, 0, 0, 0)
    long_ = c.cost("gpt-6-sol", 272_001, 0, 0, 0)
    assert abs(short - 272_000 * 2 / 1e6) < 1e-9
    assert abs(long_ - 272_001 * 4 / 1e6) < 1e-9


def test_fast_mode_costs_double_and_spends_limits_at_two_and_a_half():
    c = card()
    std = c.cost("gpt-6-astra", 1000, 0, 0, 100)
    assert abs(c.cost("gpt-6-astra", 1000, 0, 0, 100, "priority") - 2 * std) < 1e-12
    assert c.plan_factor("priority") == 2.5 and c.plan_factor("default") == 1.0
    assert abs(c.cost("gpt-5-mini", 1000, 0, 0, 0, "fast") - 1.8 * c.cost("gpt-5-mini", 1000, 0, 0, 0)) < 1e-12


def test_unknown_models_are_unpriced_not_free():
    c = card()
    assert c.cost("gpt-9-mystery", 1000, 0, 0, 10) is None
    assert c.cost(None, 1000, 0, 0, 10) is None
    assert c.cost("gpt-5.3-codex-spark", 1000, 0, 0, 10) is None


def test_lookup_handles_dates_providers_and_suffixes():
    c = card()
    assert c.lookup("gpt-5.1-codex-2025-11-13") is c.lookup("gpt-5.1-codex")
    assert c.lookup("openai/gpt-6-sol") is c.lookup("gpt-6-sol")
    assert c.lookup("gpt-6.1-sol-preview") is c.lookup("gpt-6.1-sol")
    assert c.lookup("GPT-6-ASTRA") is c.lookup("gpt-6-astra")
    assert c.lookup("gpt-6-astra-mini") is None  # a different model is never priced as its relative


def test_layers_override_beats_bundled_beats_litellm():
    litellm = {"gpt-6-astra": {"litellm_provider": "openai", "input_cost_per_token": 9e-6, "output_cost_per_token": 9e-5},
               "brand-new-model": {"litellm_provider": "openai", "input_cost_per_token": 1e-6,
                                   "output_cost_per_token": 2e-6, "cache_read_input_token_cost": 1e-7}}
    override = {"models": {"gpt-6-sol": {"input": 100}}}
    c = card(litellm=litellm, override=override)
    assert c.lookup("gpt-6-astra")["input"] == 10.0  # bundled, checked against OpenAI, wins over LiteLLM
    assert abs(c.lookup("brand-new-model")["cached"] - 0.1) < 1e-9  # LiteLLM fills a gap
    assert c.lookup("gpt-6-sol")["input"] == 100 and c.lookup("gpt-6-sol")["output"] == 10.0


def test_every_bundled_model_has_input_and_output():
    for name, row in BUNDLED["models"].items():
        assert row["input"] > 0 and row["output"] > 0, name
        assert row["source"] in BUNDLED["sources"], name


# OpenAI's pricing page, Standard tier, read on 2026-12-28, USD per 1M tokens:
# model: (input, cached input, output, then the same three for prompts over 272K tokens)
PAGE_2026_12_28 = {
    "gpt-6.3-astra": (8.0, 0.4, 40.0, 16.0, 0.8, 60.0),
    "gpt-6.2-astra": (8.0, 0.4, 40.0, 16.0, 0.8, 60.0),
    "gpt-6.2-sol": (2.0, 0.1, 10.0, 4.0, 0.2, 15.0),
    "gpt-6.1-terra": (1.0, 0.05, 5.0, 2.0, 0.1, 7.5),
    "gpt-6-luna": (0.1, 0.01, 0.5, 0.2, 0.02, 0.75),
    "gpt-5.6-sol": (5.0, 0.5, 30.0, 10.0, 1.0, 45.0),
}


def test_rates_match_the_openai_page_read_on_2026_12_28():
    c = card()
    for model, (i, ca, o, li, lca, lo) in PAGE_2026_12_28.items():
        short = c.cost(model, 200_000, 80_000, 0, 50_000)
        assert abs(short - (120_000 * i + 80_000 * ca + 50_000 * o) / 1e6) < 1e-9, model
        long_ = c.cost(model, 300_000, 100_000, 0, 10_000)
        assert abs(long_ - (200_000 * li + 100_000 * lca + 10_000 * lo) / 1e6) < 1e-9, model


def test_models_codex_has_run_since_november_are_priced():
    # These had no row until 2026-12-04, so every day that used only them showed $0.00.
    c = card()
    for model in ("gpt-6.2-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gpt-6-luna", "gpt-5.4-mini", "gpt-5.5"):
        assert c.cost(model, 1000, 0, 0, 10) is not None, model


def test_ultrafast_is_three_times_standard_on_gpt_6_2_and_six_times_before_it():
    # OpenAI: GPT-6.2 Astra and Sol are 3x Standard through 2027-02-28 and 6x from 2027-03-01.
    c = card()
    for model, times in (("gpt-6.2-astra", 3.0), ("gpt-6.2-sol", 3.0), ("gpt-6-astra", 6.0), ("gpt-6.1-sol", 6.0)):
        std = c.cost(model, 1000, 0, 0, 100)
        assert abs(c.cost(model, 1000, 0, 0, 100, "ultrafast") - times * std) < 1e-12, model


def test_plan_limits_are_spent_at_each_models_own_speed_rate():
    # OpenAI's speed multipliers, "Included usage", read on 2026-12-28.
    c = card()
    for model, fast, ultra in (("gpt-6.2-astra", 2.0, 6.0), ("gpt-6.2-sol", 2.0, 6.0),
                               ("gpt-6.1-sol", 2.5, 8.0), ("gpt-6-astra", 2.5, 8.0)):
        assert c.plan_factor("priority", model) == c.plan_factor("fast", model) == fast, model
        assert c.plan_factor("ultrafast", model) == ultra, model
    assert c.plan_factor("fast", "gpt-6.3-astra") == 2.0
    assert c.plan_factor(None, "gpt-6.3-astra") == c.plan_factor("default", "gpt-9-mystery") == 1.0


def test_fast_mode_factor_follows_the_page_per_model():
    c = card()
    std = c.cost("gpt-5.5", 1000, 0, 0, 100)
    assert abs(c.cost("gpt-5.5", 1000, 0, 0, 100, "fast") - 2.5 * std) < 1e-12  # the page lists gpt-5.5 at 2.5x
    # gpt-5.4-nano has no Fast price on the page: Standard stays the floor.
    assert c.cost("gpt-5.4-nano", 1000, 0, 0, 100, "fast") == c.cost("gpt-5.4-nano", 1000, 0, 0, 100)


def test_litellm_long_context_rates_in_the_models_own_row():
    # LiteLLM's current list keeps them under keys ending _above_272k_tokens in the model's row.
    doc = {"new-model": {"litellm_provider": "openai", "input_cost_per_token": 8e-6, "output_cost_per_token": 4e-5,
                         "cache_read_input_token_cost": 4e-7, "cache_creation_input_token_cost": 1e-5,
                         "input_cost_per_token_above_272k_tokens": 1.6e-5,
                         "output_cost_per_token_above_272k_tokens": 6e-5,
                         "cache_read_input_token_cost_above_272k_tokens": 8e-7,
                         "cache_creation_input_token_cost_above_272k_tokens": 2e-5}}
    long_ = pricing._from_litellm(doc)["new-model"]["long"]
    assert [round(long_[k], 6) for k in ("input", "output", "cached", "cache_write")] == [16.0, 60.0, 0.8, 20.0]
    c = card(litellm=doc)
    assert abs(c.cost("new-model", 300_000, 0, 0, 10_000) - (300_000 * 16 + 10_000 * 60) / 1e6) < 1e-6


def test_fingerprint_follows_the_prices_not_the_reload():
    assert card().fingerprint() == card().fingerprint()
    assert card(override={"models": {"gpt-6-sol": {"input": 3}}}).fingerprint() != card().fingerprint()
    assert card(override={"tiers": {"fast": 3}}).fingerprint() != card().fingerprint()


def test_published_plan_prices():
    c = card()
    assert c.plans["pro"]["usd"] == 200 and c.plans["prolite"]["usd"] == 100 and c.plans["plus"]["usd"] == 20
    assert c.plans["enterprise"]["usd"] is None


def test_bedrock_ids_use_openai_prices_and_the_regional_rate():
    c = card()
    use = (200_000, 120_000, 20_000, 10_000)
    direct = c.cost("gpt-6.3-astra", *use)
    assert abs(c.cost("global.openai.gpt-6.3-astra", *use) - direct) < 1e-9
    for model in ("openai.gpt-6.3-astra", "us.openai.gpt-6.3-astra", "OpenAI.GPT-6.3-astra"):
        assert abs(c.cost(model, *use) - 1.1 * direct) < 1e-9, model
    # AWS lists 8.8 in, 0.44 cached, 11 written and 44 out per million for Astra in us-east-1, and 17.6 for a long prompt.
    assert abs(c.cost("openai.gpt-6.3-astra", 100_000, 0, 0, 0) - 0.88) < 1e-9
    assert abs(c.cost("openai.gpt-6.3-astra", 300_000, 0, 0, 0) - 300_000 * 17.6 / 1e6) < 1e-9


def test_a_bedrock_model_without_a_price_stays_unpriced():
    c = card()
    assert c.cost("openai.gpt-9-mystery", 1000, 0, 0, 10) is None
    assert c.cost("anthropic.claude-sonnet-5-6", 1000, 0, 0, 10) is None
    assert c.cost("not.openai.really.gpt-6-sol", 1000, 0, 0, 10) is None
    assert c.region_factor("openai/gpt-6-sol") == 1.0 and c.region_factor(None) == 1.0


def test_the_fingerprint_follows_the_regional_rate():
    doc = {**BUNDLED, "bedrock": {"regional": 1.2}}
    assert RateCard(doc).fingerprint() != card().fingerprint()
