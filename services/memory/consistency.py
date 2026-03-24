def check_plane_write(plane: str, operation: str) -> bool:
    invalid = {
        ("mem0", "claim_truth"),
        ("lancedb", "session_memory"),
        ("duckdb", "raw_corpus"),
    }
    return (plane, operation) not in invalid
