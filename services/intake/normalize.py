def normalize_record(record: dict) -> dict:
    return {"title": record.get("title", ""), "source": record.get("source", "unknown")}
