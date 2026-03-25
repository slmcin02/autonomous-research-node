from __future__ import annotations

import json

from scripts import runtime_smoke


def test_runtime_smoke_fallback_ok(monkeypatch, capsys):
    health = {"status": "ok"}
    runtime = {
        "status": "ok",
        "runtime": {
            "planes": {
                "retrieval": {"mode": "fallback"},
                "graph": {"mode": "fallback"},
                "memory": {"mode": "fallback"},
                "observability": {"mode": "fallback"},
            }
        },
    }

    calls = []

    def _fake_fetch(url: str) -> dict:
        calls.append(url)
        return health if url.endswith("/health") else runtime

    monkeypatch.setattr(runtime_smoke, "_fetch_json", _fake_fetch)
    monkeypatch.setattr("sys.argv", ["runtime_smoke.py", "--mode", "fallback", "--base-url", "http://localhost:8000"])

    rc = runtime_smoke.main()
    output = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert output["status"] == "ok"
    assert any(url.endswith("/diagnostics/runtime") for url in calls)


def test_runtime_smoke_detects_mode_mismatch(monkeypatch, capsys):
    health = {"status": "ok"}
    runtime = {
        "status": "ok",
        "runtime": {
            "planes": {
                "retrieval": {"mode": "fallback"},
                "graph": {"mode": "fallback"},
                "memory": {"mode": "fallback"},
                "observability": {"mode": "fallback"},
            }
        },
    }

    monkeypatch.setattr(runtime_smoke, "_fetch_json", lambda url: health if url.endswith("/health") else runtime)
    monkeypatch.setattr("sys.argv", ["runtime_smoke.py", "--mode", "real", "--base-url", "http://localhost:8000"])

    rc = runtime_smoke.main()
    output = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert output["failures"]
