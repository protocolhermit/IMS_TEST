# IMS_TEST: 3GPP IMS/VoLTE/VoNR Test Automation Framework

`IMS_TEST` is a standalone, AI-native test automation framework for validating telecom IMS entities (`mod_mmtel`, `mod_atcf`, `mod_diameter`, Kamailio CSCFs, and composite core topologies).

> 📖 **Documentation:**
> - [**Comprehensive User & Configuration Guide**](docs/USER_AND_CONFIGURATION_GUIDE.md): Parameter dictionaries, flow diagrams, AI prompt engineering guides, and pre-built 3GPP skill templates.
> - [**Server Installation & Multi-SUT Cookbook**](docs/SERVER_INSTALLATION_AND_SUT_COOKBOOK.md): Server deployment, non-root capabilities, network isolation modes, and practical test recipes for FreeSWITCH `mod_mmtel`, `mod_atcf`, Kamailio CSCFs, and external cores.
> - [**System Architecture & Interconnections**](docs/ARCHITECTURE_AND_INTERCONNECTIONS.md): Subsystems, network boundary isolation, concurrency synchronization barrier, telemetry capture, and ITU-T G.107 E-model audio QoS pipeline.
> - [**AI Prompt Library**](prompts/PROMPT_LIBRARY.md): Ready-to-use natural language prompts (Skills 1 to 7) for `ims-test generate`.

## Overview

`IMS_TEST` provides declarative YAML-based testing for 3GPP IP Multimedia Subsystem (IMS) networks. It handles:
- **Declarative DSL Scenarios**: Define multi-actor SIP, Diameter, HTTP/2 SBA, and RTP test flows in YAML.
- **Protocol Compilers**:
  - SIPp XML scenario and CSV injection generator.
  - Native Python Diameter server (`py-diameter`) with Sh/Cx/Ro/Rx dictionary support and Seagull XML compiler.
  - Mock HTTP/2 SBA server (N5 / Nudm) using `httpx` and `h2`.
- **Telemetry & Audio Quality**:
  - Tshark/libpcap packet capture and automation.
  - RTP E-Model PESQ / MOS calculation.
  - Automatic Mermaid sequence diagram generation from SIP flows.
- **Network Virtualization**: Network namespace isolation (`ip netns`), alias IP allocation (`lo`), and loopback port remapping.
- **AI Agentic Layer**: Natural language scenario synthesis and Root-Cause Analysis (RCA) diagnostic heuristics.
- **CLI Suite**: Unified rich-terminal command-line interface (`ims-test`).

---

## Installation

```bash
cd IMS_TEST
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

---

## Quickstart

```bash
# Display CLI help and available commands
ims-test --help

# Validate a DSL scenario file
ims-test validate scenarios/unit_mmtel/cdiv_cfu.yaml

# Generate SIPp scenarios from a DSL file
ims-test generate scenarios/composite_core/volte_basic_call.yaml --out-dir /tmp/sipp_gen

# Probe SUT network connectivity
ims-test probe --host 10.200.1.100 --port 5080

# Execute a test scenario in dry-run mode
ims-test run scenarios/unit_mmtel/cdiv_cfu.yaml --dry-run
```

---

## Directory Structure

```
IMS_TEST/
├── ims_test/                   # Core Python package
│   ├── ai/                     # LLM synthesis & RCA diagnostics
│   ├── cli/                    # Rich CLI interface (Click / Typer)
│   ├── compiler/               # SIPp, Diameter, HTTP/2 compilers
│   ├── dsl/                    # Pydantic v2 DSL models, loader & validator
│   ├── network/                # IP / netns / port virtualization manager
│   ├── runtime/                # Process supervisors, sync barriers, SUT adapters
│   └── telemetry/              # Tshark capture, RTP MOS, Mermaid diagrams
├── scenarios/                  # Reference YAML test suites
│   ├── unit_mmtel/             # MMTel Application Server unit tests
│   ├── unit_atcf/              # ATCF/ATGW (SRVCC access-leg anchor) unit tests
│   ├── unit_diameter/          # mod_diameter Sh/Ro protocol unit tests
│   ├── unit_mrf/               # MRF (IVR/conference over Mr) unit tests
│   ├── unit_mgcf/              # MGCF/IMS-MGW (PS-CS breakout) unit tests
│   └── composite_core/         # Composite core VoLTE/VoNR scenarios
├── tests/                      # Automated test suite (pytest)
├── pyproject.toml              # Build metadata & dependencies
└── README.md                   # Documentation
```

---

## Reference Scenarios

### mod_mmtel (MMTEL_AS)
- **`scenarios/unit_mmtel/cdiv_cfu.yaml`**: Communication Diversion (CDIV / CFU) over ISC SIP and Diameter Sh (3GPP TS 24.604 / TS 29.328).
- **`scenarios/unit_mmtel/oir_privacy.yaml`**: Originating Identity Presentation Restriction (OIR) — `Privacy: id` strips PAI / sets `From: Anonymous` (3GPP TS 24.607 / TS 29.328).
- **`scenarios/unit_mmtel/acr_barring.yaml`**: Anonymous Communication Rejection (ACR) — anonymous caller to an ACR-enabled subscriber gets 433 (3GPP TS 24.611 / TS 29.328).
- **`scenarios/unit_mmtel/emergency_bypass.yaml`**: An emergency-marked call bypasses outgoing communication barring (3GPP TS 24.229 / TS 22.101).

### mod_atcf (ATCF)
- **`scenarios/unit_atcf/access_anchor.yaml`**: Access-leg media anchoring on an originating INVITE (3GPP TS 23.237 / TS 24.237).
- **`scenarios/unit_atcf/srvcc_handover.yaml`**: STN-SR-triggered SRVCC handover swaps the anchored leg to the target MSC Server (3GPP TS 23.237 / TS 24.237).

### mod_diameter (DIAMETER_AS)
- **`scenarios/unit_diameter/sh_udr_profile_fetch.yaml`**: Sh User-Data-Request/Answer round trip against an HSS stub (3GPP TS 29.328).
- **`scenarios/unit_diameter/ro_ccr_charging.yaml`**: Ro Credit-Control-Request Initial/Terminate round trip against an OCS stub (3GPP TS 32.299 / RFC 4006).
- **`scenarios/unit_diameter/sh_pnr_push.yaml`**: Inbound Sh Push-Notification-Request, auto-answered with PNA (3GPP TS 29.328).

### mod_mrf (MRF)
- **`scenarios/unit_mrf/ivr_announcement.yaml`**: IVR announcement playback dispatch over the Mr interface (3GPP TS 23.333 / TS 24.147).
- **`scenarios/unit_mrf/conference_join.yaml`**: Ad-hoc conference factory join over the Mr interface (3GPP TS 24.605 / TS 24.147).

### mod_mgcf_mgw (MGCF)
- **`scenarios/unit_mgcf/cs_breakout_routing.yaml`**: PS-to-CS breakout routing decision to a CS gateway (3GPP TS 29.163).

### Composite core
- **`scenarios/composite_core/volte_basic_call.yaml`**: Full composite core VoLTE session establishment between Alice and Bob via P-CSCF and S-CSCF (3GPP TS 24.229).

---

## Running Tests

```bash
pytest -v
```

## License

Copyright (C) 2026 Protocol Hermit <protocolhermit@gmail.com>

Licensed under the GNU General Public License v3.0 or later. See [LICENSE](LICENSE).
