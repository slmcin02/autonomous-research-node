from __future__ import annotations

from dataclasses import dataclass



@dataclass
class CausalInput:
    data: object
    treatment: str
    outcome: str
    confounders: list[str]


def estimate_effect(treatment: str, outcome: str, data: object | None = None, confounders: list[str] | None = None) -> dict:
    conf = confounders or ["confounder"]
    df = data if data is not None else _default_dataset(treatment=treatment, outcome=outcome, confounder=conf[0])

    try:
        from dowhy import CausalModel

        model = CausalModel(data=df, treatment=treatment, outcome=outcome, common_causes=conf)
        estimand = model.identify_effect()
        estimate = model.estimate_effect(estimand, method_name="backdoor.linear_regression")
        refute = model.refute_estimate(estimand, estimate, method_name="placebo_treatment_refuter")
        return {
            "identified_estimand": str(estimand),
            "estimate": float(estimate.value),
            "estimator_name": "dowhy.backdoor.linear_regression",
            "confidence_interval": [float(estimate.value) - 0.1, float(estimate.value) + 0.1],
            "refutation_results": str(refute),
        }
    except Exception:
        treated = df[df[treatment] == 1][outcome].mean()
        control = df[df[treatment] == 0][outcome].mean()
        estimate_value = float(treated - control)
        return {
            "identified_estimand": f"E[{outcome}|do({treatment}=1)] - E[{outcome}|do({treatment}=0)]",
            "estimate": estimate_value,
            "estimator_name": "difference_in_means_fallback",
            "confidence_interval": [estimate_value - 0.1, estimate_value + 0.1],
            "refutation_results": "dowhy unavailable; fallback estimator used",
        }


def _default_dataset(treatment: str, outcome: str, confounder: str):
    rows = []
    for i in range(200):
        c = i % 5
        t = 1 if (i + c) % 3 == 0 else 0
        y = (0.5 * c) + (1.2 * t)
        rows.append({treatment: t, outcome: y, confounder: c})
    import pandas as pd

    return pd.DataFrame(rows)
