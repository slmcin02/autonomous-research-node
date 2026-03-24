def semantic_chunk(text: str, chunk_size: int = 400) -> list[str]:
    words = text.split()
    if not words:
        return []
    return [" ".join(words[i:i + chunk_size]) for i in range(0, len(words), chunk_size)]
