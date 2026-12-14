# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Protocol Hermit <protocolhermit@gmail.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import pytest
from pathlib import Path
import tempfile
from ims_test.dsl.loader import load_yaml_scenario
from ims_test.dsl.validator import validate_testcase, DSLValidationError

SAMPLE_YAML = """
test_case:
  id: "TC_VALIDATION_001"
  title: "Validator Test"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL_AS"
    host: "10.200.1.100"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "S_CSCF_STUB"
        type: "SIP_PROXY"
        ip: "10.200.1.10"
        port: 5060
  scenario:
    - step: 1
      actor: "S_CSCF_STUB"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
"""

INVALID_ACTOR_YAML = """
test_case:
  id: "TC_INVALID_ACTOR"
  title: "Invalid Actor"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL_AS"
    host: "10.200.1.100"
    sip_port: 5080
  topology:
    emulated_nodes: []
  scenario:
    - step: 1
      actor: "UNKNOWN_NODE"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
"""

INVALID_DEST_YAML = """
test_case:
  id: "TC_INVALID_DEST"
  title: "Invalid Destination"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL_AS"
    host: "10.200.1.100"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "S_CSCF_STUB"
        type: "SIP_PROXY"
        ip: "10.200.1.10"
        port: 5060
  scenario:
    - step: 1
      actor: "S_CSCF_STUB"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "NON_EXISTENT_DEST"
"""

NON_SEQUENTIAL_STEPS_YAML = """
test_case:
  id: "TC_NON_SEQ"
  title: "Non Sequential Steps"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL_AS"
    host: "10.200.1.100"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "S_CSCF_STUB"
        type: "SIP_PROXY"
        ip: "10.200.1.10"
        port: 5060
  scenario:
    - step: 1
      actor: "S_CSCF_STUB"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
    - step: 3
      actor: "S_CSCF_STUB"
      action: "send request"
      protocol: "SIP"
      type: "BYE"
      destination: "sut"
"""

COMPOSITE_SUT_YAML = """
test_case:
  id: "TC_COMPOSITE_001"
  title: "Composite SUT Test"
  scope: "SUBSYSTEM"
  sut:
    type: "COMPOSITE_NODES"
    components:
      - name: "P_CSCF"
        ip: "10.200.1.100"
        port: 5060
      - name: "I_CSCF"
        ip: "10.200.1.101"
        port: 5060
  topology:
    emulated_nodes:
      - name: "UE_A"
        type: "SIP_CLIENT"
        ip: "10.200.1.10"
        port: 5060
  scenario:
    - step: 1
      actor: "UE_A"
      action: "send request"
      protocol: "SIP"
      type: "REGISTER"
      destination: "sut.P_CSCF"
    - step: 2
      actor: "P_CSCF"
      action: "send request"
      protocol: "SIP"
      type: "REGISTER"
      destination: "I_CSCF"
"""

DIRECT_TEST_CASE_YAML = """
id: "TC_DIRECT_ROOT"
title: "Direct Root TestCase"
scope: "UNIT"
sut:
  type: "SINGLE_COMPONENT"
  component: "MMTEL_AS"
  host: "10.200.1.100"
  sip_port: 5080
topology:
  emulated_nodes: []
scenario: []
"""


def test_load_valid_yaml():
    tc = load_yaml_scenario(SAMPLE_YAML)
    assert tc.id == "TC_VALIDATION_001"
    errors = validate_testcase(tc)
    assert len(errors) == 0


def test_load_yaml_from_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(SAMPLE_YAML)
        temp_path = Path(f.name)

    try:
        tc = load_yaml_scenario(temp_path)
        assert tc.id == "TC_VALIDATION_001"
        tc_str_path = load_yaml_scenario(str(temp_path))
        assert tc_str_path.id == "TC_VALIDATION_001"
    finally:
        temp_path.unlink()


def test_load_yaml_direct_root():
    tc = load_yaml_scenario(DIRECT_TEST_CASE_YAML)
    assert tc.id == "TC_DIRECT_ROOT"


def test_validate_unknown_actor():
    tc = load_yaml_scenario(INVALID_ACTOR_YAML)
    errors = validate_testcase(tc)
    assert len(errors) > 0
    assert any("UNKNOWN_NODE" in err for err in errors)

    with pytest.raises(DSLValidationError) as exc:
        validate_testcase(tc, raise_on_error=True)
    assert "UNKNOWN_NODE" in str(exc.value)


def test_validate_unknown_destination():
    tc = load_yaml_scenario(INVALID_DEST_YAML)
    errors = validate_testcase(tc)
    assert len(errors) > 0
    assert any("NON_EXISTENT_DEST" in err for err in errors)

    with pytest.raises(DSLValidationError) as exc:
        validate_testcase(tc, raise_on_error=True)
    assert "NON_EXISTENT_DEST" in str(exc.value)


def test_validate_non_sequential_steps():
    tc = load_yaml_scenario(NON_SEQUENTIAL_STEPS_YAML)
    errors = validate_testcase(tc)
    assert len(errors) > 0
    assert any("sequential" in err for err in errors)

    with pytest.raises(DSLValidationError) as exc:
        validate_testcase(tc, raise_on_error=True)
    assert "sequential" in str(exc.value)


def test_validate_composite_sut_actors():
    tc = load_yaml_scenario(COMPOSITE_SUT_YAML)
    errors = validate_testcase(tc, raise_on_error=True)
    assert len(errors) == 0


def test_dump_yaml_scenario_and_roundtrip():
    from ims_test.dsl.loader import dump_yaml_scenario

    tc = load_yaml_scenario(SAMPLE_YAML)
    dumped_str = dump_yaml_scenario(tc)
    assert "TC_VALIDATION_001" in dumped_str
    assert "test_case:" in dumped_str

    reloaded = load_yaml_scenario(dumped_str)
    assert reloaded.id == tc.id
    assert len(reloaded.scenario) == len(tc.scenario)

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        temp_path = Path(f.name)

    try:
        dump_yaml_scenario(tc, destination=temp_path)
        assert temp_path.exists()
        reloaded_file = load_yaml_scenario(temp_path)
        assert reloaded_file.id == tc.id
    finally:
        if temp_path.exists():
            temp_path.unlink()


def test_load_yaml_non_dict_root_raises_error():
    with pytest.raises(ValueError, match="Invalid YAML scenario: root must be a mapping/dict"):
        load_yaml_scenario("- list_item_1\n- list_item_2")

    with pytest.raises(ValueError, match="Invalid YAML scenario: root must be a mapping/dict"):
        load_yaml_scenario("just a plain string")

    with pytest.raises(ValueError, match="Invalid YAML scenario: root must be a mapping/dict"):
        load_yaml_scenario("42")


def test_load_yaml_non_dict_test_case_field_raises_error():
    with pytest.raises(ValueError, match="Invalid YAML scenario: root must be a mapping/dict"):
        load_yaml_scenario("test_case: 'invalid_string_instead_of_dict'")


def test_validate_rejects_undeclared_sut_prefixed_destination():
    tc = load_yaml_scenario("""
test_case:
  id: "TC_BAD_SUT_DEST"
  title: "Undeclared sut.* destination"
  scope: "SUBSYSTEM"
  sut:
    type: "COMPOSITE_NODES"
    components:
      - name: "P_CSCF"
        ip: "10.200.1.100"
        port: 5060
  topology:
    emulated_nodes:
      - name: "UE_A"
        type: "SIP_CLIENT"
        ip: "10.200.1.10"
        port: 5060
  scenario:
    - step: 1
      actor: "UE_A"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut.TYPO_NODE"
""")
    errors = validate_testcase(tc)
    assert any("sut.TYPO_NODE" in e for e in errors)


def test_load_yaml_missing_str_path_raises_file_not_found(tmp_path: Path):
    missing = str(tmp_path / "does_not_exist.yaml")
    with pytest.raises(FileNotFoundError):
        load_yaml_scenario(missing)


