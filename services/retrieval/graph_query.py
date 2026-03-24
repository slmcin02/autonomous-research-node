def should_expand_graph(query: str) -> bool:
    q = query.lower()
    return any(k in q for k in ["relationship", "multi-hop", "timeline", "provenance"])
