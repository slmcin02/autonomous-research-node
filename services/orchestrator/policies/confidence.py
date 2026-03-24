def downgrade(confidence: float, amount: float = 0.15) -> float:
    return max(0.0, round(confidence - amount, 3))
