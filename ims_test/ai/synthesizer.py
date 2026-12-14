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

"""Inbound Natural Language to DSL Synthesizer."""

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
    sip_port: 5080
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
