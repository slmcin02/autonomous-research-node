from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.causal import dowhy_runner, econml_runner  # noqa: E402
from services.storage.lancedb_store import LanceDBStore  # noqa: E402

GOLDEN_DIR = ROOT / "benchmarks" / "golden"
DEFAULT_OUTPUT_DIR = ROOT / "artifacts" / "eval"

MODE_ENV = {
    "fallback": ROOT / "env" / "fallback.env",
    "mixed": ROOT / "env" / "mixed.env",
    "real": ROOT / "env" / "real.env",
}


@dataclass
class CheckResult:
    name: str
    passed: bool
    details: dict[str, Any]


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _load_env_file(path: Path) -> dict[str, str]:
    loaded: dict[str, str] = {}
    with path.open("r", encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            loaded[key.strip()] = value.strip()
    return loaded


def run_retrieval_eval(output_dir: Path) -> CheckResult:
    docs = _load_json(GOLDEN_DIR / "retrieval_documents.json")
    expectations = _load_json(GOLDEN_DIR / "retrieval_expectations.json")

    store_path = output_dir / "retrieval_store"
    store = LanceDBStore(str(store_path))
    for doc in docs:
        store.ingest_chunks(doc["doc_id"], doc["title"], doc["chunks"], {"fixture": "golden"})

    query_results: list[dict[str, Any]] = []
    recalls: list[float] = []

    for item in expectations:
        top_k = int(item.get("top_k", 3))
        hits = store.query(item["query"], limit=top_k)
        hit_docs = [packet.source_id for packet in hits]
        expected = set(item["expected_doc_ids"])
        found = len(expected.intersection(hit_docs))
        recall = found / max(1, len(expected))
        recalls.append(recall)
        query_results.append(
            {
                "query": item["query"],
                "expected_doc_ids": sorted(expected),
                "hit_doc_ids": hit_docs,
                "recall_at_k": recall,
                "min_recall_at_k": float(item["min_recall_at_k"]),
                "passed": recall >= float(item["min_recall_at_k"]),
            }
        )

    min_recall = min(recalls) if recalls else 0.0
    passed = all(item["passed"] for item in query_results)
    return CheckResult(
        name="retrieval_quality",
        passed=passed,
        details={
            "store_mode": store.mode,
            "store_backend": store.backend,
            "store_status": store.status,
            "min_recall_at_k": min_recall,
            "mean_recall_at_k": sum(recalls) / max(1, len(recalls)),
            "queries": query_results,
        },
    )


def _validate_interval(interval: list[float], min_width: float, max_width: float) -> tuple[bool, float]:
    if len(interval) != 2:
        return False, 0.0
    width = float(interval[1] - interval[0])
    return min_width <= width <= max_width, width


def run_causal_eval() -> CheckResult:
    expectations = _load_json(GOLDEN_DIR / "causal_expectations.json")
    dowhy = dowhy_runner.estimate_effect("treatment", "outcome")
    econml = econml_runner.estimate_heterogeneous_effect()

    failures: list[str] = []

    dowhy_cfg = expectations["dowhy"]
    for key in dowhy_cfg["required_keys"]:
        if key not in dowhy:
            failures.append(f"dowhy_missing_key:{key}")
    if dowhy.get("sample_size", 0) < dowhy_cfg["min_sample_size"]:
        failures.append("dowhy_sample_size_low")
    estimate = float(dowhy.get("estimate", 0.0))
    d_min, d_max = dowhy_cfg["estimate_range"]
    if not (d_min <= estimate <= d_max):
        failures.append("dowhy_estimate_out_of_range")
    interval_ok, interval_width = _validate_interval(
        list(dowhy.get("confidence_interval", [])),
        min_width=float(dowhy_cfg["min_interval_width"]),
        max_width=float(dowhy_cfg["max_interval_width"]),
    )
    if not interval_ok:
        failures.append("dowhy_interval_width_invalid")

    econml_cfg = expectations["econml"]
    for key in econml_cfg["required_keys"]:
        if key not in econml:
            failures.append(f"econml_missing_key:{key}")
    if econml.get("sample_size", 0) < econml_cfg["min_sample_size"]:
        failures.append("econml_sample_size_low")
    ate = float(econml.get("ate", 0.0))
    e_min, e_max = econml_cfg["ate_range"]
    if not (e_min <= ate <= e_max):
        failures.append("econml_ate_out_of_range")
    econml_interval_ok, econml_interval_width = _validate_interval(
        list(econml.get("ate_interval", [])),
        min_width=float(econml_cfg["min_interval_width"]),
        max_width=float(econml_cfg["max_interval_width"]),
    )
    if not econml_interval_ok:
        failures.append("econml_interval_width_invalid")

    return CheckResult(
        name="causal_sanity",
        passed=not failures,
        details={
            "dowhy": {"mode": dowhy.get("mode"), "estimate": estimate, "interval_width": interval_width},
            "econml": {"mode": econml.get("mode"), "ate": ate, "interval_width": econml_interval_width},
            "failures": failures,
        },
    )


def _run_validate(mode: str) -> tuple[int, dict[str, Any]]:
    env = os.environ.copy()
    env.update(_load_env_file(MODE_ENV[mode]))
    proc = subprocess.run(
        [sys.executable, "scripts/validate_integrations.py", "--expect", "any"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    payload = json.loads(proc.stdout)
    return proc.returncode, payload


def run_diagnostics_eval(include_real: bool) -> CheckResult:
    expectations = _load_json(GOLDEN_DIR / "diagnostics_expectations.json")
    modes = ["fallback", "mixed", "real"] if include_real else ["fallback", "mixed"]

    mode_results: dict[str, Any] = {}
    failures: list[str] = []

    for mode in modes:
        exit_code, payload = _run_validate(mode)
        expected = expectations[mode]

        if expected["expect_exit_code"] != exit_code:
            failures.append(f"{mode}_unexpected_exit_code:{exit_code}")

        has_errors = bool(payload.get("errors"))
        if expected["expect_errors"] != has_errors:
            failures.append(f"{mode}_unexpected_errors_flag:{has_errors}")

        for plane, allowed_modes in expected.get("required_modes", {}).items():
            actual_mode = payload.get("modes", {}).get(plane)
            if actual_mode not in allowed_modes:
                failures.append(f"{mode}_{plane}_mode:{actual_mode}")

        for plane, allowed_statuses in expected.get("required_statuses", {}).items():
            actual_status = payload.get("statuses", {}).get(plane)
            if actual_status not in allowed_statuses:
                failures.append(f"{mode}_{plane}_status:{actual_status}")

        mode_results[mode] = {
            "exit_code": exit_code,
            "errors": payload.get("errors", []),
            "modes": payload.get("modes", {}),
            "statuses": payload.get("statuses", {}),
        }

    return CheckResult(
        name="diagnostics_modes",
        passed=not failures,
        details={"modes": mode_results, "failures": failures},
    )


def run_suite(kind: str, output_dir: Path) -> dict[str, Any]:
    include_real = kind in {"full", "regression"}
    checks = [
        run_retrieval_eval(output_dir=output_dir),
        run_causal_eval(),
        run_diagnostics_eval(include_real=include_real),
    ]

    summary = {
        "kind": kind,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "passed": all(check.passed for check in checks),
        "checks": [
            {
                "name": check.name,
                "passed": check.passed,
                "details": check.details,
            }
            for check in checks
        ],
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    artifact = output_dir / f"{kind}-eval-summary.json"
    artifact.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return {"summary": summary, "artifact": str(artifact)}


def render_summary(summary_path: Path) -> int:
    if not summary_path.exists():
        print(f"summary file not found: {summary_path}")
        return 1
    payload = _load_json(summary_path)
    print(f"kind: {payload['kind']}")
    print(f"timestamp_utc: {payload['timestamp_utc']}")
    print(f"overall_passed: {payload['passed']}")
    for check in payload["checks"]:
        status = "PASS" if check["passed"] else "FAIL"
        print(f"- {check['name']}: {status}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluation, benchmark, and regression harness")
    sub = parser.add_subparsers(dest="command", required=True)

    for command in ["fast", "full", "regression"]:
        cmd = sub.add_parser(command, help=f"Run {command} evaluation suite")
        cmd.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))

    summary = sub.add_parser("summary", help="Print concise summary from prior eval artifact")
    summary.add_argument("--input", default=str(DEFAULT_OUTPUT_DIR / "fast-eval-summary.json"))

    args = parser.parse_args()

    if args.command in {"fast", "full", "regression"}:
        result = run_suite(kind=args.command, output_dir=Path(args.output_dir))
        print(json.dumps(result["summary"], indent=2))
        return 0 if result["summary"]["passed"] else 1

    if args.command == "summary":
        return render_summary(Path(args.input))

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
