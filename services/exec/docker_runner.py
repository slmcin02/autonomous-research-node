import subprocess


def run_bounded(command: str) -> dict:
    completed = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=20)
    return {"returncode": completed.returncode, "stdout": completed.stdout[:2000], "stderr": completed.stderr[:2000]}
