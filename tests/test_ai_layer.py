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

# tests/test_ai_layer.py
import pytest
from ims_test.ai.synthesizer import synthesize_dsl_scenario
from ims_test.ai.rca_engine import run_rca_diagnostic
from ims_test.dsl.loader import load_yaml_scenario

def test_offline_synthesizer_template_generation():
    yaml_output = synthesize_dsl_scenario("Test VoLTE basic call between Alice and Bob")
    assert "test_case:" in yaml_output
    tc = load_yaml_scenario(yaml_output)
    assert tc.scope.value in ["UNIT", "SUBSYSTEM", "E2E_CORE"]

def test_offline_rca_analysis_of_sip_error():
    summary = {
        "status": "FAILED",
        "failed_assertion": "Expected 200 OK, received 488 Not Acceptable Here",
        "sut_component": "MMTEL_AS"
    }
    pcap_events = [
        {"src": "UE_A", "dst": "MMTEL_AS", "msg": "INVITE m=audio (AMR-WB)"},
        {"src": "MMTEL_AS", "dst": "UE_A", "msg": "488 Not Acceptable Here"}
    ]
    report = run_rca_diagnostic(summary, pcap_events)
    assert "Root-Cause Analysis" in report
    assert "488" in report
    assert "3GPP" in report
    assert "Observed Signalling Trace" in report
    assert "UE_A -> MMTEL_AS: INVITE m=audio (AMR-WB)" in report


def test_offline_rca_does_not_false_positive_on_port_numbers():
    summary = {
        "status": "FAILED",
        "failed_assertion": "Connection timed out on port 14030 (pid 48812)",
        "sut_component": "MMTEL_AS",
    }
    report = run_rca_diagnostic(summary, [])
    assert "Registration & User Authentication" not in report
    assert "488 Not Acceptable Here" not in report
    assert "General Signalling Procedures" in report


def test_offline_synthesizer_uses_mmtel_sandbox_sip_port():
    from ims_test.runtime.sut_adapters.module_sandbox import SANDBOXES
    tc = load_yaml_scenario(synthesize_dsl_scenario("Basic call"))
    assert tc.sut.component == "MMTEL_AS"
    assert tc.sut.sip_port == SANDBOXES["MMTEL_AS"].sip_port
