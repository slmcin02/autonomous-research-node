def score_retrieval(found: int, expected: int) -> float:
    return 0.0 if expected == 0 else found / expected
