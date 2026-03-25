from __future__ import annotations



def estimate_heterogeneous_effect(data: object | None = None, treatment: str = "treatment", outcome: str = "outcome") -> dict:
    df = data if data is not None else _default_dataset(treatment=treatment, outcome=outcome)
    x_cols = [c for c in df.columns if c not in {treatment, outcome}]

    try:
        from econml.dml import LinearDML

        model = LinearDML(random_state=0)
        y = df[outcome].to_numpy()
        t = df[treatment].to_numpy()
        x = df[x_cols].to_numpy() if x_cols else None
        model.fit(y, t, X=x)
        cate = model.effect(X=x)
        ate = float(cate.mean())
        return {"model": "econml.LinearDML", "ate": ate, "cate_min": float(cate.min()), "cate_max": float(cate.max())}
    except Exception:
        treated = df[df[treatment] == 1][outcome].mean()
        control = df[df[treatment] == 0][outcome].mean()
        ate = float(treated - control)
        return {"model": "fallback.diff_in_means", "ate": ate, "cate_min": ate, "cate_max": ate}


def _default_dataset(treatment: str, outcome: str):
    rows = []
    for i in range(200):
        x1 = (i % 7) / 7.0
        x2 = (i % 11) / 11.0
        t = 1 if (x1 + x2) > 0.8 else 0
        y = (0.8 * t) + (0.2 * x1) - (0.1 * x2)
        rows.append({"x1": x1, "x2": x2, treatment: t, outcome: y})
    import pandas as pd

    return pd.DataFrame(rows)
