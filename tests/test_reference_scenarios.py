from pathlib import Path
from ims_test.dsl.loader import load_yaml_scenario
from ims_test.dsl.validator import validate_testcase


def test_validate_all_packaged_reference_scenarios():
    scenarios_dir = Path(__file__).parent.parent / "scenarios"
    yaml_files = list(scenarios_dir.glob("**/*.yaml"))
    assert len(yaml_files) >= 2

    for yf in yaml_files:
        tc = load_yaml_scenario(yf)
        errors = validate_testcase(tc)
        assert len(errors) == 0, f"Errors in {yf}: {errors}"
