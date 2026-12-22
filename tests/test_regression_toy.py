"""
Regression tests: the toy scenario must give the results of the recorded baseline.

tests/data/toy/baseline.json holds the objective and the key results (capacity,
activity, emissions, costs by year) of the toy scenario, recorded with ITOM 1.0.0
(tinyomo, Gurobi). A code change that alters them fails these tests. If the change of
results is intended, record the baseline again (see tools/regression_baseline.py) and
explain the change in CHANGELOG.md.

Run from the repository root: python -m pytest
"""

import json

import pytest
from itom_testing import (
    REPO_PATH,
    TOY_BASELINE,
    gurobi_available,
    prepare_toy,
    run_itom,
)
from regression_baseline import compare, record, summarise_run


@pytest.fixture(scope="module")
def baseline() -> dict:
    """The recorded baseline of the toy scenario."""
    with open(TOY_BASELINE) as f:
        return json.load(f)


@pytest.mark.skipif(not gurobi_available(), reason="needs a full Gurobi licence")
def test_tinyomo_run_matches_baseline(baseline):
    """The default workflow (Excel, tinyomo, Gurobi) reproduces the baseline."""
    scenario = "toy_test_tinyomo"
    prepare_toy(scenario)
    run_itom(scenario)

    output_path = REPO_PATH / "output" / scenario
    objective_equal, differences = compare(
        summarise_run(output_path, scenario), baseline
    )
    assert objective_equal
    assert differences == []
    # Post-processing ran to the end
    assert (output_path / f"{scenario}_capacity_utilization_at_region.csv").is_file()

    # A second run replaces the results of the first one
    stale_result = output_path / f"{scenario}_StaleResult.csv"
    stale_result.write_text("REGION,StaleResult\nNORTH,1\n")
    run_itom(scenario)
    assert not stale_result.exists()
    assert compare(summarise_run(output_path, scenario), baseline) == (True, [])


def test_tinyomo_lp_gives_baseline_objective(baseline):
    """The LP file of tinyomo, solved with HiGHS, has the baseline objective."""
    highspy = pytest.importorskip("highspy")

    scenario = "toy_test_tinyomo_lp"
    prepare_toy(scenario)
    run_itom(scenario, scope="prepare_input")
    run_itom(scenario, scope="build_lp")  # needs no Gurobi licence

    highs = highspy.Highs()
    highs.setOptionValue("output_flag", False)
    lp_path = REPO_PATH / "output" / scenario / "problem.lp"
    # HiGHS warns about variables listed twice in a row; it adds their coefficients
    assert highs.readModel(str(lp_path)) != highspy.HighsStatus.kError
    highs.run()
    assert highs.getModelStatus() == highspy.HighsModelStatus.kOptimal
    objective = highs.getInfo().objective_function_value
    assert objective == pytest.approx(baseline["objective"], rel=1e-6)


def test_pyomo_model_gives_baseline_objective(baseline):
    """The Pyomo formulation gives the same optimum as the tinyomo baseline."""
    pytest.importorskip("highspy")
    from helpers.build_input_data import _check_backward_compatibility_transport_cost
    from itom_impurities import abstract_itom_hub_retrofit_impurities
    from pyomo.environ import SolverFactory, value

    scenario = "toy_test_pyomo"
    prepare_toy(scenario)
    run_itom(scenario, scope="prepare_input")  # Excel -> csv, transport links, checks

    # run.py cannot export Pyomo results with current Pyomo versions, so the model is
    # built and solved here (HiGHS) and only the objective is compared.
    input_path = str(REPO_PATH / "input" / scenario)
    tr_interreg_costs = _check_backward_compatibility_transport_cost({}, input_path)
    model = abstract_itom_hub_retrofit_impurities(
        InputPath=input_path, tr_interreg_costs=tr_interreg_costs
    )
    model.load_data()
    instance = model.model.create_instance(model.data)
    SolverFactory("appsi_highs").solve(instance)

    assert value(instance.OBJ) == pytest.approx(baseline["objective"], rel=1e-6)


def test_run_without_results_is_not_recorded(tmp_path):
    """A failed run (no objective file) raises an error instead of counting as 0."""
    with pytest.raises(FileNotFoundError, match="No results of S1"):
        record(tmp_path, "S1", tmp_path / "S1.json")
    assert not (tmp_path / "S1.json").exists()


def test_compare_reports_changed_results():
    """compare() accepts solver noise and lists changed and missing key results."""
    baseline = {
        "objective": 100.0,
        "key_results": {"Activity|A|2030": 5.0, "Activity|B|2030": 1.0},
    }
    noisy = {
        "objective": 100.00001,
        "key_results": {"Activity|A|2030": 5.000001, "Activity|B|2030": 1.0},
    }
    changed = {
        "objective": 101.0,
        "key_results": {"Activity|A|2030": 5.0, "Activity|C|2030": 2.0},
    }

    assert compare(noisy, baseline, rtol=1e-6, atol=1e-5) == (True, [])
    objective_equal, differences = compare(changed, baseline)
    assert not objective_equal
    assert differences == [("Activity|B|2030", 1.0, 0.0), ("Activity|C|2030", 0.0, 2.0)]
