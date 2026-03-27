from __future__ import annotations

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    from scripts.validate_epistemic_eval_artifacts import main

    raise SystemExit(main())
