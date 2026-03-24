def causal_quality(ci_low: float, ci_high: float) -> str:
    return "stable" if ci_low > 0 else "uncertain"
