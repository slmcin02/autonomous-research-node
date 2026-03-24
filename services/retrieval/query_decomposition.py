def decompose_query(query: str) -> list[str]:
    return [part.strip() for part in query.split(" and ") if part.strip()] or [query]
