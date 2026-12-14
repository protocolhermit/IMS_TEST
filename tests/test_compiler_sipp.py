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

"""Tests for the SIPp XML scenario compiler."""
from pathlib import Path
import pytest
from ims_test.dsl.loader import load_yaml_scenario
from ims_test.compiler import compile_sipp_scenarios, generate_sipp_csv

SAMPLE_SIP_UAC_YAML = """
test_case:
  id: "TC_SIPP_001"
  title: "SIP UAC to UAS Call"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "SUT"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "CLIENT_A"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5060
  scenario:
    - step: 1
      actor: "CLIENT_A"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
      headers:
        From: "<sip:alice@ims.example.com>;tag=1234"
        To: "<sip:bob@ims.example.com>"
    - step: 2
      actor: "CLIENT_A"
      action: "receive response"
      protocol: "SIP"
      type: "200"
"""

SAMPLE_SIP_UAS_YAML = """
test_case:
  id: "TC_SIPP_002"
  title: "SIP UAS Listener"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "SUT"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "SERVER_B"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5070
  scenario:
    - step: 1
      actor: "SERVER_B"
      action: "receive request"
      protocol: "SIP"
      type: "INVITE"
      assertions:
        - header: "From"
          matches: ".*alice.*"
    - step: 2
      actor: "SERVER_B"
      action: "send response"
      protocol: "SIP"
      type: "180"
    - step: 3
      actor: "SERVER_B"
      action: "send response"
      protocol: "SIP"
      type: "200"
      headers:
        Contact: "<sip:bob@127.0.0.1:5070>"
"""

SAMPLE_MULTI_ACTOR_YAML = """
test_case:
  id: "TC_SIPP_003"
  title: "SIP Multi-Actor Scenario"
  scope: "SUBSYSTEM"
  sut:
    type: "SINGLE_COMPONENT"
    component: "P_CSCF"
    host: "127.0.0.1"
    sip_port: 5060
  topology:
    emulated_nodes:
      - name: "CLIENT_A"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5061
      - name: "S_CSCF"
        type: "SIP_PROXY"
        ip: "127.0.0.1"
        port: 5062
      - name: "HSS"
        type: "DIAMETER_SERVER"
        ip: "127.0.0.1"
        port: 3868
  scenario:
    - step: 1
      actor: "CLIENT_A"
      action: "send request"
      protocol: "SIP"
      type: "REGISTER"
      destination: "P_CSCF"
      headers:
        To: "<sip:alice@ims.example.com>"
        From: "<sip:alice@ims.example.com>;tag=init1"
    - step: 2
      actor: "S_CSCF"
      action: "receive request"
      protocol: "SIP"
      type: "REGISTER"
      assertions:
        - header: "Path"
          exists: true
        - header: "P-Charging-Vector"
          matches: "icid-value=.*"
        - header: "To"
          equals: "<sip:alice@ims.example.com>"
    - step: 3
      actor: "S_CSCF"
      action: "send response"
      protocol: "SIP"
      type: "200"
    - step: 4
      actor: "CLIENT_A"
      action: "receive response"
      protocol: "SIP"
      type: "200"
      assertions:
        - header: "Service-Route"
          matches: "<sip:orig@scscf.ims.example.com:5060;lr>"
    - step: 5
      actor: "CLIENT_A"
      action: "wait condition"
      protocol: "SIP"
      type: "PAUSE"
      timeout_ms: 1000
    - step: 6
      actor: "CLIENT_A"
      action: "stream audio"
      protocol: "RTP"
      type: "PCAP_AUDIO"
      body:
        pcap_file: "g711a.pcap"
"""

SAMPLE_SDP_BODY_YAML = """
test_case:
  id: "TC_SIPP_004"
  title: "SIP with SDP Body"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "SUT"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "CLIENT_A"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5060
  scenario:
    - step: 1
      actor: "CLIENT_A"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
      body:
        sdp: "v=0\\no=alice 53655765 2353687637 IN IP[local_ip_type] [local_ip]\\ns=-\\nc=IN IP[media_ip_type] [media_ip]\\nt=0 0\\nm=audio [media_port] RTP/AVP 0\\na=rtpmap:0 PCMU/8000"
    - step: 2
      actor: "CLIENT_A"
      action: "receive response"
      protocol: "SIP"
      type: "200"
"""


def test_compile_sipp_uac_xml(tmp_path: Path):
    tc = load_yaml_scenario(SAMPLE_SIP_UAC_YAML)
    compiled = compile_sipp_scenarios(tc, tmp_path)
    assert "CLIENT_A" in compiled
    xml_path = compiled["CLIENT_A"]
    assert xml_path.is_file()

    xml_content = xml_path.read_text()
    assert '<scenario name="CLIENT_A">' in xml_content
    assert "<send>" in xml_content
    # Request-URI is derived from the To header (matches what a real UA sends),
    # not the undefined SIPp [service] keyword.
    assert "INVITE sip:bob@ims.example.com SIP/2.0" in xml_content
    assert "From: <sip:alice@ims.example.com>;tag=1234" in xml_content
    assert '<recv response="200"' in xml_content


def test_compile_sipp_uas_xml(tmp_path: Path):
    tc = load_yaml_scenario(SAMPLE_SIP_UAS_YAML)
    compiled = compile_sipp_scenarios(tc, tmp_path)
    assert "SERVER_B" in compiled
    xml_path = compiled["SERVER_B"]
    assert xml_path.is_file()

    xml_content = xml_path.read_text()
    assert '<scenario name="SERVER_B">' in xml_content
    assert '<recv request="INVITE">' in xml_content
    assert '<ereg regexp=".*alice.*" search_in="hdr" header="From" check_it="true" assign_to="ims_test_m0"/>' in xml_content
    assert "SIP/2.0 180 Ringing" in xml_content
    assert "SIP/2.0 200 OK" in xml_content
    assert "Contact: <sip:bob@127.0.0.1:5070>" in xml_content


def test_compile_sipp_multi_actor_and_assertions(tmp_path: Path):
    tc = load_yaml_scenario(SAMPLE_MULTI_ACTOR_YAML)
    compiled = compile_sipp_scenarios(tc, tmp_path)

    # CLIENT_A and S_CSCF should be compiled, HSS is DIAMETER_SERVER and should not be compiled as SIPp XML
    assert "CLIENT_A" in compiled
    assert "S_CSCF" in compiled
    assert "HSS" not in compiled

    scscf_xml = compiled["S_CSCF"].read_text()
    assert '<scenario name="S_CSCF">' in scscf_xml
    assert '<recv request="REGISTER">' in scscf_xml
    assert '<ereg regexp=".*" search_in="hdr" header="Path" check_it="true" assign_to="ims_test_m0"/>' in scscf_xml
    assert '<ereg regexp="icid-value=.*" search_in="hdr" header="P-Charging-Vector" check_it="true" assign_to="ims_test_m1"/>' in scscf_xml
    assert '<ereg regexp="^:\s*&lt;sip:alice@ims\.example\.com&gt;\s*$" search_in="hdr" header="To" check_it="true" assign_to="ims_test_m2"/>' in scscf_xml
    assert "SIP/2.0 200 OK" in scscf_xml

    client_a_xml = compiled["CLIENT_A"].read_text()
    assert '<scenario name="CLIENT_A">' in client_a_xml
    assert "REGISTER sip:alice@ims.example.com SIP/2.0" in client_a_xml
    assert '<recv response="200"' in client_a_xml
    assert '<ereg regexp="&lt;sip:orig@scscf.ims.example.com:5060;lr&gt;" search_in="hdr" header="Service-Route" check_it="true" assign_to="ims_test_m0"/>' in client_a_xml
    assert '<pause milliseconds="1000"/>' in client_a_xml
    assert '<exec play_pcap_audio="g711a.pcap"/>' in client_a_xml


def test_compile_sipp_sdp_body(tmp_path: Path):
    tc = load_yaml_scenario(SAMPLE_SDP_BODY_YAML)
    compiled = compile_sipp_scenarios(tc, tmp_path)
    assert "CLIENT_A" in compiled
    client_a_xml = compiled["CLIENT_A"].read_text()
    assert "Content-Type: application/sdp" in client_a_xml
    assert "Content-Length: [len]" in client_a_xml
    assert "m=audio [media_port] RTP/AVP 0" in client_a_xml


def test_generate_sipp_csv(tmp_path: Path):
    csv_file = tmp_path / "subscribers.csv"
    data = [
        ["alice", "127.0.0.1", "5060"],
        ["bob", "127.0.0.1", "5070"],
    ]
    res = generate_sipp_csv(data, csv_file, sequential=True)
    assert res.is_file()
    content = res.read_text()
    assert content == "SEQUENTIAL;\nalice;127.0.0.1;5060;\nbob;127.0.0.1;5070;"


SAMPLE_CASE_INSENSITIVE_HEADERS_YAML = """
test_case:
  id: "TC_SIPP_005"
  title: "SIP Case-Insensitive Header Overriding"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "SUT"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "CLIENT_A"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5060
      - name: "SERVER_B"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5070
  scenario:
    - step: 1
      actor: "CLIENT_A"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
      headers:
        from: "<sip:custom_alice@ims.example.com>;tag=999"
        to: "<sip:custom_bob@ims.example.com>"
        call-id: "custom-call-id-lowercase"
        cseq: "42 INVITE"
        contact: "<sip:custom@127.0.0.1:5060>"
        content-type: "application/sdp"
      body:
        sdp: "v=0\\no=alice"
    - step: 2
      actor: "SERVER_B"
      action: "send response"
      protocol: "SIP"
      type: "200"
      headers:
        contact: "<sip:custom_srv@127.0.0.1:5070>"
        content-type: "application/sdp"
      body:
        sdp: "v=0\\no=bob"
"""


def test_compile_sipp_case_insensitive_headers(tmp_path: Path):
    tc = load_yaml_scenario(SAMPLE_CASE_INSENSITIVE_HEADERS_YAML)
    compiled = compile_sipp_scenarios(tc, tmp_path)

    # Verify request headers in CLIENT_A scenario
    assert "CLIENT_A" in compiled
    client_a_xml = compiled["CLIENT_A"].read_text()
    assert "from: <sip:custom_alice@ims.example.com>;tag=999" in client_a_xml
    assert "From: <sip:sipp@[local_ip]:[local_port]>;tag=[pid]SIPpTag00[call_number]" not in client_a_xml
    assert "to: <sip:custom_bob@ims.example.com>" in client_a_xml
    assert "To: <sip:[service]@[remote_ip]:[remote_port]>" not in client_a_xml
    assert "call-id: custom-call-id-lowercase" in client_a_xml
    assert "Call-ID: [call_id]" not in client_a_xml
    assert "cseq: 42 INVITE" in client_a_xml
    assert "CSeq: 1 INVITE" not in client_a_xml
    assert "contact: <sip:custom@127.0.0.1:5060>" in client_a_xml
    assert "Contact: <sip:sipp@[local_ip]:[local_port]>" not in client_a_xml
    assert "content-type: application/sdp" in client_a_xml
    assert "Content-Type: application/sdp" not in client_a_xml

    # Verify response headers in SERVER_B scenario
    assert "SERVER_B" in compiled
    server_b_xml = compiled["SERVER_B"].read_text()
    assert "contact: <sip:custom_srv@127.0.0.1:5070>" in server_b_xml
    assert "Contact: <sip:[local_ip]:[local_port]>" not in server_b_xml
    assert "content-type: application/sdp" in server_b_xml
    assert "Content-Type: application/sdp" not in server_b_xml



def test_format_assertion_escapes_and_handles_start_line():
    import xml.etree.ElementTree as ET
    from ims_test.compiler.sipp import _format_assertion
    from ims_test.dsl.models import HeaderAssertion
    tag, log = _format_assertion(HeaderAssertion(header="X", matches='a"b&c<d'), 0)
    assert ET.fromstring(tag).get("regexp") == 'a"b&c<d'  # well-formed, round-trips
    ET.fromstring(log)
    status, _ = _format_assertion(HeaderAssertion(header="Status-Line", matches=".*433.*"), 1)
    assert 'search_in="msg"' in status and "header=" not in status


UAS_TO_TAG_YAML = """
test_case:
  id: "TC_UAS_TAG"
  title: "UAS To-tag"
  scope: "UNIT"
sut: {type: "SINGLE_COMPONENT", component: "MMTEL_AS"}
topology:
  emulated_nodes:
    - {name: "UAS", type: "SIP_PROXY", ip: "127.0.0.1", port: 5070}
scenario:
  - {step: 1, actor: "UAS", action: "receive request", protocol: "SIP", type: "INVITE"}
  - {step: 2, actor: "UAS", action: "send response", protocol: "SIP", type: "100"}
  - {step: 3, actor: "UAS", action: "send response", protocol: "SIP", type: "200"}
  - {step: 4, actor: "UAS", action: "receive request", protocol: "SIP", type: "BYE"}
  - {step: 5, actor: "UAS", action: "send response", protocol: "SIP", type: "200"}
"""


def test_compile_sipp_uas_final_response_to_invite_gets_to_tag(tmp_path: Path):
    xml = compile_sipp_scenarios(load_yaml_scenario(UAS_TO_TAG_YAML), tmp_path)["UAS"].read_text()
    sends = xml.split("<send>")[1:]
    assert "[last_To:]\n" in sends[0]                                  # 100 Trying: no tag
    assert "[last_To:];tag=[pid]SIPpTag01[call_number]" in sends[1]    # 200 to INVITE: dialog-forming
    assert "[last_To:]\n" in sends[2] and ";tag=" not in sends[2].split("[last_To:]")[1].split("\n")[0]  # 200 to BYE


def test_exists_false_needs_nonempty_match():
    # sipp hands an absent header to the regex as '', which ".*" would match.
    from ims_test.compiler.sipp import _format_assertion
    from ims_test.dsl.models import HeaderAssertion
    tag = _format_assertion(HeaderAssertion(header="Remote-Party-ID", exists=False))[0]
    assert 'regexp=".+"' in tag and 'check_it_inverse="true"' in tag


def test_not_matches_is_inverse_check():
    from ims_test.compiler.sipp import _format_assertion
    from ims_test.dsl.models import HeaderAssertion
    tag = _format_assertion(HeaderAssertion(header="Request-Line", not_matches="x"))[0]
    assert 'regexp="x"' in tag and 'search_in="msg"' in tag and 'check_it_inverse="true"' in tag


def test_start_line_equals_does_not_prepend_colon():
    import re
    import xml.etree.ElementTree as ET
    from ims_test.compiler.sipp import _format_assertion
    from ims_test.dsl.models import HeaderAssertion

    tag, _ = _format_assertion(
        HeaderAssertion(header="Request-Line", equals="INVITE sip:bob@ims.test SIP/2.0"), 0
    )
    elem = ET.fromstring(tag)
    assert elem.get("search_in") == "msg"
    assert elem.get("check_it") == "true"
    pattern = elem.get("regexp")
    assert re.search(pattern, "INVITE sip:bob@ims.test SIP/2.0\r\nVia: SIP/2.0/UDP 1.2.3.4", re.MULTILINE)
    assert not re.search(pattern, "INVITE sip:bob@ims.test.evil SIP/2.0\r\n", re.MULTILINE)


def test_multi_predicate_header_assertion_emits_all_checks_with_unique_vars(tmp_path: Path):
    import xml.etree.ElementTree as ET

    yaml_text = """
test_case:
  id: "TC_SIPP_MULTI_PRED"
  title: "Multi-predicate assertion"
  scope: "UNIT"
  sut: {type: "SINGLE_COMPONENT", component: "MMTEL_AS"}
  topology:
    emulated_nodes:
      - {name: "UAS", type: "SIP_PROXY", ip: "127.0.0.1", port: 5070}
  scenario:
    - step: 1
      actor: "UAS"
      action: "receive request"
      protocol: "SIP"
      type: "INVITE"
      assertions:
        - header: "History-Info"
          matches: "cause=302"
          not_matches: "privacy=history"
        - header: "From"
          exists: true
"""
    xml = compile_sipp_scenarios(load_yaml_scenario(yaml_text), tmp_path)["UAS"].read_text()
    root = ET.fromstring(xml)
    eregs = root.findall(".//ereg")
    assert len(eregs) == 3
    assert [e.get("assign_to") for e in eregs] == ["ims_test_m0", "ims_test_m1", "ims_test_m2"]
    assert eregs[0].get("regexp") == "cause=302" and eregs[0].get("check_it") == "true"
    assert eregs[1].get("regexp") == "privacy=history" and eregs[1].get("check_it_inverse") == "true"
    assert eregs[2].get("header") == "From" and eregs[2].get("check_it") == "true"


def test_request_uri_preserves_uri_params_and_handles_reversed_brackets():
    from ims_test.compiler.sipp import _request_uri_for_step
    from ims_test.dsl.models import ScenarioStep

    step_params = ScenarioStep.model_validate({
        "step": 1, "actor": "UE", "action": "send request", "protocol": "SIP", "type": "INVITE",
        "headers": {"To": '"Bob" <sip:+15550001@ims.test;user=phone>;tag=abc'},
    })
    assert _request_uri_for_step(step_params) == "sip:+15550001@ims.test;user=phone"

    step_reversed = ScenarioStep.model_validate({
        "step": 1, "actor": "UE", "action": "send request", "protocol": "SIP", "type": "INVITE",
        "headers": {"To": '">Bob" <sip:bob@ims.test>'},
    })
    assert _request_uri_for_step(step_reversed) == "sip:bob@ims.test"


def test_compile_sipp_does_not_duplicate_via_or_max_forwards_and_escapes_xml(tmp_path: Path):
    import xml.etree.ElementTree as ET

    yaml_text = """
test_case:
  id: "TC_SIPP_XML_SAFE"
  title: "XML escaping and Via/Max-Forwards override"
  scope: "UNIT"
  sut: {type: "SINGLE_COMPONENT", component: "MMTEL_AS"}
  topology:
    emulated_nodes:
      - {name: "CLIENT_A", type: "SIP_CLIENT", ip: "127.0.0.1", port: 5060}
  scenario:
    - step: 1
      actor: "CLIENT_A"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      headers:
        Via: "SIP/2.0/UDP 10.0.0.1:5060;branch=z9hG4bK-custom"
        Max-Forwards: "65"
        X-Raw: "payload ]]> break"
    - step: 2
      actor: "CLIENT_A"
      action: "stream audio"
      protocol: "RTP"
      type: "PCAP"
      body:
        pcap_file: 'a"b&c.pcap'
"""
    xml_text = compile_sipp_scenarios(load_yaml_scenario(yaml_text), tmp_path)["CLIENT_A"].read_text()
    assert 'encoding="UTF-8"' in xml_text
    # Must parse as valid XML despite ]]> in CDATA and quotes/& in pcap_file
    root = ET.fromstring(xml_text)
    send_text = root.find("./send").text
    assert "X-Raw: payload ]]> break" in send_text
    assert send_text.count("Max-Forwards:") == 1
    assert "Max-Forwards: 65" in send_text
    assert send_text.count("Via:") == 1
    assert "branch=z9hG4bK-custom" in send_text
    assert root.find(".//exec").get("play_pcap_audio") == 'a"b&c.pcap'
