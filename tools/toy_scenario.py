#!/usr/bin/env python3
"""
Write the toy scenario as Excel input file, so that it can be run like a real scenario.

The toy scenario (tests/data/toy/, one csv file per sheet) is a small steel system with
two regions, three sites, two transport hubs and three 10-year periods. It uses the
transport hub, retrofit and impurity features, a pipeline and a CO2 price. Tests and
demos run it with::

    python tools/toy_scenario.py demo      # writes input/demo/demo_input.xlsx
    python src/run.py -s demo

The values are made up; they only need to give a model that solves fast and uses
most of the constraints.
"""

import argparse
import csv
import logging
from pathlib import Path

from openpyxl import Workbook

logger = logging.getLogger(__name__)

REPO_PATH = Path(__file__).resolve().parents[1]
TOY_CSV_PATH = REPO_PATH / "tests" / "data" / "toy"

# Excel sheet names have at most 31 characters: these parameters have shorter sheet
# names, which helpers/data2csv.py maps back to the parameter names.
SHEET_NAMES = {
    "LocalTotalAnnualMaxCapacityInvestment": "LocalAnnualMax...Investment",
    "LocalTotalAnnualMinCapacityInvestment": "LocalAnnualMin...Investment",
    "TotalTechnologyAnnualActivityLowerLimit": "Total...AnnualActivityLoLimit",
    "TotalTechnologyAnnualActivityUpperLimit": "Total...AnnualActivityUpLimit",
    "TotalTechnologyAnnualProductionLowerLimit": "Total...AnnualProductionLoLimit",
}


def _cell(text: str) -> int | float | str:
    """Convert a csv field to a number where possible."""
    for convert in (int, float):
        try:
            return convert(text)
        except ValueError:
            pass
    return text


def write_toy_input(scenario: str, repo_path: Path = REPO_PATH) -> Path:
    """
    Write the toy scenario to input/<scenario>/<scenario>_input.xlsx.

    Parameters
    ----------
    scenario : str
        Scenario name, used for the folder and file name.
    repo_path : Path
        Root of the ITOM repository.

    Returns
    -------
    Path
        The Excel file written.

    Examples
    --------
    >>> write_toy_input("demo")  # doctest: +SKIP
    PosixPath('.../input/demo/demo_input.xlsx')
    """
    workbook = Workbook()
    workbook.remove(workbook.active)
    for csv_path in sorted(TOY_CSV_PATH.glob("*.csv")):
        sheet = workbook.create_sheet(SHEET_NAMES.get(csv_path.stem, csv_path.stem))
        with open(csv_path, newline="") as f:
            for i, row in enumerate(csv.reader(f)):
                # Header row stays text, data rows become numbers where possible
                sheet.append(row if i == 0 else [_cell(x) for x in row])

    xlsx_path = repo_path / "input" / scenario / f"{scenario}_input.xlsx"
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(xlsx_path)
    logger.info("Toy scenario written to %s", xlsx_path)
    return xlsx_path


def main() -> None:
    """Command line: write the toy scenario for a scenario name."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scenario", help="scenario name, e.g. demo")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    write_toy_input(args.scenario)


if __name__ == "__main__":
    main()
