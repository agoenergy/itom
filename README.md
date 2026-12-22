
# ITOM - Industry Transformation Optimisation Model

**Welcome to ITOM - the Industry Transformation Optimisation Model framework.**[^1]

With this framework you have all the building blocks you need to generate full-fledged systems optimisation models that you can apply to explore future pathways for the basic industries.

ITOM is meant for geographically detailed techno-economic bottom-up linear optimisation model. It optimises investments in production assets and plant operations, generating cost-optimal pathways towards future production networks in the industrial sectors that you have defined. It can account for single plants or production sites and the infrastructure between them. The minimum total cost solution is constrained by boundary conditions defined by the modeller such as emission limits, waste and scrap availability, and quality requirements for final products.

[^1]: Before being open sourced in this repository, ITOM was developped and applied in a number of projects under the name WISEE EDM-I (Wuppertal Institute System model architecture for Energy and Emission scenarios Energy Demand Model - Invest).

# Acknowledgement
* ITOM's structure and philosophy is inspired from **OSeMOSYS - the Open Source energy MOdelling SYStem** (Howells *et al.*, 2011).[^2]
* The development for this repository was funded in part by:
    - the German Federal Ministry for Economic Affairs and Climate Action (BMWK) under Grant Aggreement Number 03EI5003A (research project [GreenFeed - Green Feedstock for a Sustainable Chemistry](https://wupperinst.org/en/p/wi/p/s/pd/1993)). All responsibility for the content of this repository lies with the authors.
    - the European Union (EU) under Grant Agreement Number 101137606 (HORIZON EUROPE Research and Innovation Action project [TRANSIENCE - TRANSItioning towards an Efficient, carbon-Neutral Circular European industry](https://www.transience.eu/)). Views and opinions expressed are however those of the author(s) only and do not necessarily reflect those of the European Union or the European Health and Digital Executive Agency (HaDEA). Neither the European Union nor the granting authority can be held responsible for them.

[^2]: Mark Howells, Holger Rogner, Neil Strachan, Charles Heaps, Hillard Huntington, Socrates Kypreos, Alison Hughes, Semida Silveira, Joe DeCarolis, Morgan Bazillian, Alexander Roehrl,
*OSeMOSYS: The Open Source Energy Modeling System: An introduction to its ethos, structure and development*,
Energy Policy, Volume 39, Issue 10, 2011, Pages 5850-5870,
ISSN 0301-4215, https://doi.org/10.1016/j.enpol.2011.06.033.
Repository: https://github.com/OSeMOSYS/OSeMOSYS

# Installation
 - Download a [release](https://github.com/wupperinst/itom/releases) (recommended for reproducible model runs) or `git clone` this repository.
 - Either install [pixi](https://pixi.sh) (Linux, macOS, or WSL on Windows), which installs everything else on first use, and run
   the commands [below](#commands),
 - or install the requirements in a [python virtual environment](https://packaging.python.org/en/latest/guides/installing-using-pip-and-virtual-environments/)
   and run `python3 src/run.py -s SCENARIO_NAME` from the repo's folder.

The input data must be prepared in the required format as `input/SCENARIO_NAME/SCENARIO_NAME_input.xlsx`.

# Commands
With pixi, run these from the repo's folder (`pixi task list` shows them too):

| Command | What it does |
|---|---|
| `pixi run demo` | Writes the toy scenario and solves it |
| `pixi run model SCENARIO` | Runs a scenario from the Excel input to the results |
| `pixi run prepare SCENARIO` | Only converts the Excel input to csv files and checks it |
| `pixi run solve SCENARIO` | Builds and solves the model from the prepared csv files |
| `pixi run record SCENARIO` | Saves the results of the last run as baseline |
| `pixi run compare SCENARIO` | Compares the last run with the baseline |
| `pixi run test` | Runs the tests |

Further arguments go to the command, e.g. `pixi run compare SCENARIO --strict`. All tasks that solve the model with the default
config need a full Gurobi licence. `gurobipy` is pinned to 13.0.3 in `pixi.toml`, as a licence for Gurobi 13 does not
work with Gurobi 14.

 <!-- stop parsing here on readthedocs -->

# Applications
This repo is limited to the ITOM framework itself, without data to model industrial sectors.
However, extensive model applications of the European [petrochemical](https://doi.org/10.5281/zenodo.15773103), [steel](https://doi.org/10.5281/zenodo.15772719), and [cement](https://doi.org/10.5281/zenodo.15773257) sectors 
(including documentation, input and output data) are available on Zenodo.

# Documentation
A preliminary documentation of the modelling framework is available on [readthedocs](https://itom.readthedocs.io/en/stable/):
`stable` documents the latest release, `latest` the current state of the `main` branch.

# Versions
ITOM releases are numbered following [Semantic Versioning](https://semver.org/), adapted to a model framework.
The changes in each release, including changes of model results, are listed in [CHANGELOG.md](CHANGELOG.md).
Each model run records the ITOM version in `output/<scenario>/run_info.yaml`.

# Tests and regression baselines
The tests run a small toy scenario ([tests/data/toy/](tests/data/toy/), a made-up steel system) through the whole
workflow and compare the results with a recorded baseline. Run them with `pixi run test`, or with conda from the repo's folder:

```bash
mamba env create -f environment.yaml && mamba activate itom
python -m pytest
```

The test of the default workflow (tinyomo and Gurobi) needs a full Gurobi licence and is skipped without one.
GitHub runs the tests on every pull request and every push to `main`, without a Gurobi licence: there, the model is solved
with HiGHS.
`python tools/toy_scenario.py demo` writes the toy scenario to `input/demo/`, so that you can run it with
`python src/run.py -s demo`.

Before changing the code, record a baseline of your own scenarios with the current version, then compare each run of
the changed code with it (with pixi: `pixi run model`, `record` and `compare`):

```bash
python src/run.py -s SCENARIO                          # with the code version you trust
python tools/regression_baseline.py record SCENARIO    # writes baselines/SCENARIO.json
# ... change the code ...
python src/run.py -s SCENARIO
python tools/regression_baseline.py compare SCENARIO   # exit code 1 if the objective changed
```

A baseline holds the objective and the key results by year (capacity, new capacity and activity per technology,
emissions, discounted costs per region). Each solve first deletes the scenario's old result files
(`output/<scenario>/<scenario>_*.csv`), and `record` and `compare` stop with an error if a run left no results, so that
old results are never compared by mistake. `baselines/` is ignored by git, so that results of scenarios with
confidential data stay on your computer.

# Contributions
If you'd like to contribute, the [issues page](https://github.com/wupperinst/itom/issues) lists possible extensions and improvements.
If you wish to contribute your own, just create a fork and open a PR!

# License
[ITOM](https://github.com/wupperinst/itom) © 2025 by [Wuppertal Institute for climate, environment and energy](https://wupperinst.org/) is licensed under [GNU AGPL 3.0](https://www.gnu.org/licenses/agpl-3.0.html)


