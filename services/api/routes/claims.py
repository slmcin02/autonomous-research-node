import json
import re
from pathlib import Path

from services.config import get_settings


def get_claim(claim_id: str) -> dict:
    missing = {"error": "claim not found"}
    if not re.fullmatch(r"cl_[0-9a-f]{12}", claim_id):
        return missing
    try:
        base = Path(get_settings().artifacts_dir).resolve()
        claims_dir = base / "claims"
        path = claims_dir / f"{claim_id}.json"
        if claims_dir.resolve() != claims_dir or path.resolve() != path or not path.is_file():
            return missing
        payload = path.read_text(encoding="utf-8")
        record = json.loads(payload)
        if not isinstance(record, dict) or record.get("claim_id") != claim_id:
            return missing
    except (OSError, ValueError, UnicodeError, RuntimeError):
        return missing
    return {"claim_id": claim_id, "payload": payload}
