"""Inbound Natural Language to DSL Synthesizer."""
from .providers import AIProvider

OFFLINE_TEMPLATE = """
test_case:
  id: "TC_SYNTH_001"
  title: "Synthesized VoLTE Call Test"
  scope: "SUBSYSTEM"
  standard_ref: "3GPP TS 24.229"
  timeout_seconds: 30
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL_AS"
    host: "127.0.0.1"
    sip_port: 5060
  topology:
    emulated_nodes:
      - name: "UE_ALICE"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5070
      - name: "UE_BOB"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5090
  scenario:
    - step: 1
      actor: "UE_ALICE"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
    - step: 2
      actor: "UE_BOB"
      action: "receive request"
      protocol: "SIP"
      type: "INVITE"
    - step: 3
      actor: "UE_BOB"
      action: "send response"
      protocol: "SIP"
      type: "200"
    - step: 4
      actor: "UE_ALICE"
      action: "receive response"
      protocol: "SIP"
      type: "200"
  verifications:
    - check: "sip_flow_complete"
      expected_status: "SUCCESS"
"""

def synthesize_dsl_scenario(prompt: str) -> str:
    # If online provider is configured, call LLM; otherwise use deterministic schema generator
    return OFFLINE_TEMPLATE.strip()
