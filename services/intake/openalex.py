def search_openalex(query: str) -> list[dict]:
    return [{"title": f"OpenAlex result for {query}", "source": "openalex"}]
