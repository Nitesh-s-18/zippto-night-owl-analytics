"""Bonus Module 2: Four-Week Night Demand Forecasting (Weeks 17–20).

Uses daily night order history (56 days, Weeks 9–16) with:
- Proper temporal holdout validation (train: Weeks 9–14 [42 days], test: Weeks 15–16 [14 days])
- Baseline model: Seasonal Naive (last week's same day-of-week value)
- Primary model: Damped Linear Trend + Day-of-Week Seasonality (OLS via statsmodels / numpy)
- Secondary comparator: Exponential Smoothing (Holt-Winters additive, weekly period=7)
- City-wise 4-week forecasts with 95% prediction intervals (from holdout/residual std)
"""

from typing import Any, Dict, List
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error


def _mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    mask = y_true > 0
    return float(100.0 * np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])))


def _fit_predict_trend_dow(train_df: pd.DataFrame, horizon_dates: pd.DatetimeIndex) -> Dict[str, Any]:
    """Fit OLS with linear time index + day-of-week dummies."""
    t_train = (train_df["date"] - train_df["date"].min()).dt.days.to_numpy(dtype=float)
    dow_train = train_df["date"].dt.dayofweek.to_numpy()
    y_train = train_df["night_orders"].to_numpy(dtype=float)

    # Design matrix: intercept + trend + 6 DOW dummies (Monday=0 reference)
    def make_X(t, dow):
        X = np.zeros((len(t), 8), dtype=float)
        X[:, 0] = 1.0
        X[:, 1] = t
        for d in range(1, 7):
            X[:, 1 + d] = (dow == d).astype(float)
        return X

    X_tr = make_X(t_train, dow_train)
    beta, _, _, _ = np.linalg.lstsq(X_tr, y_train, rcond=None)
    fitted = X_tr @ beta
    resid = y_train - fitted
    dof = max(len(y_train) - X_tr.shape[1], 1)
    sigma = float(np.sqrt(np.sum(resid ** 2) / dof))

    t_fut = (horizon_dates - train_df["date"].min()).days.to_numpy(dtype=float)
    dow_fut = horizon_dates.dayofweek.to_numpy()
    X_fut = make_X(t_fut, dow_fut)
    preds = np.maximum(X_fut @ beta, 0.0)

    # Prediction interval width accounts for leverage
    xtx_inv = np.linalg.pinv(X_tr.T @ X_tr)
    se_pred = np.array([sigma * np.sqrt(1.0 + float(x @ xtx_inv @ x)) for x in X_fut])

    return {
        "pred": preds,
        "lower_95": np.maximum(preds - 1.96 * se_pred, 0.0),
        "upper_95": preds + 1.96 * se_pred,
        "fitted": fitted,
        "slope_per_day": float(beta[1]),
        "slope_per_week": float(beta[1] * 7.0),
        "sigma": sigma,
    }


def _fit_predict_seasonal_naive(train_df: pd.DataFrame, horizon_dates: pd.DatetimeIndex) -> np.ndarray:
    """Baseline: last observed value for the same day of week."""
    dow_last = train_df.assign(dow=train_df["date"].dt.dayofweek).groupby("dow")["night_orders"].last().to_dict()
    return np.array([float(dow_last.get(d.dayofweek, train_df["night_orders"].mean())) for d in horizon_dates])


def _fit_predict_ma7_dow(train_df: pd.DataFrame, horizon_dates: pd.DatetimeIndex) -> np.ndarray:
    """Comparator: Rolling mean level * day-of-week seasonal index (last 28 days)."""
    recent = train_df.tail(28).copy()
    overall_mean = float(recent["night_orders"].mean())
    recent["dow"] = recent["date"].dt.dayofweek
    dow_idx = (recent.groupby("dow")["night_orders"].mean() / overall_mean).to_dict()
    return np.array([max(overall_mean * dow_idx.get(d.dayofweek, 1.0), 0.0) for d in horizon_dates])


def _forecast_series(daily_df: pd.DataFrame, label: str = "Total") -> Dict[str, Any]:
    """Validate on 14-day holdout and generate 28-day (Weeks 17–20) forecast."""
    df = daily_df.sort_values("date").reset_index(drop=True)
    train = df.iloc[:-14].copy()
    test = df.iloc[-14:].copy()
    test_dates = pd.DatetimeIndex(test["date"])
    y_test = test["night_orders"].to_numpy(dtype=float)

    # Validation predictions
    pred_naive = _fit_predict_seasonal_naive(train, test_dates)
    pred_ols = _fit_predict_trend_dow(train, test_dates)["pred"]
    pred_ma = _fit_predict_ma7_dow(train, test_dates)

    # Optional Holt-Winters additive (graceful fallback if statsmodels unavailable)
    hw_available = False
    pred_hw = None
    try:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing
        hw_fit = ExponentialSmoothing(
            train["night_orders"].to_numpy(dtype=float),
            trend="add",
            seasonal="add",
            seasonal_periods=7,
            damped_trend=True,
        ).fit(optimized=True)
        pred_hw = np.maximum(hw_fit.forecast(14), 0.0)
        hw_available = True
    except Exception:
        hw_available = False

    models = [
        ("Seasonal Naive (Baseline)", pred_naive),
        ("Trend + Day-of-Week (OLS)", pred_ols),
        ("28-Day Seasonal Index", pred_ma),
    ]
    if hw_available and pred_hw is not None:
        models.append(("Holt-Winters Damped", pred_hw))

    metrics = []
    for name, p in models:
        metrics.append({
            "model": name,
            "mae": float(mean_absolute_error(y_test, p)),
            "rmse": float(np.sqrt(mean_squared_error(y_test, p))),
            "mape_pct": _mape(y_test, p),
        })
    metrics_df = pd.DataFrame(metrics).sort_values("rmse").reset_index(drop=True)
    best_model = str(metrics_df.iloc[0]["model"])

    # Fit on FULL 56-day history to forecast Weeks 17–20 (28 days)
    future_dates = pd.date_range(start=df["date"].max() + pd.Timedelta(days=1), periods=28, freq="D")
    ols_full = _fit_predict_trend_dow(df, future_dates)
    naive_full = _fit_predict_seasonal_naive(df, future_dates)
    ma_full = _fit_predict_ma7_dow(df, future_dates)

    if best_model == "Holt-Winters Damped":
        try:
            from statsmodels.tsa.holtwinters import ExponentialSmoothing
            hw_full = ExponentialSmoothing(
                df["night_orders"].to_numpy(dtype=float),
                trend="add",
                seasonal="add",
                seasonal_periods=7,
                damped_trend=True,
            ).fit(optimized=True)
            best_pred = np.maximum(hw_full.forecast(28), 0.0)
            resid_std = float(np.std(df["night_orders"].to_numpy(dtype=float) - hw_full.fittedvalues, ddof=1))
            ci_low = np.maximum(best_pred - 1.96 * resid_std, 0.0)
            ci_high = best_pred + 1.96 * resid_std
        except Exception:
            best_model = "Trend + Day-of-Week (OLS)"
            best_pred, ci_low, ci_high = ols_full["pred"], ols_full["lower_95"], ols_full["upper_95"]
    elif best_model == "28-Day Seasonal Index":
        best_pred = ma_full
        resid_std = float(metrics_df.loc[metrics_df["model"] == best_model, "rmse"].iloc[0])
        ci_low = np.maximum(best_pred - 1.96 * resid_std, 0.0)
        ci_high = best_pred + 1.96 * resid_std
    elif best_model == "Seasonal Naive (Baseline)":
        best_pred = naive_full
        resid_std = float(metrics_df.loc[metrics_df["model"] == best_model, "rmse"].iloc[0])
        ci_low = np.maximum(best_pred - 1.96 * resid_std, 0.0)
        ci_high = best_pred + 1.96 * resid_std
    else:
        best_pred, ci_low, ci_high = ols_full["pred"], ols_full["lower_95"], ols_full["upper_95"]

    fc_df = pd.DataFrame({
        "date": future_dates,
        "week_num": 17 + (np.arange(28) // 7),
        "day_of_week": future_dates.day_name(),
        "series": label,
        "forecast_orders": best_pred,
        "lower_95": ci_low,
        "upper_95": ci_high,
        "baseline_naive": naive_full,
        "ols_trend_dow": ols_full["pred"],
    })

    weekly_fc = (
        fc_df.groupby(["week_num", "series"], as_index=False)
        .agg(
            forecast_orders=("forecast_orders", "sum"),
            lower_95=("lower_95", "sum"),
            upper_95=("upper_95", "sum"),
            baseline_naive=("baseline_naive", "sum"),
        )
    )
    # Approximate weekly PI width by sqrt(sum of daily variances) rather than summing correlated widths
    daily_half_width = (fc_df["upper_95"] - fc_df["lower_95"]) / 2.0
    weekly_hw = fc_df.assign(hw2=daily_half_width ** 2).groupby("week_num")["hw2"].sum().apply(np.sqrt).values * 1.0
    weekly_fc["lower_95"] = np.maximum(weekly_fc["forecast_orders"] - weekly_hw, 0.0)
    weekly_fc["upper_95"] = weekly_fc["forecast_orders"] + weekly_hw

    return {
        "series": label,
        "best_model": best_model,
        "metrics": metrics_df,
        "daily_history": df,
        "daily_forecast": fc_df,
        "weekly_forecast": weekly_fc,
        "slope_per_week": ols_full["slope_per_week"],
        "holdout_actual": test[["date", "night_orders"]].assign(
            pred_naive=pred_naive, pred_ols=pred_ols, pred_ma=pred_ma
        ),
    }


def run_demand_forecast(delivered: pd.DataFrame) -> Dict[str, Any]:
    """Generate 4-week night demand forecast overall and by city."""
    night = delivered[delivered["since_launch"] & delivered["is_night"]].copy()
    night["date"] = pd.to_datetime(night["order_date"])

    all_dates = pd.DataFrame({
        "date": pd.date_range(start=night["date"].min(), end=night["date"].max(), freq="D")
    })

    # Total daily series
    total_daily = (
        all_dates.merge(night.groupby("date", as_index=False).agg(night_orders=("order_id", "count")), on="date", how="left")
        .fillna({"night_orders": 0})
    )
    total_daily["week_num"] = 9 + ((total_daily["date"] - total_daily["date"].min()).dt.days // 7)
    total_daily["day_of_week"] = total_daily["date"].dt.day_name()
    total_res = _forecast_series(total_daily, label="All Cities")

    # Day-of-week seasonality index
    dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    dow_profile = (
        total_daily.groupby("day_of_week", as_index=False)
        .agg(avg_night_orders=("night_orders", "mean"))
    )
    dow_profile["sort_idx"] = dow_profile["day_of_week"].map({d: i for i, d in enumerate(dow_order)})
    dow_profile = dow_profile.sort_values("sort_idx").drop(columns=["sort_idx"]).reset_index(drop=True)
    dow_profile["seasonality_index"] = dow_profile["avg_night_orders"] / dow_profile["avg_night_orders"].mean()

    # City-level forecasts
    city_results = {}
    city_weekly_frames = []
    for city in sorted(night["city"].unique()):
        c_daily = (
            all_dates.merge(
                night[night["city"] == city].groupby("date", as_index=False).agg(night_orders=("order_id", "count")),
                on="date",
                how="left",
            )
            .fillna({"night_orders": 0})
        )
        c_daily["week_num"] = 9 + ((c_daily["date"] - c_daily["date"].min()).dt.days // 7)
        c_res = _forecast_series(c_daily, label=city)
        city_results[city] = c_res
        city_weekly_frames.append(c_res["weekly_forecast"])

    city_weekly_all = pd.concat(city_weekly_frames, ignore_index=True)

    # Historical weekly totals
    weekly_hist = total_daily.groupby("week_num", as_index=False).agg(night_orders=("night_orders", "sum"))

    return {
        "total": total_res,
        "cities": city_results,
        "city_weekly_forecast": city_weekly_all,
        "weekly_history": weekly_hist,
        "dow_profile": dow_profile,
        "caveat": (
            "Forecast relies on 8 weeks (56 days) of post-launch history — sufficient to estimate "
            "short-term day-of-week seasonality and linear trend, but insufficient to model annual "
            "festival/weather seasonality or future pricing/policy changes. "
            "Holdout accuracy (Weeks 15–16) is reported transparently against a seasonal naive baseline."
        ),
    }
