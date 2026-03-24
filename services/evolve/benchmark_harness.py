from services.evolve.openevolve_runner import run_openevolve
from services.evolve.shinkaevolve_runner import run_shinkaevolve


def compare() -> dict:
    return {"baseline": run_openevolve(), "challenger": run_shinkaevolve()}
