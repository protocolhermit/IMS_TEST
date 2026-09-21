from pathlib import Path
from unittest.mock import patch, AsyncMock
import pytest
from typer.testing import CliRunner
from ims_test.cli import app

runner = CliRunner()

VALID_YAML_CONTENT = """
test_case:
  id: "TC_CLI_001"
  title: "CLI Validation Test"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes: []
  scenario: []
"""

INVALID_YAML_CONTENT = """
test_case:
  id: "TC_CLI_INVALID"
  title: "Invalid CLI Test"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes: []
  scenario:
    - step: 1
      actor: "NON_EXISTENT_ACTOR"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
"""


def test_cli_version():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "ims-test version: 0.1.0" in result.stdout


def test_cli_version_short_flag():
    result = runner.invoke(app, ["-v"])
    assert result.exit_code == 0
    assert "ims-test version: 0.1.0" in result.stdout


def test_cli_validate_valid_yaml(tmp_path: Path):
    scenario = tmp_path / "valid.yaml"
    scenario.write_text(VALID_YAML_CONTENT, encoding="utf-8")
    result = runner.invoke(app, ["validate", str(scenario)])
    assert result.exit_code == 0
    assert "Valid" in result.stdout
    assert "TC_CLI_001" in result.stdout


def test_cli_validate_invalid_yaml(tmp_path: Path):
    scenario = tmp_path / "invalid.yaml"
    scenario.write_text(INVALID_YAML_CONTENT, encoding="utf-8")
    result = runner.invoke(app, ["validate", str(scenario)])
    assert result.exit_code == 1
    assert "Validation Errors" in result.stdout
    assert "NON_EXISTENT_ACTOR" in result.stdout


def test_cli_validate_missing_file(tmp_path: Path):
    missing_path = tmp_path / "non_existent.yaml"
    result = runner.invoke(app, ["validate", str(missing_path)])
    assert result.exit_code == 1
    assert "Failed to load scenario" in result.stdout


def test_cli_generate_stdout():
    result = runner.invoke(app, ["generate", "Test VoLTE call"])
    assert result.exit_code == 0
    assert "test_case:" in result.stdout
    assert "TC_SYNTH_001" in result.stdout


def test_cli_generate_output_file(tmp_path: Path):
    output_file = tmp_path / "synthesized.yaml"
    result = runner.invoke(app, ["generate", "Test VoLTE call", "-o", str(output_file)])
    assert result.exit_code == 0
    assert output_file.is_file()
    assert "Saved synthesized test case" in result.stdout
    content = output_file.read_text(encoding="utf-8")
    assert "test_case:" in content
    assert "TC_SYNTH_001" in content


def test_cli_rca(tmp_path: Path):
    report_dir = tmp_path / "reports"
    report_dir.mkdir()
    result = runner.invoke(app, ["rca", str(report_dir)])
    assert result.exit_code == 0
    assert "Root-Cause Analysis" in result.stdout
    assert "Target SUT" in result.stdout


def test_cli_probe_success():
    with patch("ims_test.cli.probe_socket", new_callable=AsyncMock) as mock_probe:
        mock_probe.return_value = True
        result = runner.invoke(app, ["probe", "127.0.0.1", "5060"])
        assert result.exit_code == 0
        assert "REACHABLE" in result.stdout


def test_cli_probe_failure():
    with patch("ims_test.cli.probe_socket", new_callable=AsyncMock) as mock_probe:
        mock_probe.return_value = False
        result = runner.invoke(app, ["probe", "127.0.0.1", "5060"])
        assert result.exit_code == 1
        assert "UNREACHABLE" in result.stdout


def test_cli_run_dry_run(tmp_path: Path):
    scenario = tmp_path / "run_valid.yaml"
    scenario.write_text(VALID_YAML_CONTENT, encoding="utf-8")
    result = runner.invoke(app, ["run", str(scenario), "--dry-run"])
    assert result.exit_code == 0
    assert "Dry-run mode" in result.stdout


def test_cli_run_invalid_yaml(tmp_path: Path):
    scenario = tmp_path / "run_invalid.yaml"
    scenario.write_text(INVALID_YAML_CONTENT, encoding="utf-8")
    result = runner.invoke(app, ["run", str(scenario)])
    assert result.exit_code == 1
    assert "Validation Errors" in result.stdout


FULL_SCENARIO_YAML = """
test_case:
  id: "TC_CLI_RUN_001"
  title: "CLI Full Run Execution Test"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "UE_A"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5060
      - name: "HSS_STUB"
        type: "DIAMETER_SERVER"
        ip: "127.0.0.1"
        port: 13875
  scenario:
    - step: 1
      actor: "UE_A"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
    - step: 2
      actor: "HSS_STUB"
      action: "receive request"
      protocol: "DIAMETER"
      type: "UDR"
    - step: 3
      actor: "HSS_STUB"
      action: "send response"
      protocol: "DIAMETER"
      type: "UDA"
      avps:
        Result-Code: 2001
"""


def test_cli_run_full_execution(tmp_path: Path):
    # sut.component "MMTEL" has no registered tests/fs_sandbox (real component
    # names are "MMTEL_AS", "ATCF", "DIAMETER_AS" -- see
    # ims_test.runtime.sut_adapters.module_sandbox.SANDBOXES), so this
    # exercises the compile/report pipeline honestly reporting FAILED rather
    # than pretending a real SUT ran, while still producing every artifact.
    scenario = tmp_path / "full_scenario.yaml"
    scenario.write_text(FULL_SCENARIO_YAML, encoding="utf-8")
    report_dir = tmp_path / "report_out"
    result = runner.invoke(app, ["run", str(scenario), "--report-dir", str(report_dir)])
    assert result.exit_code == 1
    assert "FAILED" in result.stdout
    assert "No tests/fs_sandbox exists yet for sut.component" in result.stdout
    assert "Allocating network ports" in result.stdout
    assert "Compiling protocol test artifacts" in result.stdout

    # Verify report artifacts were still produced despite the SUT not running
    assert (report_dir / "call_flow.md").is_file()
    assert (report_dir / "summary.json").is_file()
    assert (report_dir / "sipp" / "UE_A.xml").is_file()
    assert (report_dir / "seagull" / "seagull_TC_CLI_RUN_001.xml").is_file()

