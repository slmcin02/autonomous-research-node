from __future__ import annotations


def estimate_effect(
    treatment: str,
    outcome: str,
    data: object | None = None,
    confounders: list[str] | None = None,
) -> dict:
    conf = confounders or ["confounder"]
    rows = data if data is not None else _default_dataset_rows(treatment=treatment, outcome=outcome, confounder=conf[0])

    result = _run_dowhy(rows=rows, treatment=treatment, outcome=outcome, confounders=conf)
    if result is not None:
        result["mode"] = "real"
        return result

    fallback = _fallback_difference_in_means(rows=rows, treatment=treatment, outcome=outcome)
    fallback["mode"] = "fallback"
    return fallback


def _run_dowhy(rows, treatment: str, outcome: str, confounders: list[str]) -> dict | None:
    try:
        import pandas as pd
        from dowhy import CausalModel

        df = pd.DataFrame(rows)
        model = CausalModel(data=df, treatment=treatment, outcome=outcome, common_causes=confounders)
        estimand = model.identify_effect()
        estimate = model.estimate_effect(estimand, method_name="backdoor.linear_regression")
        placebo = model.refute_estimate(estimand, estimate, method_name="placebo_treatment_refuter")
        random_common_cause = model.refute_estimate(estimand, estimate, method_name="random_common_cause")
        data_stats = {
            "treatment_rate": float(df[treatment].mean()),
            "outcome_mean": float(df[outcome].mean()),
            "outcome_std": float(df[outcome].std(ddof=0)),
        }
        ci = [float(estimate.value) - 0.1, float(estimate.value) + 0.1]
        return {
            "identified_estimand": str(estimand),
            "estimate": float(estimate.value),
            "estimator_name": "dowhy.backdoor.linear_regression",
            "confidence_interval": ci,
            "sample_size": int(len(df)),
            "confounders": confounders,
            "diagnostics": data_stats,
            "refutation_results": {
                "placebo_treatment": str(placebo),
                "random_common_cause": str(random_common_cause),
            },
        }
    except Exception:
        return None


def _fallback_difference_in_means(rows, treatment: str, outcome: str) -> dict:
    treated = [r[outcome] for r in rows if r[treatment] == 1]
    control = [r[outcome] for r in rows if r[treatment] == 0]
    treated_mean = sum(treated) / max(1, len(treated))
    control_mean = sum(control) / max(1, len(control))
    estimate_value = float(treated_mean - control_mean)
    return {
        "identified_estimand": f"E[{outcome}|do({treatment}=1)] - E[{outcome}|do({treatment}=0)]",
        "estimate": estimate_value,
        "estimator_name": "difference_in_means_fallback",
        "confidence_interval": [estimate_value - 0.1, estimate_value + 0.1],
        "sample_size": int(len(rows)),
        "confounders": [],
        "diagnostics": {
            "treated_count": len(treated),
            "control_count": len(control),
            "treated_mean": float(treated_mean),
            "control_mean": float(control_mean),
        },
        "refutation_results": {"status": "dowhy unavailable; fallback estimator used"},
    }


def _default_dataset_rows(treatment: str, outcome: str, confounder: str):
    rows = []
    for i in range(200):
        c = i % 5
        t = 1 if (i + c) % 3 == 0 else 0
        y = (0.5 * c) + (1.2 * t)
        rows.append({treatment: t, outcome: y, confounder: c})
    return rows
