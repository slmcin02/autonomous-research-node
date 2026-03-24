import json
from pathlib import Path

from services.config import settings


def get_claim(claim_id: str) -> dict:
    claims_dir = Path(settings.artifacts_dir) / "claims"
    if not claims_dir.exists():
        return {"error": "no claims yet"}
    for file in claims_dir.glob("*.json"):
        payload = json.loads(file.read_text(encoding="utf-8"))
        for claim in payload.get("claims", []):
            if claim.get("claim_id") == claim_id:
                return {"claim": claim, "archive_file": str(file)}
    return {"error": "claim not found"}
