from services.retrieval.chunking import semantic_chunk


def test_semantic_chunk_splits():
    text = "word " * 900
    chunks = semantic_chunk(text, chunk_size=300)
    assert len(chunks) == 3
