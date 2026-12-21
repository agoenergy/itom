"""
Helpers for the tests: run ITOM on the toy scenario like a user would.

The tests run src/run.py on the toy scenario (tests/data/toy/), so they write to the
repository folders input/<scenario>/, output/<scenario>/ and
configs/<scenario>_config.yaml (all ignored by git).
Scenario names of tests start with "toy_test_".
"""

import shutil
import subprocess
import sys
from pathlib import Path

import yaml

REPO_PATH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_PATH / "src"))
sys.path.insert(0, str(REPO_PATH / "tools"))

from toy_scenario import write_toy_input  # noqa: E402

TOY_BASELINE = REPO_PATH / "tests" / "data" / "toy" / "baseline.json"


def gurobi_available() -> bool:
    """
    Check whether Gurobi can solve models of the toy scenario's size.

    The pip package gurobipy comes with a licence limited to 2000 variables and
    constraints; the toy model is larger, so a full licence is needed.

    Returns
    -------
    bool
        True if a model with 2001 variables can be optimised.
    """
    try:
        import gurobipy as gp

        with gp.Env(params={"OutputFlag": 0}) as env, gp.Model(env=env) as model:
            model.addVars(2001)
            model.optimize()
        return True
    except Exception:  # no gurobipy, no licence or size-limited licence
        return False


def write_config(scenario: str, overrides: dict | None = None) -> Path:
    """
    Write configs/<scenario>_config.yaml: the default config with some options changed.

    Parameters
    ----------
    scenario : str
        Scenario name.
    overrides : dict, optional
        Options to change, by config section, e.g. {"framework": {"tinyomo": False}}.

    Returns
    -------
    Path
        The config file written.
    """
    with open(REPO_PATH / "configs" / "default_config.yaml") as f:
        config = yaml.safe_load(f)
    config["model_run_code"] = scenario
    for section, values in (overrides or {}).items():
        config[section].update(values)
    path = REPO_PATH / "configs" / f"{scenario}_config.yaml"
    with open(path, "w") as f:
        yaml.safe_dump(config, f, sort_keys=False)
    return path


def prepare_toy(scenario: str, overrides: dict | None = None) -> None:
    """
    Write the toy scenario's Excel input and config, and remove old results.

    Parameters
    ----------
    scenario : str
        Scenario name.
    overrides : dict, optional
        Config options to change (see write_config).
    """
    write_toy_input(scenario)
    write_config(scenario, overrides)
    # run.py fails in post-processing if the output folder has results of an earlier run
    shutil.rmtree(REPO_PATH / "output" / scenario, ignore_errors=True)


def run_itom(scenario: str, scope: str = "all") -> subprocess.CompletedProcess:
    """
    Run src/run.py for a scenario in a separate process.

    Parameters
    ----------
    scenario : str
        Scenario name.
    scope : str
        Steps to run (run.py -c): all, prepare_input, build_lp, solve_lp or
        build_and_solve_lp.

    Returns
    -------
    subprocess.CompletedProcess
        The finished process, with the log in stdout.

    Raises
    ------
    AssertionError
        If run.py fails; the message holds the end of its log.
    """
    result = subprocess.run(
        [
            sys.executable,
            str(REPO_PATH / "src" / "run.py"),
            "-s",
            scenario,
            "-c",
            scope,
        ],
        cwd=REPO_PATH,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"run.py -s {scenario} -c {scope} failed:\n"
            f"{result.stdout[-3000:]}\n{result.stderr[-3000:]}"
        )
    return result
