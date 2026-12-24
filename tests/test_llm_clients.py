from app.llm_clients import _resolve_billed_cost


def test_uses_reported_cost_when_nonzero():
    usage = {"cost": 0.0016679, "cost_details": {"upstream_inference_cost": 0.0001}}
    assert _resolve_billed_cost(usage) == 0.0016679


def test_byok_zero_cost_falls_back_to_upstream_inference_cost():
    # BYOK requests report usage.cost = 0; the real charge is upstream.
    usage = {
        "cost": 0.0,
        "is_byok": True,
        "cost_details": {"upstream_inference_cost": 0.000184, "upstream_inference_completions_cost": 4e-05},
    }
    assert _resolve_billed_cost(usage) == 0.000184


def test_missing_cost_uses_upstream_inference_cost():
    usage = {"cost": None, "cost_details": {"upstream_inference_cost": 0.000012}}
    assert _resolve_billed_cost(usage) == 0.000012


def test_zero_cost_without_upstream_stays_zero():
    assert _resolve_billed_cost({"cost": 0.0, "cost_details": {}}) == 0.0
    assert _resolve_billed_cost({"cost": 0.0}) == 0.0


def test_missing_cost_without_upstream_returns_none_for_estimate():
    assert _resolve_billed_cost({}) is None
    assert _resolve_billed_cost({"cost": None, "cost_details": {"upstream_inference_cost": 0.0}}) is None
