from pathlib import Path

from services.config import get_settings


def get_claim(claim_id: str) -> dict:
    settings = get_settings()
    claims_dir = Path(settings.artifacts_dir) / "claims"
    path = claims_dir / f"{claim_id}.json"
    if not path.exists():
        return {"error": "claim not found"}
    return {"claim_id": claim_id, "payload": path.read_text(encoding="utf-8")}
