"""Honest, uncertainty-aware ML surrogate models trained ONLY on real lab/literature data."""

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern, WhiteKernel
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.preprocessing import StandardScaler


@dataclass
class SurrogatePrediction:
    """Prediction with confidence interval, extrapolation flag, and measured CV error."""

    cold_start_mode: bool
    value: float | None
    ci_low: float | None
    ci_high: float | None
    extrapolation_warning: bool
    extrapolation_reason: str | None
    cv_rmse: float | None
    cv_mae: float | None
    message: str


@dataclass
class TrainedSurrogate:
    """Fitted surrogate model with training bounds and cross-validated error."""

    target_property: str
    model_type: str
    feature_names: list[str]
    scaler: StandardScaler
    model: GaussianProcessRegressor | GradientBoostingRegressor
    feature_mins: np.ndarray
    feature_maxs: np.ndarray
    cv_rmse: float
    cv_mae: float
    cv_r2: float
    sample_count: int


def train_surrogate(
    X: np.ndarray,
    y: np.ndarray,
    feature_names: list[str],
    target_property: str,
    model_type: str = "gaussian_process",
    min_samples: int = 5,
) -> TrainedSurrogate | None:
    """Train a surrogate ONLY on real measured data; return None if insufficient samples (cold-start)."""
    if len(X) < min_samples or len(y) < min_samples:
        return None

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    if model_type == "gradient_boosting":
        model: GaussianProcessRegressor | GradientBoostingRegressor = GradientBoostingRegressor(
            n_estimators=80, max_depth=3, random_state=42
        )
    else:
        kernel = Matern(nu=2.5) + WhiteKernel(noise_level=0.1)
        model = GaussianProcessRegressor(kernel=kernel, normalize_y=True, random_state=42)

    n_splits = min(5, len(X))
    kf = KFold(n_splits=n_splits, shuffle=True, random_state=42)
    y_cv = cross_val_predict(model, X_scaled, y, cv=kf)
    rmse = float(np.sqrt(np.mean((y - y_cv) ** 2)))
    mae = float(np.mean(np.abs(y - y_cv)))
    ss_res = float(np.sum((y - y_cv) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0

    model.fit(X_scaled, y)
    return TrainedSurrogate(
        target_property=target_property,
        model_type=model_type,
        feature_names=feature_names,
        scaler=scaler,
        model=model,
        feature_mins=np.min(X, axis=0),
        feature_maxs=np.max(X, axis=0),
        cv_rmse=round(rmse, 4),
        cv_mae=round(mae, 4),
        cv_r2=round(r2, 4),
        sample_count=len(X),
    )


def predict_with_uncertainty(
    surrogate: TrainedSurrogate | None,
    x_row: np.ndarray,
) -> SurrogatePrediction:
    """Predict with 95% CI and out-of-distribution extrapolation warning."""
    if surrogate is None:
        return SurrogatePrediction(
            cold_start_mode=True,
            value=None,
            ci_low=None,
            ci_high=None,
            extrapolation_warning=False,
            extrapolation_reason=None,
            cv_rmse=None,
            cv_mae=None,
            message="Cold-start mode: no sufficient real lab batch data; relying on deterministic Science Engine.",
        )

    x_arr = np.asarray(x_row, dtype=float).reshape(1, -1)
    out_of_bounds = [
        surrogate.feature_names[i]
        for i in range(len(surrogate.feature_names))
        if x_arr[0, i] < surrogate.feature_mins[i] or x_arr[0, i] > surrogate.feature_maxs[i]
    ]
    extrap = len(out_of_bounds) > 0
    reason = f"Outside training range for: {', '.join(out_of_bounds)}" if extrap else None

    x_scaled = surrogate.scaler.transform(x_arr)
    if isinstance(surrogate.model, GaussianProcessRegressor):
        mean, std = surrogate.model.predict(x_scaled, return_std=True)
        val = float(mean[0])
        half_width = 1.96 * float(std[0])
    else:
        val = float(surrogate.model.predict(x_scaled)[0])
        half_width = 1.96 * surrogate.cv_rmse

    return SurrogatePrediction(
        cold_start_mode=False,
        value=round(val, 4),
        ci_low=round(val - half_width, 4),
        ci_high=round(val + half_width, 4),
        extrapolation_warning=extrap,
        extrapolation_reason=reason,
        cv_rmse=surrogate.cv_rmse,
        cv_mae=surrogate.cv_mae,
        message="Surrogate prediction from real batch data (with 95% CI).",
    )


def compute_sensitivity_tornado(surrogate: TrainedSurrogate, base_x: np.ndarray, delta_pct: float = 1.0) -> list[dict]:
    """Perturb each feature by +-delta_pct to rank sensitivity."""
    items = []
    for idx, name in enumerate(surrogate.feature_names):
        x_up = base_x.copy()
        x_dn = base_x.copy()
        x_up[idx] += delta_pct
        x_dn[idx] = max(0.0, x_dn[idx] - delta_pct)
        pred_up = predict_with_uncertainty(surrogate, x_up).value or 0.0
        pred_dn = predict_with_uncertainty(surrogate, x_dn).value or 0.0
        items.append(
            {
                "feature": name,
                "low_delta": round(pred_dn, 4),
                "high_delta": round(pred_up, 4),
                "swing": round(abs(pred_up - pred_dn), 4),
            }
        )
    items.sort(key=lambda d: d["swing"], reverse=True)
    return items
