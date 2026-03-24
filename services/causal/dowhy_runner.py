def estimate_effect(treatment: str, outcome: str) -> dict:
    return {
        "identified_estimand": f"E[{outcome}|do({treatment}=1)] - E[{outcome}|do({treatment}=0)]",
        "estimate": 0.12,
        "estimator_name": "mock_backdoor_linear",
        "confidence_interval": [0.05, 0.19],
        "refutation_results": "placebo_refuter_pass",
    }
