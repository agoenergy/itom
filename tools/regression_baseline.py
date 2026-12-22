#!/usr/bin/env python3
"""
Record the key results of a model run as baseline and compare later runs with it.

A baseline is a small JSON file with the objective value and the key results of a run,
aggregated by year: total and new capacity and activity per technology, emissions per
emission type and discounted costs per region. Record it with the code version you trust
(e.g. the last release), then compare each run of a changed code version with it::

    python tools/regression_baseline.py record SCENARIO
    python tools/regression_baseline.py compare SCENARIO

Both commands read the result files output/SCENARIO/SCENARIO_<Variable>.csv that run.py
writes with either framework (tinyomo or Pyomo). The baseline is saved to
baselines/SCENARIO.json unless --baseline names another file.

compare exits with code 1 if the objective differs by more than the relative tolerance
(--rtol) or the run has no results. Differences in the key results are always listed; as they can also come from
an alternative optimum with the same objective, they only fail the comparison with
--strict.
"""

import argparse
import datetime
import json
import logging
import math
import sys
from pathlib import Path

import pandas as pd
import yaml

logger = logging.getLogger(__name__)

REPO_PATH = Path(__file__).resolve().parents[1]

# Key results: variable -> index columns kept (the other index columns are summed over)
KEY_RESULTS = {
    "TotalCapacity": ["TECHNOLOGY", "YEAR"],
    "NewCapacity": ["TECHNOLOGY", "YEAR"],
    "Activity": ["TECHNOLOGY", "YEAR"],
    "AnnualEmissions": ["EMISSION", "YEAR"],
    "TotalDiscountedCost": ["REGION", "YEAR"],
}
# The objective is the sum of this variable over all regions
OBJECTIVE_VARIABLE = "ModelPeriodCostByRegion"
# Version information kept from run_info.yaml (not the host name)
RUN_INFO_KEYS = ["itom_version", "git_commit", "git_uncommitted_changes", "started"]
# Number of differing key results listed by compare
MAX_LISTED = 30


def read_variable(output_path: Path, scenario: str, variable: str) -> pd.DataFrame:
    """
    Read the result file of one variable.

    Parameters
    ----------
    output_path : Path
        Output folder of the run (output/<scenario>).
    scenario : str
        Scenario name, the prefix of the result files.
    variable : str
        Variable name, e.g. "TotalCapacity".

    Returns
    -------
    pd.DataFrame
        Index columns (e.g. REGION, TECHNOLOGY, YEAR) and the value in the last column.
        Empty if the run wrote no file for the variable.
    """
    path = output_path / f"{scenario}_{variable}.csv"
    if not path.is_file():
        logger.warning("No result file %s, the variable counts as 0.", path)
        return pd.DataFrame()
    return pd.read_csv(path, encoding="ISO-8859-1")


def summarise_run(output_path: Path, scenario: str) -> dict:
    """
    Compute the objective and the key results of a run.

    Parameters
    ----------
    output_path : Path
        Output folder of the run (output/<scenario>).
    scenario : str
        Scenario name, the prefix of the result files.

    Returns
    -------
    dict
        ``{"objective": float, "key_results": {key: float}}`` with keys like
        "TotalCapacity|BF_BOF|2030". Values are in the model units
        (see configs/default_var_units.csv).

    Raises
    ------
    FileNotFoundError
        If the run wrote no objective, i.e. it failed or was not solved.

    Examples
    --------
    >>> summary = summarise_run(Path("output/demo"), "demo")  # doctest: +SKIP
    >>> summary["objective"]  # doctest: +SKIP
    1234567.8
    """
    # Without the objective there is no solved run. Other variables may have no file, as
    # tinyomo only writes variables with non-zero values.
    objective_path = output_path / f"{scenario}_{OBJECTIVE_VARIABLE}.csv"
    if not objective_path.is_file():
        raise FileNotFoundError(
            f"No results of {scenario}: {objective_path} is missing. "
            "Check that the model run finished."
        )
    costs = read_variable(output_path, scenario, OBJECTIVE_VARIABLE)
    objective = float(costs.iloc[:, -1].sum())

    key_results = {}
    for variable, columns in KEY_RESULTS.items():
        values = read_variable(output_path, scenario, variable)
        if values.empty:
            continue
        # Sum over the index columns that are not kept, e.g. over REGION
        totals = values.groupby(columns)[values.columns[-1]].sum()
        for index, value in totals.items():
            key = "|".join([variable] + [str(i) for i in index])
            key_results[key] = float(value)
    return {"objective": objective, "key_results": key_results}


def run_metadata(output_path: Path) -> dict:
    """
    Return the version information of the last run in output_path/run_info.yaml.

    Parameters
    ----------
    output_path : Path
        Output folder of the run.

    Returns
    -------
    dict
        ITOM version, git commit and start time of the last entry of run_info.yaml,
        or an empty dict.
    """
    path = output_path / "run_info.yaml"
    if not path.is_file():
        return {}
    with open(path) as f:
        runs = (yaml.safe_load(f) or {}).get("runs", [])
    return {k: v for k, v in runs[-1].items() if k in RUN_INFO_KEYS} if runs else {}


def record(output_path: Path, scenario: str, baseline_path: Path) -> dict:
    """
    Save the summary of a run as baseline.

    Parameters
    ----------
    output_path : Path
        Output folder of the run.
    scenario : str
        Scenario name.
    baseline_path : Path
        JSON file to write.

    Returns
    -------
    dict
        The baseline that was written.
    """
    baseline = {
        "scenario": scenario,
        "recorded": datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="seconds"
        ),
        "run_info": run_metadata(output_path),
        **summarise_run(output_path, scenario),
    }
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    with open(baseline_path, "w") as f:
        json.dump(baseline, f, indent=1, sort_keys=False, default=str)
    logger.info(
        "Baseline of %s written to %s (objective %.10g, %d key results).",
        scenario,
        baseline_path,
        baseline["objective"],
        len(baseline["key_results"]),
    )
    return baseline


def compare(
    summary: dict, baseline: dict, rtol: float = 1e-6, atol: float = 1e-6
) -> tuple[bool, list[tuple[str, float, float]]]:
    """
    Compare the summary of a run with a baseline.

    Parameters
    ----------
    summary : dict
        Summary of the new run, from summarise_run().
    baseline : dict
        Baseline, from record() or the baseline JSON file.
    rtol, atol : float
        Relative and absolute tolerance: a and b are equal if
        |a - b| <= max(rtol * max(|a|, |b|), atol).

    Returns
    -------
    tuple[bool, list[tuple[str, float, float]]]
        Whether the objective is equal, and the differing key results as
        (key, baseline value, new value). A key result missing on one side counts as 0.
    """
    objective_equal = math.isclose(
        summary["objective"], baseline["objective"], rel_tol=rtol, abs_tol=atol
    )
    new, old = summary["key_results"], baseline["key_results"]
    differences = []
    for key in sorted(set(new) | set(old)):
        a, b = old.get(key, 0.0), new.get(key, 0.0)
        if not math.isclose(a, b, rel_tol=rtol, abs_tol=atol):
            differences.append((key, a, b))
    return objective_equal, differences


def main() -> None:
    """Command line: record or compare a regression baseline."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=["record", "compare"])
    parser.add_argument("scenario", help="scenario name (output/<scenario>/)")
    parser.add_argument("--output-dir", type=Path, help="default: output/<scenario>")
    parser.add_argument(
        "--baseline",
        type=Path,
        help="baseline JSON (default: baselines/<scenario>.json)",
    )
    parser.add_argument("--rtol", type=float, default=1e-6, help="relative tolerance")
    parser.add_argument(
        "--strict", action="store_true", help="also fail on key result differences"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    output_path = args.output_dir or REPO_PATH / "output" / args.scenario
    baseline_path = args.baseline or REPO_PATH / "baselines" / f"{args.scenario}.json"

    if args.command == "record":
        try:
            record(output_path, args.scenario, baseline_path)
        except FileNotFoundError as error:
            sys.exit(str(error))
        return

    with open(baseline_path) as f:
        baseline = json.load(f)
    try:
        summary = summarise_run(output_path, args.scenario)
    except FileNotFoundError as error:
        sys.exit(str(error))
    objective_equal, differences = compare(summary, baseline, rtol=args.rtol)

    change = (
        summary["objective"] / baseline["objective"] - 1 if baseline["objective"] else 0
    )
    logger.info(
        "Objective: baseline %.10g, new %.10g (%+.3g %%) -> %s",
        baseline["objective"],
        summary["objective"],
        100 * change,
        "same" if objective_equal else "DIFFERENT",
    )
    logger.info(
        "Key results: %d of %d differ",
        len(differences),
        len(set(summary["key_results"]) | set(baseline["key_results"])),
    )
    for key, old, new in differences[:MAX_LISTED]:
        logger.info("  %-50s %14.6g -> %14.6g", key, old, new)
    if len(differences) > MAX_LISTED:
        logger.info("  ... and %d more", len(differences) - MAX_LISTED)
    if not objective_equal or (args.strict and differences):
        sys.exit(1)


if __name__ == "__main__":
    main()
