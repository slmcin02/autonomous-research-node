def pipeline_complete(node_progress: list[str]) -> bool:
    required = {"planner", "retriever", "analyst", "critic", "causal_refuter", "formal_verifier", "executor", "archivist"}
    return required.issubset(set(node_progress))
