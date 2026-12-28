"""Phase 4 unit tests: cold-start mode, honest CV surrogate, extrapolation warning, and BO Pareto front."""

import numpy as np
from app.ml.optimizer import run_multi_objective_bo
from app.ml.surrogate import compute_sensitivity_tornado, predict_with_uncertainty, train_surrogate
from app.science.search import RoleCandidateOption


def test_cold_start_mode_when_insufficient_data() -> None:
    X = np.array([[5.0, 10.0], [4.0, 12.0]])
    y = np.array([5.5, 5.8])
    surrogate = train_surrogate(X, y, ["glycerin_pct", "oil_pct"], "ph", min_samples=5)
    assert surrogate is None

    pred = predict_with_uncertainty(surrogate, np.array([4.5, 11.0]))
    assert pred.cold_start_mode is True
    assert pred.value is None


def test_surrogate_cv_metrics_and_extrapolation_warning() -> None:
    rng = np.random.default_rng(42)
    X = rng.uniform(1.0, 10.0, size=(20, 2))
    y = 2000.0 + 350.0 * X[:, 0] - 50.0 * X[:, 1] + rng.normal(0.0, 15.0, size=20)

    surrogate = train_surrogate(X, y, ["thickener_pct", "oil_pct"], "viscosity_cp", min_samples=5)
    assert surrogate is not None
    assert surrogate.cv_rmse > 0.0

    in_dist = predict_with_uncertainty(surrogate, np.array([5.0, 5.0]))
    assert in_dist.cold_start_mode is False
    assert in_dist.extrapolation_warning is False
    assert in_dist.ci_low is not None and in_dist.ci_high is not None
    assert in_dist.ci_low < in_dist.value < in_dist.ci_high

    out_dist = predict_with_uncertainty(surrogate, np.array([25.0, 5.0]))
    assert out_dist.extrapolation_warning is True
    assert "thickener_pct" in (out_dist.extrapolation_reason or "")

    tornado = compute_sensitivity_tornado(surrogate, np.array([5.0, 5.0]))
    assert tornado[0]["feature"] == "thickener_pct"


def test_multi_objective_bo_pareto_front() -> None:
    pool = {
        "humectant": [RoleCandidateOption("Glycerin", "humectant", 2.0, 6.0, "A", 4.0)],
        "emollient": [RoleCandidateOption("Caprylic/Capric Triglyceride", "emollient", 8.0, 14.0, "B", 12.0)],
        "emulsifier": [RoleCandidateOption("Polysorbate 60", "emulsifier", 2.0, 4.0, "B", 11.0)],
    }
    proposals = run_multi_objective_bo(pool, region="EU", n_trials=12)
    assert len(proposals) == 12
    assert any(p.is_pareto_optimal for p in proposals)
