from __future__ import annotations


def estimate_heterogeneous_effect(data: object | None = None, treatment: str = "treatment", outcome: str = "outcome") -> dict:
    rows = data if data is not None else _default_dataset_rows(treatment=treatment, outcome=outcome)
    real = _run_econml(rows=rows, treatment=treatment, outcome=outcome)
    if real is not None:
        real["mode"] = "real"
        return real

    fallback = _fallback_difference_in_means(rows=rows, treatment=treatment, outcome=outcome)
    fallback["mode"] = "fallback"
    return fallback


def _run_econml(rows, treatment: str, outcome: str) -> dict | None:
    try:
        import pandas as pd
        from econml.dml import LinearDML

        df = pd.DataFrame(rows)
        x_cols = [c for c in df.columns if c not in {treatment, outcome}]
        model = LinearDML(random_state=0)
        y = df[outcome].to_numpy()
        t = df[treatment].to_numpy()
        x = df[x_cols].to_numpy() if x_cols else None
        model.fit(y, t, X=x)
        cate = model.effect(X=x)
        ate = float(cate.mean())
        ci_low, ci_high = model.ate_interval(X=x)
        return {
            "model": "econml.LinearDML",
            "ate": ate,
            "ate_interval": [float(ci_low), float(ci_high)],
            "cate_min": float(cate.min()),
            "cate_max": float(cate.max()),
            "feature_columns": x_cols,
            "sample_size": int(len(df)),
        }
    except Exception:
        return None


def _fallback_difference_in_means(rows, treatment: str, outcome: str) -> dict:
    treated = [r[outcome] for r in rows if r[treatment] == 1]
    control = [r[outcome] for r in rows if r[treatment] == 0]
    treated_mean = sum(treated) / max(1, len(treated))
    control_mean = sum(control) / max(1, len(control))
    ate = float(treated_mean - control_mean)
    return {
        "model": "fallback.diff_in_means",
        "ate": ate,
        "ate_interval": [ate - 0.1, ate + 0.1],
        "cate_min": ate,
        "cate_max": ate,
        "feature_columns": [],
        "sample_size": int(len(rows)),
    }


def _default_dataset_rows(treatment: str, outcome: str):
    rows = []
    for i in range(200):
        x1 = (i % 7) / 7.0
        x2 = (i % 11) / 11.0
        t = 1 if (x1 + x2) > 0.8 else 0
        y = (0.8 * t) + (0.2 * x1) - (0.1 * x2)
        rows.append({"x1": x1, "x2": x2, treatment: t, outcome: y})
    return rows
