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
from pydantic import ValidationError
from ims_test.dsl.models import (
    TestCase,
    SUTConfig,
    SUTComponent,
    SUTType,
    TopologyConfig,
    EmulatedNode,
    ActorType,
    ScenarioStep,
    ActionType,
    ProtocolType,
    HeaderAssertion,
    AVPAssignment,
    VerificationCheck,
    TestScope,
)


def test_valid_unit_testcase_model():
    tc_data = {
        "id": "TC_UNIT_001",
        "title": "MMTel AS CFU Test",
        "scope": "UNIT",
        "standard_ref": "3GPP TS 24.604",
        "timeout_seconds": 15,
        "sut": {
            "type": "SINGLE_COMPONENT",
            "component": "MMTEL_AS",
            "host": "10.200.1.100",
            "sip_port": 5080,
            "diameter_port": 3868,
        },
        "topology": {
            "emulated_nodes": [
                {
                    "name": "S_CSCF_STUB",
                    "type": "SIP_PROXY",
                    "ip": "10.200.1.10",
                    "port": 5060,
                }
            ]
        },
        "scenario": [
            {
                "step": 1,
                "actor": "S_CSCF_STUB",
                "action": "send request",
                "protocol": "SIP",
                "type": "INVITE",
                "destination": "sut",
                "headers": {
                    "From": "<sip:alice@ims.example.com>",
                    "To": "<sip:bob@ims.example.com>",
                },
            }
        ],
        "verifications": [
            {"check": "sip_flow_complete", "expected_status": "SUCCESS"}
        ],
    }
    tc = TestCase.model_validate(tc_data)
    assert tc.id == "TC_UNIT_001"
    assert tc.scope == TestScope.UNIT
    assert tc.sut.type == SUTType.SINGLE_COMPONENT
    assert tc.sut.component == "MMTEL_AS"
    assert len(tc.scenario) == 1
    assert tc.scenario[0].action == ActionType.SEND_REQUEST
    assert tc.scenario[0].protocol == ProtocolType.SIP
    assert tc.scenario[0].headers["From"] == "<sip:alice@ims.example.com>"
    assert len(tc.verifications) == 1
    assert tc.verifications[0].check == "sip_flow_complete"


def test_valid_composite_subsystem_model():
    tc_data = {
        "id": "TC_SUBSYSTEM_001",
        "title": "I/S-CSCF Subsystem Session Setup",
        "scope": "SUBSYSTEM",
        "timeout_seconds": 30,
        "sut": {
            "type": "COMPOSITE_NODES",
            "components": [
                {"name": "I_CSCF", "role": "INTERROGATING", "ip": "10.200.1.20", "port": 5060, "diameter_port": 3868},
                {"name": "S_CSCF", "role": "SERVING", "ip": "10.200.1.30", "port": 5060, "diameter_port": 3868},
            ],
        },
        "topology": {
            "emulated_nodes": [
                {"name": "P_CSCF", "type": "SIP_PROXY", "ip": "10.200.1.10", "port": 5060, "interface": "Mw"},
                {"name": "HSS", "type": "DIAMETER_SERVER", "ip": "10.200.1.50", "port": 3868, "interface": "Cx"},
            ]
        },
        "scenario": [
            {
                "step": 1,
                "actor": "P_CSCF",
                "action": "send request",
                "protocol": "SIP",
                "type": "INVITE",
                "destination": "I_CSCF",
                "headers": {"To": "<sip:bob@ims.example.com>"},
                "timeout_ms": 3000,
            },
            {
                "step": 2,
                "actor": "HSS",
                "action": "receive request",
                "protocol": "DIAMETER",
                "type": "UAR",
                "assertions": [
                    {"avp": "User-Name", "expected": "bob@ims.example.com"},
                ],
            },
            {
                "step": 3,
                "actor": "HSS",
                "action": "send response",
                "protocol": "DIAMETER",
                "type": "UAA",
                "avps": {"Result-Code": 2001, "Server-Name": "sip:scscf.ims.example.com:5060"},
            },
            {
                "step": 4,
                "actor": "P_CSCF",
                "action": "receive response",
                "protocol": "SIP",
                "type": "200",
                "assertions": [
                    {"header": "Contact", "matches": "sip:bob@.*"},
                    {"header": "P-Asserted-Identity", "exists": True},
                ],
            },
        ],
        "verifications": [
            {"check": "sip_flow_complete", "expected_status": "SUCCESS"},
            {"check": "max_jitter_ms", "threshold_ms": 30.0},
            {"check": "min_mos_score", "min_score": 4.0},
            {"check": "rtp_packet_loss", "threshold_percent": 1.0},
        ],
    }
    tc = TestCase.model_validate(tc_data)
    assert tc.id == "TC_SUBSYSTEM_001"
    assert tc.scope == TestScope.SUBSYSTEM
    assert tc.sut.type == SUTType.COMPOSITE_NODES
    assert len(tc.sut.components) == 2
    assert len(tc.topology.emulated_nodes) == 2
    assert len(tc.scenario) == 4
    assert len(tc.verifications) == 4


def test_valid_e2e_core_model():
    tc_data = {
        "id": "TC_E2E_001",
        "title": "Full VoLTE Call E2E",
        "scope": "E2E_CORE",
        "timeout_seconds": 60,
        "sut": {
            "type": "COMPOSITE_NODES",
            "components": [
                {"name": "CORE_ALL", "role": "ALL_NODES", "ip": "10.200.1.1", "port": 5060}
            ],
        },
        "topology": {
            "emulated_nodes": [
                {"name": "UE_A", "type": "SIP_CLIENT", "ip": "10.200.1.101", "port": 5060, "identity": "sip:alice@ims.test"},
                {"name": "UE_B", "type": "SIP_CLIENT", "ip": "10.200.1.102", "port": 5060, "identity": "sip:bob@ims.test"},
                {"name": "5G_NRF", "type": "HTTP2_SBA_SERVER", "ip": "10.200.1.200", "port": 8080},
            ]
        },
        "scenario": [
            {
                "step": 1,
                "actor": "UE_A",
                "action": "send request",
                "protocol": "SIP",
                "type": "INVITE",
                "destination": "sut",
            },
            {
                "step": 2,
                "actor": "UE_A",
                "action": "stream audio",
                "protocol": "RTP",
                "type": "RTP_STREAM",
                "body": {"codec": "AMR-WB", "bitrate": 23850},
            },
            {
                "step": 3,
                "actor": "UE_B",
                "action": "wait condition",
                "protocol": "SIP",
                "type": "SESSION_ESTABLISHED",
                "timeout_ms": 10000,
            }
        ],
        "verifications": [],
    }
    tc = TestCase.model_validate(tc_data)
    assert tc.scope == TestScope.E2E_CORE
    assert tc.timeout_seconds == 60
    assert len(tc.topology.emulated_nodes) == 3
    assert tc.scenario[1].action == ActionType.STREAM_AUDIO
    assert tc.scenario[1].protocol == ProtocolType.RTP
    assert tc.scenario[2].action == ActionType.WAIT_CONDITION
    assert tc.verifications == []


def test_assertions_and_assignments():
    hdr1 = HeaderAssertion(header="From", equals="<sip:a@b.com>")
    assert hdr1.header == "From"
    assert hdr1.equals == "<sip:a@b.com>"
    assert hdr1.matches is None
    assert hdr1.exists is None

    hdr2 = HeaderAssertion(header="X-Header", exists=False)
    assert hdr2.exists is False

    avp1 = AVPAssignment(avp="Session-Id", matches="ims.*")
    assert avp1.avp == "Session-Id"
    assert avp1.matches == "ims.*"

    avp2 = AVPAssignment(avp="Result-Code", expected=2001)
    assert avp2.expected == 2001


def test_validation_errors():
    with pytest.raises(ValidationError):
        # Invalid scope
        TestCase.model_validate({
            "id": "TC_BAD_001",
            "title": "Bad Scope",
            "scope": "INVALID_SCOPE",
            "sut": {"type": "SINGLE_COMPONENT", "component": "P_CSCF"},
            "topology": {"emulated_nodes": []},
            "scenario": [],
        })

    with pytest.raises(ValidationError):
        # Missing required id field
        TestCase.model_validate({
            "title": "Missing ID",
            "scope": "UNIT",
            "sut": {"type": "SINGLE_COMPONENT", "component": "P_CSCF"},
            "topology": {"emulated_nodes": []},
            "scenario": [],
        })

    with pytest.raises(ValidationError):
        # Invalid ActionType
        ScenarioStep.model_validate({
            "step": 1,
            "actor": "UE_A",
            "action": "invalid action",
            "protocol": "SIP",
            "type": "INVITE",
        })

    with pytest.raises(ValidationError):
        # Invalid ProtocolType
        ScenarioStep.model_validate({
            "step": 1,
            "actor": "UE_A",
            "action": "send request",
            "protocol": "UNKNOWN_PROTO",
            "type": "INVITE",
        })


def test_assertion_rejects_typos_and_empty_header_assertion():
    # Typo on AVP assertion (equals instead of expected) must not silently parse as HeaderAssertion
    with pytest.raises(ValidationError):
        ScenarioStep.model_validate({
            "step": 1,
            "actor": "HSS",
            "action": "receive request",
            "protocol": "DIAMETER",
            "type": "UDR",
            "assertions": [{"avp": "Result-Code", "equals": "2001"}],
        })

    # Typo on HeaderAssertion field name (headers instead of header)
    with pytest.raises(ValidationError):
        ScenarioStep.model_validate({
            "step": 1,
            "actor": "UE_A",
            "action": "receive response",
            "protocol": "SIP",
            "type": "200",
            "assertions": [{"headers": "From", "matches": "alice"}],
        })

    # Unknown field dict must fail
    with pytest.raises(ValidationError):
        ScenarioStep.model_validate({
            "step": 1,
            "actor": "UE_A",
            "action": "receive response",
            "protocol": "SIP",
            "type": "200",
            "assertions": [{"typo_field": "oops"}],
        })

    # HeaderAssertion without any matcher must fail
    with pytest.raises(ValidationError):
        HeaderAssertion(header="From")


@pytest.mark.parametrize("bad_id", ["../escape", "sub/dir", "..", "foo\\bar", "-flag", ""])
def test_testcase_id_rejects_path_traversal(bad_id):
    with pytest.raises(ValidationError):
        TestCase.model_validate({
            "id": bad_id,
            "title": "Bad ID",
            "scope": "UNIT",
            "sut": {"type": "SINGLE_COMPONENT", "component": "MMTEL_AS"},
            "topology": {"emulated_nodes": []},
            "scenario": [],
        })


@pytest.mark.parametrize("bad_name", ["../evil", "a/b", "..", "a\\b", "-actor", ""])
def test_emulated_node_name_rejects_path_traversal(bad_name):
    with pytest.raises(ValidationError):
        EmulatedNode.model_validate({
            "name": bad_name,
            "type": "SIP_CLIENT",
            "ip": "127.0.0.1",
            "port": 5060,
        })
