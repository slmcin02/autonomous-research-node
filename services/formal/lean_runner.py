from pathlib import Path


def verify_statement(statement: str, out_dir: str) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    lean_file = out / "proof.lean"
    lean_file.write_text(f"-- auto-generated\n-- statement: {statement}\n", encoding="utf-8")
    return {"verified": False, "lean_file_path": str(lean_file), "errors": ["proof omitted"], "proof_summary": "scaffold only"}
