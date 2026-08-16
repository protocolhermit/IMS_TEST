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
