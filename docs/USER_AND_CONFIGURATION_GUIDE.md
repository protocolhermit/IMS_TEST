# IMS_TEST User & Configuration Guide

**Framework:** `IMS_TEST` — Standalone AI-Driven 3GPP IMS/VoLTE/VoNR Emulation & Test Automation Framework  
**Version:** 0.1.0  
**Target Audience:** Telecom QA Engineers, VoIP/IMS Developers, Core Network Architects, CI/CD Pipeline Engineers  
**Standards Covered:** 3GPP TS 24.229 (SIP/IMS Core), TS 24.604 (MMTel CDIV), TS 24.607 (OIP/OIR), TS 24.610 (Hold/Resume), TS 24.605 (CONF), TS 24.237 (ATCF SRVCC), TS 29.229 (Cx), TS 29.328 (Sh), TS 29.214 (Rx), TS 32.299 (Ro), 5G SBA (N5/N70), ITU-T G.107 (E-Model MOS).

---

## Table of Contents

- [1. Overview & Architecture](#1-overview--architecture)
  - [1.1 System Architecture & Emulation Model](#11-system-architecture--emulation-model)
  - [1.2 End-to-End Test Execution Flow Diagram](#12-end-to-end-test-execution-flow-diagram)
  - [1.3 SUT Boundary & Isolation Matrix](#13-sut-boundary--isolation-matrix)
  - [1.4 AI Closed-Loop Lifecycle](#14-ai-closed-loop-lifecycle)
- [2. Quickstart & Installation](#2-quickstart--installation)
  - [2.1 Prerequisites & System Dependencies](#21-prerequisites--system-dependencies)
  - [2.2 Installation & Environment Setup](#22-installation--environment-setup)
  - [2.3 Running Your First Scenario](#23-running-your-first-scenario)
- [3. Configuration File Format (YAML DSL Specification)](#3-configuration-file-format-yaml-dsl-specification)
  - [3.1 Complete Annotated Configuration Blueprint](#31-complete-annotated-configuration-blueprint)
  - [3.2 Top-Level DSL Hierarchy](#32-top-level-dsl-hierarchy)
- [4. Detailed Parameter Reference (Dictionary)](#4-detailed-parameter-reference-dictionary)
  - [4.1 `test_case` (Metadata & Scope)](#41-test_case-metadata--scope)
  - [4.2 `sut` (System Under Test Definition)](#42-sut-system-under-test-definition)
  - [4.3 `topology.emulated_nodes` (Peer Stubs)](#43-topologyemulated_nodes-peer-stubs)
  - [4.4 `scenario` (Steps & Actions)](#44-scenario-steps--actions)
  - [4.5 `assertions` (Header & AVP Validation)](#45-assertions-header--avp-validation)
  - [4.6 `verifications` (QoS, Audio MOS & Flow Rules)](#46-verifications-qos-audio-mos--flow-rules)
- [5. Protocol Emulation Capabilities](#5-protocol-emulation-capabilities)
  - [5.1 SIP / SDP & Audio Media Streaming (SIPp Engine)](#51-sip--sdp--audio-media-streaming-sipp-engine)
  - [5.2 Diameter Emulation (Async Python Server & Seagull Compiler)](#52-diameter-emulation-async-python-server--seagull-compiler)
  - [5.3 5G SBA HTTP/2 Mock Server (N5 / N70 REST APIs)](#53-5g-sba-http2-mock-server-n5--n70-rest-apis)
  - [5.4 SUT Adapters (FreeSWITCH, Kamailio, External SUTs)](#54-sut-adapters-freeswitch-kamailio-external-suts)
- [6. AI Configuration & Provider Setup](#6-ai-configuration--provider-setup)
  - [6.1 AI Architecture & Provider Layer](#61-ai-architecture--provider-layer)
  - [6.2 Configuring Google Gemini](#62-configuring-google-gemini)
  - [6.3 Configuring OpenAI & Azure OpenAI](#63-configuring-openai--azure-openai)
  - [6.4 Configuring Local LLMs (Ollama / LiteLLM)](#64-configuring-local-llms-ollama--litellm)
  - [6.5 Zero-API Key Deterministic Offline Mode](#65-zero-api-key-deterministic-offline-mode)
  - [6.6 Environment Variables & Configuration Matrix](#66-environment-variables--configuration-matrix)
- [7. AI Prompt Engineering & Predefined Skills Library](#7-ai-prompt-engineering--predefined-skills-library)
  - [7.1 Inbound Prompt Synthesizer & Closed-Loop Validation](#71-inbound-prompt-synthesizer--closed-loop-validation)
  - [7.2 How to Write Effective 3GPP Test Prompts](#72-how-to-write-effective-3gpp-test-prompts)
  - [7.3 Predefined Prompt & Skill Catalog](#73-predefined-prompt--skill-catalog)
  - [7.4 Outbound Root-Cause Analysis (RCA) Diagnostics](#74-outbound-root-cause-analysis-rca-diagnostics)
- [8. How-To Guides & Practical Recipes](#8-how-to-guides--practical-recipes)
  - [8.1 Recipe 1: Isolated Unit Test for MMTel AS (CDIV / CFU over ISC & Sh)](#81-recipe-1-isolated-unit-test-for-mmtel-as-cdiv--cfu-over-isc--sh)
  - [8.2 Recipe 2: Composite Subsystem Test (Alice Calling Bob via P-CSCF & S-CSCF)](#82-recipe-2-composite-subsystem-test-alice-calling-bob-via-p-cscf--s-cscf)
  - [8.3 Recipe 3: Audio Media Verification & MOS Quality Check](#83-recipe-3-audio-media-verification--mos-quality-check)
  - [8.4 Recipe 4: Full End-to-End AI Workflow](#84-recipe-4-full-end-to-end-ai-workflow)
- [9. CLI Command Reference](#9-cli-command-reference)
  - [9.1 `ims-test run`](#91-ims-test-run)
  - [9.2 `ims-test validate`](#92-ims-test-validate)
  - [9.3 `ims-test generate`](#93-ims-test-generate)
  - [9.4 `ims-test rca`](#94-ims-test-rca)
  - [9.5 `ims-test probe`](#95-ims-test-probe)
- [10. Reports & Diagnostic Artifacts](#10-reports--diagnostic-artifacts)
  - [10.1 Report Directory Hierarchy](#101-report-directory-hierarchy)
  - [10.2 Interpreting `call_flow.md` (Mermaid Diagrams)](#102-interpreting-call_flowmd-mermaid-diagrams)
  - [10.3 Interpreting `rtp_analysis.json` & `ai_diagnostic_report.md`](#103-interpreting-rtp_analysisjson--ai_diagnostic_reportmd)
- [11. Troubleshooting & FAQ](#11-troubleshooting--faq)

---

## 1. Overview & Architecture

### 1.1 System Architecture & Emulation Model

`IMS_TEST` is designed around **declarative boundary isolation**. In traditional telecom testing, spinning up an entire IMS core (HSS, PCRF, P-CSCF, I-CSCF, S-CSCF, MMTel AS, MRF, ENUM) is heavyweight, slow, and makes isolating a bug in a single module nearly impossible.

`IMS_TEST` solves this by introducing a **dynamic complement model**: you declare which component(s) are under test (the **SUT**), and the framework automatically spins up lightweight, high-speed emulators for everything else.

```text
+───────────────────────────────────────────────────────────────────────────────────────────+
|                                    IMS_TEST FRAMEWORK                                     |
|                                                                                           |
|  +─────────────────────────────────────────────────────────────────────────────────────+  |
|  |                                  AI AGENT LAYER                                     |  |
|  |   [ Inbound Synthesizer: Prompt -> YAML ]     [ Outbound Diagnostics: PCAP -> RCA ] |  |
|  +─────────────────────────────────────────────────────────────────────────────────────+  |
|                                            │                                              |
|                                            ▼                                              |
|  +─────────────────────────────────────────────────────────────────────────────────────+  |
|  |                            DSL COMPILER & VALIDATOR                                 |  |
|  |   • Pydantic v2 Schema Engine                 • Boundary Consistency Resolver       |  |
|  |   • SIPp XML State Machine Generator          • Seagull & PyDiameter AVP Compilers  |  |
|  |   • 5G SBA HTTP/2 Mock Server Engine                                                |  |
|  +─────────────────────────────────────────────────────────────────────────────────────+  |
|                                            │                                              |
|                                            ▼                                              |
|  +─────────────────────────────────────────────────────────────────────────────────────+  |
|  |                        NETWORK & RUNTIME SUPERVISOR                                 |  |
|  |   • Virtual IP / Netns Provisioner            • Multi-Daemon Process Supervisor     |  |
|  |   • Subprocess Synchronization Barrier        • SUT Adapters (FS, Kamailio, Ext)    |  |
|  |   • Live Packet Sniffer & Slicer (tshark)                                           |  |
|  +─────────────────────────────────────────────────────────────────────────────────────+  |
+───────────────────────────────────────────────────────────────────────────────────────────+
       │ (SIP/SDP/RTP)                    │ (Diameter Cx/Sh/Rx/Ro)          │ (HTTP/2 SBA)
       ▼                                  ▼                                 ▼
+──────────────+                   +──────────────+                  +──────────────+
|  SIPp Stubs  |                   | PyDiameter / |                  | HTTP/2 Mock  |
| (UEs, S-CSCF)|                   | Seagull Stub |                  | (PCF / UDM)  |
+──────────────+                   +──────────────+                  +──────────────+
       │                                  │                                 │
       └──────────────────────────────────┼─────────────────────────────────┘
                                          │
                                          ▼
+───────────────────────────────────────────────────────────────────────────────────────────+
|                                SYSTEM UNDER TEST (SUT)                                    |
|   [ Mode 1: Isolated Unit ]           [ Mode 2: Composite Subsystem ]   [ Mode 3: Core ]  |
|   • FreeSWITCH mod_mmtel AS alone     • Kamailio (P+I+S-CSCF)           • Full IMS Core   |
|   • FreeSWITCH mod_atcf alone         • CSCFs + MMTel AS Combined                         |
+───────────────────────────────────────────────────────────────────────────────────────────+
```

---

### 1.2 End-to-End Test Execution Flow Diagram

The following sequence diagram illustrates the lifecycle of an `ims-test run` execution:

```mermaid
sequenceDiagram
    autonumber
    actor User as User / AI Agent
    participant CLI as Typer CLI (ims-test)
    participant DSL as DSL Loader & Validator
    participant Net as Network Manager
    participant Comp as Protocol Compilers
    participant Super as Process Supervisor
    participant Capture as Packet Sniffer (tshark)
    participant SUT as System Under Test (SUT)
    participant Stubs as Emulated Stubs (SIPp / PyDiameter)
    participant Telem as Telemetry & Reporting

    User->>CLI: ims-test run scenario.yaml
    CLI->>DSL: Load & Validate Scenario YAML
    DSL-->>CLI: Verified TestCase Object
    
    CLI->>Net: Allocate IP Aliases / Port Mappings
    Net-->>CLI: Network Topology Ready
    
    CLI->>Comp: Compile Scenarios (SIPp XML, Diameter AVPs)
    Comp-->>CLI: Generated Artifacts in report_dir/
    
    CLI->>Capture: Start Background Sniffer (filtered by test IPs/ports)
    Capture-->>CLI: Capturing to trace_capture.pcap
    
    CLI->>Super: Check/Launch SUT Adapter
    Super->>SUT: Probe Health (SIP OPTIONS / TCP Connect)
    SUT-->>Super: SUT Healthy
    
    CLI->>Super: Start Background Server Stubs (Diameter / HTTP2 / UAS)
    Super->>Stubs: Bind Listen Sockets
    Stubs-->>Super: Sockets Ready (Sync Barrier Released)
    
    CLI->>Super: Execute Active Clients (SIP UAC Trigger)
    Super->>Stubs: Launch SIPp UAC
    Stubs->>SUT: Send Inbound SIP/Diameter Traffic
    SUT->>Stubs: Process & Respond / Query Peer Stubs
    Stubs-->>Super: Execution Complete (Exit Code 0)
    
    CLI->>Capture: Stop Sniffer & Finalize PCAP
    CLI->>Super: Gracefully Terminate Helper Daemons
    CLI->>Net: Cleanup Virtual IPs / Ports
    
    CLI->>Telem: Parse PCAP & Compute Metrics
    Telem->>Telem: Generate call_flow.md (Mermaid)
    Telem->>Telem: Calculate RTP Jitter, Loss & MOS (rtp_analysis.json)
    Telem-->>CLI: Run Summary (PASS / FAIL)
    CLI-->>User: Rich Terminal Output + Report Directory
```

---

### 1.3 SUT Boundary & Isolation Matrix

Depending on the scope specified in your test scenario, `IMS_TEST` determines which interfaces are exposed by the SUT and automatically activates the required peer stubs:

| Scope | SUT Target | Interfaces Exposed by SUT | Surrounding Emulators Activated |
| :--- | :--- | :--- | :--- |
| **`UNIT`** | **`MMTEL_AS`** *(FreeSWITCH)* | • ISC (SIP proxying)<br>• Sh (Diameter subscriber data)<br>• Ro (Online charging) | • **S-CSCF ISC Stub** (SIPp)<br>• **HSS Sh Stub** (PyDiameter)<br>• **OCS Ro Stub** (PyDiameter)<br>• **MRF Media Stub** (SIPp / RTP) |
| **`UNIT`** | **`ATCF` / `EATF`** *(FreeSWITCH)* | • Gm (SIP UE access)<br>• Mw (SIP Core routing)<br>• I2 / Mg (SRVCC Handover) | • **UE Stub** (SIPp)<br>• **P/S-CSCF Stub** (SIPp)<br>• **MSC Server Stub** (SIPp) |
| **`UNIT`** | **`P_CSCF`** *(Kamailio)* | • Gm (SIP/TLS)<br>• Mw (SIP to I/S-CSCF)<br>• Rx (Diameter PCRF) | • **Calling & Called UEs** (SIPp)<br>• **S-CSCF Stub** (SIPp)<br>• **PCRF Rx Stub** (PyDiameter) |
| **`SUBSYSTEM`** | **`CSCFs + MMTel AS`** | • Gm (SIP UE interface)<br>• Cx, Rx, Sh (Diameter) | • **UE Alice & Bob** (SIPp)<br>• **HSS & PCRF Stubs** (PyDiameter)<br>• **RTP Media Streamer** (SIPp) |
| **`E2E_CORE`** | **Full IMS Core** | • Gm (SIP access)<br>• N5 / N70 (5G SBA APIs) | • **Calling/Called UEs** (SIPp)<br>• **5G PCF / UDM Stubs** (HTTP/2 Mock) |

---

### 1.4 AI Closed-Loop Lifecycle

`IMS_TEST` features a full inbound and outbound AI loop:

```text
               +──────────────────────────────────────────────+
               |        Natural Language Test Prompt          |
               | ("Test VoLTE Alice calling Bob with CFU...") |
               +──────────────────────────────────────────────+
                                       │
                                       ▼
               +──────────────────────────────────────────────+
               |         INBOUND: AI SYNTHESIZER              |
               |  • Injects 3GPP Pydantic schemas             |
               |  • Generates strict YAML DSL                 |
               |  • Closed-Loop Self-Validation with Pydantic |
               +──────────────────────────────────────────────+
                                       │
                                       ▼
               +──────────────────────────────────────────────+
               |        ims-test Execution Runtime            |
               |  • Runs SIPp, PyDiameter, and SUT Sandbox    |
               |  • Slices test-scoped PCAP & process logs    |
               +──────────────────────────────────────────────+
                                       │
                        (On Failure or Assertion Error)
                                       │
                                       ▼
               +──────────────────────────────────────────────+
               |         OUTBOUND: AI RCA DIAGNOSTICS         |
               |  • Ingests failed assertion & error logs     |
               |  • Dissects PCAP ladder sequence             |
               |  • Matches against 3GPP TS clauses           |
               |  • Produces actionable C/config fix advice   |
               +──────────────────────────────────────────────+
                                       │
                                       ▼
               +──────────────────────────────────────────────+
               |           ai_diagnostic_report.md            |
               +──────────────────────────────────────────────+
```

---

## 2. Quickstart & Installation

### 2.1 Prerequisites & System Dependencies

`IMS_TEST` requires:
* **Linux OS** (Ubuntu 20.04+, Debian 11+, RHEL/CentOS 8+, or Rocky Linux)
* **Python 3.11+**
* **SIPp (v3.6+)** — for SIP/SDP signaling execution:
  ```bash
  sudo apt-get update && sudo apt-get install -y sipp
  ```
* **Wireshark / TShark / Dumpcap** — for test-scoped packet capture and RTP analysis:
  ```bash
  sudo apt-get install -y tshark tshark-common dumpcap
  ```

### 2.2 Installation & Environment Setup

Navigate to the `IMS_TEST/` directory and install the package in editable mode:

```bash
cd IMS_TEST

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install ims_test in editable mode with development & AI dependencies
pip install -e ".[ai]"
```

Verify the installation:
```bash
ims-test --version
# Output: ims-test version: 0.1.0

ims-test --help
```

---

### 2.3 Running Your First Scenario

Run validation on a packaged reference scenario:
```bash
ims-test validate scenarios/unit_mmtel/cdiv_cfu.yaml
```

Run test execution in dry-run mode (validates compilation and prints plan without binding sockets):
```bash
ims-test run scenarios/unit_mmtel/cdiv_cfu.yaml --dry-run
```

Execute the scenario against an active SUT target:
```bash
ims-test run scenarios/unit_mmtel/cdiv_cfu.yaml
```

---

## 3. Configuration File Format (YAML DSL Specification)

Every test scenario in `IMS_TEST` is written in human-readable, machine-validatable YAML complying with Pydantic v2 schemas.

### 3.1 Complete Annotated Configuration Blueprint

Below is the exhaustive, full-featured YAML configuration template demonstrating all available configuration blocks and parameter options:

```yaml
# ==============================================================================
# IMS_TEST SCENARIO CONFIGURATION BLUEPRINT
# ==============================================================================

test_case:
  # Unique alphanumeric scenario identifier
  id: "TC_UNIT_MMTEL_CDIV_001"
  
  # Descriptive title for the test run
  title: "MMTel AS Unit Test - Communication Diversion (CDIV / CFU) over ISC & Sh"
  
  # Test scope: UNIT | SUBSYSTEM | E2E_CORE
  scope: "UNIT"
  
  # Standard clause reference for documentation and RCA mapping
  standard_ref: "3GPP TS 24.604 / TS 29.328"
  
  # Total execution timeout in seconds before aborting
  timeout_seconds: 20

# ------------------------------------------------------------------------------
# SUT (SYSTEM UNDER TEST) CONFIGURATION
# ------------------------------------------------------------------------------
sut:
  # SUT Type: SINGLE_COMPONENT (for unit tests) or COMPOSITE_NODES (for multi-node)
  type: "SINGLE_COMPONENT"
  
  # Component name under test (e.g. MMTEL_AS, ATCF, P_CSCF, S_CSCF)
  component: "MMTEL_AS"
  
  # Target SUT Host IP address or hostname
  host: "10.200.1.100"
  
  # Target SIP listening port on the SUT
  sip_port: 5080
  
  # Target Diameter listening port on the SUT (if applicable)
  diameter_port: 3868

  # Note: For COMPOSITE_NODES, use the 'components' list instead:
  # components:
  #   - name: "P_CSCF"
  #     role: "SBC_PROXY"
  #     ip: "10.200.1.1"
  #     port: 5060
  #   - name: "S_CSCF"
  #     role: "REGISTRAR_ROUTER"
  #     ip: "10.200.1.2"
  #     port: 5060

# ------------------------------------------------------------------------------
# TOPOLOGY CONFIGURATION (EMULATED PEER NODES)
# ------------------------------------------------------------------------------
topology:
  emulated_nodes:
    # 1. SIP Proxy / S-CSCF Emulator
    - name: "S_CSCF_STUB"
      type: "SIP_PROXY"            # SIP_CLIENT | SIP_PROXY | DIAMETER_SERVER | HTTP2_SBA_SERVER
      ip: "10.200.1.10"
      port: 5060
      identity: "sip:scscf.ims.example.com"

    # 2. Diameter HSS Sh Server Emulator
    - name: "HSS_SH_STUB"
      type: "DIAMETER_SERVER"
      interface: "Sh"              # Sh | Cx | Dx | Rx | Ro | Rf
      ip: "10.200.1.50"
      port: 3868

# ------------------------------------------------------------------------------
# SCENARIO EXECUTION STEPS
# ------------------------------------------------------------------------------
scenario:
  # Step 1: Emulated S-CSCF sends ISC INVITE to MMTel AS
  - step: 1
    actor: "S_CSCF_STUB"
    action: "send request"         # send request | receive request | send response | receive response | stream audio | wait condition
    protocol: "SIP"                # SIP | DIAMETER | HTTP2 | RTP
    type: "INVITE"                 # SIP Method (INVITE, BYE, etc.) or Diameter Command (UDR, AAR, etc.)
    destination: "sut"             # Destination node name or "sut"
    timeout_ms: 5000
    headers:
      Route: "<sip:mmtel@10.200.1.100:5080;lr;mode=orig>"
      From: "<sip:alice@ims.example.com>;tag=1111"
      To: "<sip:bob@ims.example.com>"
      P-Asserted-Identity: "<sip:alice@ims.example.com>"
      P-Served-User: "<sip:bob@ims.example.com>;sescase=term;regstate=reg"
      Supported: "100rel, timer"
      Content-Type: "application/sdp"
    body:
      sdp_media: "audio"
      codec: "AMR-WB/16000"

  # Step 2: MMTel AS queries HSS over Sh for Bob's CFU diversion rules
  - step: 2
    actor: "HSS_SH_STUB"
    action: "receive request"
    protocol: "DIAMETER"
    type: "UDR"                    # User-Data-Request
    assertions:
      - avp: "Data-Reference"
        expected: 0                # 0 = RepositoryData

  # Step 3: HSS returns User-Data-Answer with diversion rule to Charlie
  - step: 3
    actor: "HSS_SH_STUB"
    action: "send response"
    protocol: "DIAMETER"
    type: "UDA"                    # User-Data-Answer
    avps:
      Result-Code: 2001            # 2001 = DIAMETER_SUCCESS
      User-Data: "<CommunicationDiversion><ForwardTo>sip:charlie@ims.example.com</ForwardTo></CommunicationDiversion>"

  # Step 4: MMTel AS forwards diverted INVITE back to S-CSCF
  - step: 4
    actor: "S_CSCF_STUB"
    action: "receive request"
    protocol: "SIP"
    type: "INVITE"
    assertions:
      - header: "Request-Line"
        matches: ".*sip:charlie@ims.example.com.*"
      - header: "History-Info"
        matches: ".*sip:bob@ims.example.com.*index=1.*"

  # Step 5: S-CSCF answers 200 OK
  - step: 5
    actor: "S_CSCF_STUB"
    action: "send response"
    protocol: "SIP"
    type: "200"

# ------------------------------------------------------------------------------
# VERIFICATIONS & METRICS RULES
# ------------------------------------------------------------------------------
verifications:
  # Verify all SIP transactions finished without timeouts
  - check: "sip_flow_complete"
    expected_status: "SUCCESS"

  # Verify RTP audio packet loss remained within threshold
  - check: "rtp_packet_loss"
    threshold_percent: 0.5

  # Verify minimum voice quality Mean Opinion Score (MOS)
  - check: "min_mos_score"
    min_score: 4.0
```

---

### 3.2 Top-Level DSL Hierarchy

The DSL contains 5 primary blocks:

```text
root
├── test_case     (Metadata, test ID, standard reference, timeout)
├── sut           (Component under test, target host, ports)
├── topology      (List of emulated peer stubs: UEs, CSCFs, HSS, PCRF)
├── scenario      (Ordered list of steps, messages, headers, AVPs, assertions)
└── verifications (Post-execution validation rules: flow status, RTP QoS, MOS)
```

---

## 4. Detailed Parameter Reference (Dictionary)

### 4.1 `test_case` (Metadata & Scope)

| Field | Type | Required | Allowed Values | Description |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `string` | **Yes** | Alphanumeric (e.g. `TC_UNIT_001`) | Unique test case identifier used in logs and report folder naming. |
| `title` | `string` | **Yes** | Free text | Human-readable title of the test scenario. |
| `scope` | `string` | **Yes** | `UNIT`, `SUBSYSTEM`, `E2E_CORE` | Defines boundary isolation depth. |
| `standard_ref` | `string` | No | Free text (e.g. `3GPP TS 24.604`) | Specification clause reference cited during AI RCA diagnostics. |
| `timeout_seconds`| `integer`| No | Default: `30` | Max duration in seconds before the supervisor aborts the test run. |

---

### 4.2 `sut` (System Under Test Definition)

| Field | Type | Required | Allowed Values | Description |
| :--- | :--- | :--- | :--- | :--- |
| `type` | `string` | **Yes** | `SINGLE_COMPONENT`, `COMPOSITE_NODES` | Declares whether SUT is a single module or a multi-node composite. |
| `component` | `string` | Required if `SINGLE_COMPONENT` | `MMTEL_AS`, `ATCF`, `P_CSCF`, `S_CSCF`, `MRF`, etc. | Target component name. |
| `host` | `string` | Required if `SINGLE_COMPONENT` | IP address or hostname (e.g. `10.200.1.100`) | Network address of the SUT. |
| `sip_port` | `integer` | No | Default: `5060` (or `5080` for AS) | Target SIP port on SUT. |
| `diameter_port`| `integer` | No | Default: `3868` | Target Diameter port on SUT. |
| `components` | `list` | Required if `COMPOSITE_NODES` | List of `SUTComponent` objects | Defines individual nodes within a composite SUT (each with `name`, `role`, `ip`, `port`). |

---

### 4.3 `topology.emulated_nodes` (Peer Stubs)

Each entry in `topology.emulated_nodes` defines an actor emulated by the framework:

| Field | Type | Required | Allowed Values | Description |
| :--- | :--- | :--- | :--- | :--- |
| `name` | `string` | **Yes** | Alphanumeric (e.g. `UE_ALICE`, `HSS_STUB`) | Unique name used as the `actor` in scenario steps. |
| `type` | `string` | **Yes** | `SIP_CLIENT`, `SIP_PROXY`, `DIAMETER_SERVER`, `HTTP2_SBA_SERVER` | Protocol engine role assigned to this stub. |
| `ip` | `string` | **Yes** | IP address (e.g. `10.200.1.10`) | Dedicated IP address bound for this node. |
| `port` | `integer` | **Yes** | `1` – `65535` | Listening port for this node. |
| `interface` | `string` | Optional | `Sh`, `Cx`, `Dx`, `Rx`, `Ro`, `Rf`, `Gm`, `Mw`, `ISC` | 3GPP interface name (used by Seagull & PyDiameter to load AVPs). |
| `identity` | `string` | Optional | SIP URI (e.g. `sip:alice@ims.example.com`) | Public User Identity (IMPU) for SIP actors. |

---

### 4.4 `scenario` (Steps & Actions)

An ordered list of steps defining the sequence of messages exchanged:

| Field | Type | Required | Allowed Values | Description |
| :--- | :--- | :--- | :--- | :--- |
| `step` | `integer` | **Yes** | Sequential integers starting at `1` | Step sequence number. |
| `actor` | `string` | **Yes** | Must match a node in `topology` or `sut` | The entity sending or receiving the message. |
| `action` | `string` | **Yes** | `send request`, `receive request`, `send response`, `receive response`, `stream audio`, `wait condition` | Action type performed by the actor. |
| `protocol` | `string` | **Yes** | `SIP`, `DIAMETER`, `HTTP2`, `RTP` | Protocol used for this step. |
| `type` | `string` | **Yes** | SIP Method (`INVITE`, `BYE`), SIP Code (`200`, `180`), Diameter Command (`UDR`, `UDA`, `AAR`, `AAA`), HTTP Method (`POST`, `GET`) | Message type or status code. |
| `destination` | `string` | Required for `send` | `sut`, `sut.<subnode>`, or actor name | Recipient of the outgoing request. |
| `headers` | `map` | Optional | Map of header key/values | SIP headers (case-insensitive keys). |
| `avps` | `map` | Optional | Map of AVP key/values | Diameter AVPs (e.g. `Result-Code: 2001`, `User-Data: "..."`). |
| `body` | `map` | Optional | `sdp_media`, `codec`, `raw` | Payload body definition. |
| `assertions` | `list` | Optional | List of assertion objects | Validation checks applied to received messages. |
| `timeout_ms` | `integer` | Optional | Default: `5000` | Timeout in milliseconds for receiving a message. |

---

### 4.5 `assertions` (Header & AVP Validation)

Assertions validate incoming messages on `receive request` or `receive response` steps:

#### SIP Header Assertions
* `header`: Header name to check (e.g. `History-Info`, `P-Asserted-Identity`, `Request-Line`, `To`).
* `matches`: Regular expression pattern that must match the header value (e.g. `".*sip:charlie@ims.example.com.*"`).
* `equals`: Exact string equality match.
* `exists`: Boolean (`true`/`false`) asserting whether the header must or must not be present.

#### Diameter AVP Assertions
* `avp`: Name of the AVP (e.g. `Data-Reference`, `Auth-Application-Id`, `Result-Code`).
* `expected`: Expected integer or string value (e.g. `0`, `2001`, `16777236`).
* `matches`: Regex match on string-based AVP payloads.

---

### 4.6 `verifications` (QoS, Audio MOS & Flow Rules)

Post-test verification rules evaluated after traffic generation finishes:

| Check Name | Parameter | Description |
| :--- | :--- | :--- |
| `sip_flow_complete` | `expected_status: "SUCCESS"` | Asserts all SIP state machines completed cleanly without timeouts. |
| `rtp_packet_loss` | `threshold_percent: 0.5` | Asserts RTP packet loss percentage does not exceed threshold. |
| `max_jitter_ms` | `threshold_ms: 30.0` | Asserts max inter-arrival jitter in ms does not exceed threshold. |
| `min_mos_score` | `min_score: 4.0` | Asserts estimated ITU-T G.107 MOS score meets or exceeds minimum rating (1.0 - 4.5 scale). |

---

## 5. Protocol Emulation Capabilities

### 5.1 SIP / SDP & Audio Media Streaming (SIPp Engine)

`ims_test.compiler.sipp` converts DSL steps into optimized SIPp XML scenarios:
* **Automatic SIP State Maintenance:** Generates Call-ID, CSeq counters, branch tags, Contact URIs, and Via headers automatically.
* **3GPP IMS Header Injection:** Seamlessly supports `P-Asserted-Identity`, `P-Preferred-Identity`, `P-Access-Network-Info`, `P-Charging-Vector`, `History-Info`, `P-Served-User`, and `Service-Route`.
* **RTP Media Replay:** Automatically inserts `<exec play_pcap_audio="..."/>` tags when `action: "stream audio"` is specified with AMR-WB (16kHz), AMR-NB (8kHz), or G.711 PCMU/A audio PCAPs.
* **Dynamic CSV Data:** Uses `generate_sipp_csv` to feed subscriber IMSI, MSISDN, and authentication keys into SIPp runtime variables (`[field0]`, `[field1]`).

---

### 5.2 Diameter Emulation (Async Python Server & Seagull Compiler)

`IMS_TEST` provides two Diameter emulation backends:

1. **Built-in Pure-Python Async Diameter Server (`ims_test.compiler.py_diameter`)**:
   * Zero external dependencies.
   * Full RFC 6733 bitwise binary framing and 4-byte AVP boundary padding.
   * Built-in support for:
     * **Sh (TS 29.328):** `UDR`/`UDA` (User Data), `PUR`/`PUA` (Profile Update), `SNR`/`SNA` (Subscriptions).
     * **Cx / Dx (TS 29.229):** `UAR`/`UAA` (Auth), `MAR`/`MAA` (Multimedia Auth), `SAR`/`SAA` (Server Assignment).
     * **Rx (TS 29.214):** `AAR`/`AAA` (App Auth), `STR`/`STA` (Session Terminate).
     * **Ro / Rf (TS 32.299):** `CCR`/`CCA` (Credit Control).
   * Autonomous capabilities exchange (`CER`/`CEA`) and watchdog handshaking (`DWR`/`DWA`).
   * Protection against corrupt packets via `MAX_DIAMETER_MSG_SIZE = 65535` length checks.

2. **Seagull XML Scenario Compiler (`ims_test.compiler.seagull`)**:
   * Compiles XML scenarios and 3GPP Vendor 10415 dictionaries for high-throughput stress testing with the `seagull` binary.

---

### 5.3 5G SBA HTTP/2 Mock Server (N5 / N70 REST APIs)

`ims_test.compiler.http2_mock` spins up an asynchronous ASGI REST server to mock 5G Service-Based Architecture APIs:
* **N5 (Npcf_PolicyAuthorization):** `POST /npcf-policyauthorization/v1/app-sessions` — accepts session contexts and returns `201 Created` with `appSessionId`.
* **N70 / Nudm (Nudm_SDM):** `GET /nudm-sdm/v2/{supi}/ims-data` — returns 5G subscriber IMS subscription profiles in JSON.

---

### 5.4 SUT Adapters (FreeSWITCH, Kamailio, External SUTs)

`ims_test.runtime.sut_adapters` manages the lifecycle of the SUT:
* **`FreeSwitchAdapter`**: Launches an ephemeral local FreeSWITCH process using `-nonat -conf <dir>` to test `mod_mmtel.so`, `mod_atcf.so`, or `mod_diameter.so` in total isolation.
* **`KamailioAdapter`**: Launches Kamailio with custom `kamailio.cfg` configurations.
* **`ExternalAdapter`**: Attaches to pre-running or remote SUT instances via IP/Port without managing process lifecycles.

---

## 6. AI Configuration & Provider Setup

`IMS_TEST` includes an AI agent layer that can synthesize YAML test cases from plain-English descriptions (`ims-test generate`) and automatically perform 3GPP Root-Cause Analysis (`ims-test rca`) on failed test runs.

### 6.1 AI Architecture & Provider Layer

The AI layer in `ims_test/ai/` uses a provider abstraction (`AIProvider`) that supports cloud APIs, local self-hosted LLMs, and an offline deterministic rule engine:

```text
                           +──────────────────────────────────+
                           |     ims_test.ai.providers        |
                           +──────────────────────────────────+
                                            │
         ┌──────────────────┬───────────────┴───────────────┬──────────────────┐
         ▼                  ▼                               ▼                  ▼
  +──────────────+   +──────────────+                +──────────────+   +──────────────+
  | Google Gemini|   | OpenAI / API |                | Local Ollama |   | Deterministic|
  | (google-genai|   | (GPT-4o/mini)|                | (Llama 3/Qwen|   | Offline Rule |
  |  Gemini 2.0) |   |              |                |  DeepSeek)   |   | Engine (0 API|
  +──────────────+   +──────────────+                +──────────────+   +──────────────+
```

---

### 6.2 Configuring Google Gemini

To use Google Gemini models (Gemini 2.0 Flash / Pro):

1. Install the optional AI dependencies:
   ```bash
   pip install -e ".[ai]"
   ```
2. Set your Google AI API key:
   ```bash
   export GEMINI_API_KEY="AIzaSyYourGeminiApiKeyHere"
   export IMS_AI_PROVIDER="gemini"
   export IMS_AI_MODEL="gemini-2.0-flash"  # Optional, default: gemini-2.0-flash
   ```

---

### 6.3 Configuring OpenAI & Azure OpenAI

To use OpenAI or Azure OpenAI endpoints:

```bash
export OPENAI_API_KEY="sk-YourOpenAiApiKeyHere"
export IMS_AI_PROVIDER="openai"
export IMS_AI_MODEL="gpt-4o"

# For Azure OpenAI or custom base URLs:
# export OPENAI_BASE_URL="https://your-resource.openai.azure.com/v1"
```

---

### 6.4 Configuring Local LLMs (Ollama / LiteLLM)

For complete privacy and offline air-gapped test labs:

1. Start your local Ollama server with a coding/reasoning model:
   ```bash
   ollama run qwen2.5-coder:14b
   ```
2. Point `IMS_TEST` to your local Ollama instance:
   ```bash
   export IMS_AI_PROVIDER="ollama"
   export OLLAMA_BASE_URL="http://localhost:11434"
   export IMS_AI_MODEL="qwen2.5-coder:14b"
   ```

---

### 6.5 Zero-API Key Deterministic Offline Mode

If **no API keys are configured**, `IMS_TEST` automatically falls back to its built-in **Deterministic Offline Engine**:
* `ims-test generate`: Generates a standard, valid 3GPP TS 24.229 test template with complete structure.
* `ims-test rca`: Parses SIP error response codes (e.g. 403 Forbidden, 480 Temporarily Unavailable, 488 Not Acceptable Here, 500 Server Error) and failed regex assertions, generating a structured Markdown RCA report citing 3GPP clauses without making any network calls.

---

### 6.6 Environment Variables & Configuration Matrix

| Variable Name | Default Value | Description |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | None | API Key for Google Gemini API. |
| `OPENAI_API_KEY` | None | API Key for OpenAI API. |
| `IMS_AI_PROVIDER` | `auto` (`gemini` > `openai` > `ollama` > `offline`) | Primary AI provider backend to use. |
| `IMS_AI_MODEL` | Provider default (`gemini-2.0-flash`, `gpt-4o`) | Specific LLM model ID. |
| `OLLAMA_BASE_URL`| `http://localhost:11434` | Endpoint URL for local Ollama service. |
| `IMS_NET_MODE` | `port` | Network isolation mode (`port`, `alias`, `netns`; the last two need root). |
| `IMS_REPORT_DIR` | `./reports` | Base directory for test execution report folders. |

---

## 7. AI Prompt Engineering & Predefined Skills Library

### 7.1 Inbound Prompt Synthesizer & Closed-Loop Validation

When you invoke `ims-test generate "Prompt"`, the synthesizer executes a **closed-loop validation workflow**:

1. **System Prompt Injection:** Injects the full Pydantic v2 DSL grammar, 3GPP protocol rules, and sample templates into the LLM context.
2. **DSL Generation:** The LLM synthesizes a candidate YAML test scenario.
3. **Pydantic Validation Check:** `ims_test.dsl.validator.validate_testcase` parses the generated YAML.
4. **Self-Correction Feedback:** If validation fails (e.g. an undeclared actor or mismatched step destination), the error trace is passed back to the model for automatic correction before saving.

---

### 7.2 How to Write Effective 3GPP Test Prompts

For the best results when generating test scenarios, structure your prompt with three key elements:

1. **Declare the SUT and Scope:** State whether you are testing an isolated module (e.g. FreeSWITCH `MMTEL_AS`) or a composite core.
2. **Cite the 3GPP Standard or Feature:** Mention the feature abbreviation (e.g. CFU, OIP, SRVCC, HOLD).
3. **Specify the Message Flow & Key Headers:** Mention critical interactions (e.g. ISC INVITE, Sh UDR/UDA, History-Info header).

#### Prompt Template Structure:
```text
"Create a [UNIT | SUBSYSTEM | E2E] test for [SUT_NAME].
Standard Ref: [3GPP TS XX.XXX].
Scenario:
- Actor [ACTOR_A] sends [SIP METHOD / DIAMETER CMD] to [DESTINATION] with headers [HEADER_LIST].
- [ACTOR_B] verifies [ASSERTIONS] and replies with [RESPONSE].
- Validate [VERIFICATION_RULE]."
```

---

### 7.3 Predefined Prompt & Skill Catalog

Below is a ready-to-use catalog of predefined prompts for standard 3GPP VoLTE / VoNR test cases:

#### Skill 1: MMTel Communication Diversion (CDIV / CFU)
```bash
ims-test generate "Create an isolated UNIT test for FreeSWITCH MMTEL_AS testing Communication Forwarding Unconditional (CFU) per 3GPP TS 24.604. S-CSCF sends ISC INVITE from Alice to Bob. MMTel queries HSS over Sh with UDR for RepositoryData. HSS answers UDA with forward-to Charlie. MMTel sends diverted INVITE to S-CSCF with History-Info index=1 and Charlie in Request-Line. S-CSCF returns 200 OK." -o scenarios/unit_mmtel/cdiv_cfu.yaml
```

#### Skill 2: Originating Identity Presentation / Restriction (OIP / OIR)
```bash
ims-test generate "Create a UNIT test for MMTel AS Originating Identity Restriction (OIR) per 3GPP TS 24.607. S-CSCF sends ISC INVITE with Privacy: id. MMTel queries Sh for OIR subscription. MMTel strips P-Asserted-Identity or sets From to Anonymous before proxying to terminating leg." -o scenarios/unit_mmtel/oir_privacy.yaml
```

#### Skill 3: Call Hold & Resume with SDP Direction Alteration
```bash
ims-test generate "Create a SUBSYSTEM test for VoLTE Call Hold per 3GPP TS 24.610. Alice and Bob have an established audio session. Alice sends re-INVITE with SDP a=inactive or a=sendonly. Bob answers 200 OK with a=recvonly. Verify RTP audio is paused. Alice then sends re-INVITE with a=sendrecv to resume." -o scenarios/composite_core/call_hold.yaml
```

#### Skill 4: Three-Way Audio Conference (CONF)
```bash
ims-test generate "Create a SUBSYSTEM test for MMTel Conference (CONF) per 3GPP TS 24.605. Alice establishes a call with Bob, then sends an INVITE with URI sip:conference@as.example.com. MMTel AS allocates an MRF media bridge over Mr interface and bridges Charlie into the call." -o scenarios/unit_mmtel/conference_3way.yaml
```

#### Skill 5: ATCF / EATF SRVCC Handover
```bash
ims-test generate "Create a UNIT test for FreeSWITCH mod_atcf Single Radio Voice Call Continuity (SRVCC) per 3GPP TS 24.237. SUT is ATCF. UE registers over Gm (ATCF allocates ATGW RTP anchor and returns STN-SR and ATCF-URI in 200 OK). Later, MSC Server sends I2 INVITE with target STN-SR. ATCF switches media anchor to target MSC." -o scenarios/unit_atcf/srvcc_handover.yaml
```

#### Skill 6: Diameter Cx User Authentication (MAR / MAA)
```bash
ims-test generate "Create a UNIT test for S-CSCF querying HSS over Cx interface per 3GPP TS 29.229. S-CSCF receives REGISTER and sends Multimedia-Auth-Request (MAR) with Auth-Data-Item. HSS returns MAA with Result-Code 2001 and SIP-Auth-Data-Item vector (RAND/AUTN/XRES)." -o scenarios/unit_diameter/cx_auth.yaml
```

#### Skill 7: 5G SBA Policy Authorization (Npcf N5)
```bash
ims-test generate "Create a SUBSYSTEM test for P-CSCF interfacing with 5G PCF over SBA N5 interface per 3GPP TS 29.514. P-CSCF receives VoLTE INVITE with audio SDP and makes an HTTP/2 POST request to /npcf-policyauthorization/v1/app-sessions. PCF Mock returns 201 Created." -o scenarios/composite_core/5g_sba_n5.yaml
```

---

### 7.4 Outbound Root-Cause Analysis (RCA) Diagnostics

When a test fails, run the AI RCA diagnostic engine against the generated report directory:

```bash
ims-test rca reports/TC_UNIT_MMTEL_CDIV_001_20260817_120000/
```

The RCA engine examines:
1. `run_summary.json` (Which step and assertion failed)
2. `engine_sipp.log` / `engine_seagull.log` (Protocol state machine traces)
3. SUT logs (`freeswitch.log` or Kamailio logs)
4. Sliced PCAP frames

It outputs an `ai_diagnostic_report.md` detailing:
* **Failure Symptom:** Exact error code (e.g. `488 Not Acceptable Here`).
* **3GPP Clause Violation:** Reference to the exact section in 3GPP TS 24.229 / TS 24.604.
* **Root-Cause Explanation:** Why the SUT rejected the message (e.g. AMR-WB mode-set mismatch in SDP `fmtp`).
* **Remediation Action:** Exact configuration or C code modifications to fix the issue.

---

## 8. How-To Guides & Practical Recipes

### 8.1 Recipe 1: Isolated Unit Test for MMTel AS (CDIV / CFU over ISC & Sh)

**Goal:** Test that FreeSWITCH `mod_mmtel` correctly diverts incoming calls to a forwarded number when CFU is active in subscriber data, without running a real HSS or S-CSCF.

1. **Create Scenario YAML (`scenarios/unit_mmtel/cdiv_cfu.yaml`):**
   ```yaml
   test_case:
     id: "TC_UNIT_MMTEL_CDIV_001"
     title: "MMTel CFU Unit Test"
     scope: "UNIT"
     standard_ref: "3GPP TS 24.604"
     sut:
       type: "SINGLE_COMPONENT"
       component: "MMTEL_AS"
       host: "127.0.0.1"
       sip_port: 5080
     topology:
       emulated_nodes:
         - name: "S_CSCF_STUB"
           type: "SIP_PROXY"
           ip: "127.0.0.1"
           port: 5060
         - name: "HSS_SH_STUB"
           type: "DIAMETER_SERVER"
           interface: "Sh"
           ip: "127.0.0.1"
           port: 3868
     scenario:
       - step: 1
         actor: "S_CSCF_STUB"
         action: "send request"
         protocol: "SIP"
         type: "INVITE"
         destination: "sut"
         headers:
           From: "<sip:alice@ims.example.com>;tag=1111"
           To: "<sip:bob@ims.example.com>"
           P-Served-User: "<sip:bob@ims.example.com>;sescase=term;regstate=reg"
       - step: 2
         actor: "HSS_SH_STUB"
         action: "receive request"
         protocol: "DIAMETER"
         type: "UDR"
       - step: 3
         actor: "HSS_SH_STUB"
         action: "send response"
         protocol: "DIAMETER"
         type: "UDA"
         avps:
           Result-Code: 2001
           User-Data: "<CommunicationDiversion><ForwardTo>sip:charlie@ims.example.com</ForwardTo></CommunicationDiversion>"
       - step: 4
         actor: "S_CSCF_STUB"
         action: "receive request"
         protocol: "SIP"
         type: "INVITE"
         assertions:
           - header: "Request-Line"
             matches: ".*sip:charlie@ims.example.com.*"
       - step: 5
         actor: "S_CSCF_STUB"
         action: "send response"
         protocol: "SIP"
         type: "200"
     verifications:
       - check: "sip_flow_complete"
         expected_status: "SUCCESS"
   ```

2. **Validate and Run:**
   ```bash
   ims-test validate scenarios/unit_mmtel/cdiv_cfu.yaml
   ims-test run scenarios/unit_mmtel/cdiv_cfu.yaml
   ```

---

### 8.2 Recipe 2: Composite Subsystem Test (Alice Calling Bob via P-CSCF & S-CSCF)

**Goal:** Test a composite core consisting of Kamailio P-CSCF and S-CSCF with emulated UEs Alice and Bob.

1. **Create Scenario YAML (`scenarios/composite_core/volte_basic_call.yaml`):**
   ```yaml
   test_case:
     id: "TC_COMPOSITE_CORE_002"
     title: "VoLTE Session Setup"
     scope: "SUBSYSTEM"
     standard_ref: "3GPP TS 24.229"
     sut:
       type: "COMPOSITE_NODES"
       components:
         - name: "P_CSCF"
           role: "SBC_PROXY"
           ip: "10.200.1.1"
           port: 5060
         - name: "S_CSCF"
           role: "REGISTRAR_ROUTER"
           ip: "10.200.1.2"
           port: 5060
     topology:
       emulated_nodes:
         - name: "UE_ALICE"
           type: "SIP_CLIENT"
           ip: "10.200.1.10"
           port: 5060
         - name: "UE_BOB"
           type: "SIP_CLIENT"
           ip: "10.200.1.20"
           port: 5060
     scenario:
       - step: 1
         actor: "UE_ALICE"
         action: "send request"
         protocol: "SIP"
         type: "INVITE"
         destination: "sut.P_CSCF"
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
   ```

2. **Execute:**
   ```bash
   ims-test run scenarios/composite_core/volte_basic_call.yaml --net-mode=alias
   ```

---

### 8.3 Recipe 3: Audio Media Verification & MOS Quality Check

**Goal:** Replay an AMR-WB audio PCAP during an active call and verify packet loss < 0.5% and estimated MOS >= 4.0.

Add the following step and verification to your scenario:

```yaml
  # In scenario steps (after 200 OK / ACK):
  - step: 6
    actor: "UE_ALICE"
    action: "stream audio"
    protocol: "RTP"
    body:
      sdp_media: "audio"
      codec: "AMR-WB/16000"
      audio_file: "audio_samples/amr_wb_voice.pcap"
      duration_seconds: 5

verifications:
  - check: "rtp_packet_loss"
    threshold_percent: 0.5
  - check: "min_mos_score"
    min_score: 4.0
```

---

### 8.4 Recipe 4: Full End-to-End AI Workflow

Run the complete prompt-to-RCA pipeline in 4 commands:

```bash
# 1. Synthesize YAML test from English prompt
ims-test generate "Test VoLTE call hold with UPDATE and inactive SDP" -o scenarios/hold_test.yaml

# 2. Validate syntax and 3GPP actor boundary
ims-test validate scenarios/hold_test.yaml

# 3. Execute scenario against SUT
ims-test run scenarios/hold_test.yaml --report-dir=reports/

# 4. In case of failure, run AI root-cause analysis
ims-test rca reports/TC_SYNTH_001_*/
```

---

## 9. CLI Command Reference

### 9.1 `ims-test run`

Executes a test scenario YAML against the SUT.

```bash
ims-test run <SCENARIO_PATH> [OPTIONS]
```

#### Options:
* `--sut-mode [sandbox|external]`: Launch ephemeral FreeSWITCH sandbox or connect to external target (Default: `external`).
* `--net-mode [port|alias|netns]`: Network isolation mode (Default: `port`).
* `--report-dir PATH`: Directory where test artifacts (`.pcap`, `call_flow.md`, `rtp_analysis.json`) are saved (Default: `./reports`).
* `--dry-run`: Validates and compiles scenarios without binding network sockets.

---

### 9.2 `ims-test validate`

Validates scenario syntax, Pydantic schema types, and 3GPP actor consistency without executing traffic.

```bash
ims-test validate <SCENARIO_PATH>
```

---

### 9.3 `ims-test generate`

Generates a YAML scenario from natural language using AI.

```bash
ims-test generate "<PROMPT>" [OPTIONS]
```

#### Options:
* `-o, --output PATH`: Output file path to save the generated YAML. If omitted, prints to `stdout`.

---

### 9.4 `ims-test rca`

Runs 3GPP root-cause analysis on an existing test run report directory.

```bash
ims-test rca <REPORT_DIR>
```

---

### 9.5 `ims-test probe`

Probes if a target SUT socket is open and accepting connections.

```bash
ims-test probe <HOST> <PORT>
```

Example:
```bash
ims-test probe 127.0.0.1 5080
# Output: ✓ Socket 127.0.0.1:5080 is reachable.
```

---

## 10. Reports & Diagnostic Artifacts

### 10.1 Report Directory Hierarchy

Every test run creates a dedicated, timestamped folder under `reports/`:

```text
reports/TC_UNIT_MMTEL_CDIV_001_20260817_120000/
├── run_summary.json         # Status (PASS/FAIL), duration, assertion logs
├── trace_capture.pcap       # Test-scoped network traffic capture
├── call_flow.md             # Rendered Mermaid.js sequence diagram
├── rtp_analysis.json        # Audio QoS metrics (Loss, Jitter, MOS score)
├── engine_sipp.log          # Raw SIPp traces and state logs
├── engine_seagull.log       # Raw Seagull logs (if Seagull was used)
└── ai_diagnostic_report.md  # LLM-generated RCA & 3GPP compliance analysis
```

---

### 10.2 Interpreting `call_flow.md` (Mermaid Diagrams)

`call_flow.md` contains an interactive sequence diagram automatically dissected from `trace_capture.pcap`:

```mermaid
sequenceDiagram
    autonumber
    S_CSCF_STUB->>MMTEL_AS: SIP INVITE (From: Alice, To: Bob)
    MMTEL_AS->>HSS_SH_STUB: Diameter UDR (Data-Ref=0)
    HSS_SH_STUB-->>MMTEL_AS: Diameter UDA (Result-Code 2001, CFU->Charlie)
    MMTEL_AS->>S_CSCF_STUB: SIP INVITE (ReqLine: Charlie, History-Info: Bob)
    S_CSCF_STUB-->>MMTEL_AS: 200 OK
```

---

### 10.3 Interpreting `rtp_analysis.json` & `ai_diagnostic_report.md`

#### `rtp_analysis.json`
Contains audio quality calculations evaluated using ITU-T G.107 E-model transmission rating factor \(R\):

```json
{
  "r_factor": 92.8,
  "mos": 4.41,
  "packet_loss_pct": 0.0,
  "jitter_ms": 2.15,
  "codec": "AMR-WB",
  "status": "PASSED"
}
```

#### `ai_diagnostic_report.md`
When a test fails, `ai_diagnostic_report.md` provides clause-level diagnostic reasoning:

```markdown
# AI Diagnostic & 3GPP Root-Cause Analysis (RCA)

**Target SUT:** `MMTEL_AS`  
**Status:** `FAILED`  

## 1. Failure Symptom
- Received SIP `488 Not Acceptable Here` in response to ISC INVITE.

## 2. 3GPP Specification Reference & Cause
- **Clause:** 3GPP TS 24.229 § 6.1 / RFC 3261 § 21.4.26 (488 Not Acceptable Here)
- **Analysis:** The SUT rejected the offered SDP codec payload (`AMR-WB/16000 mode-set=0,2,4,7`).
- **Remediation:** Verify that FreeSWITCH `autoload_configs/amrwb.conf.xml` enables the offered mode-sets, or add `G722` / `PCMA` to the test case SDP body.
```

---

## 11. Troubleshooting & FAQ

### Q1: `dumpcap: Permission denied` during packet capture
**Solution:** Either run with sudo or grant non-root capture privileges:
```bash
sudo usermod -a -G wireshark $USER
sudo chmod +x /usr/bin/dumpcap
```

### Q2: Port binding conflicts when running without root
**Solution:** Use default port multiplexing mode (`--net-mode=port`), which dynamically assigns unique ports above 20000 to each emulated actor.

### Q3: How do I test with live Gemini API keys?
**Solution:** Export `GEMINI_API_KEY`:
```bash
export GEMINI_API_KEY="your-key-here"
ims-test generate "Test VoLTE basic call"
```

### Q4: How do I run tests in offline mode without internet?
**Solution:** `IMS_TEST` runs completely offline by default when no API keys are provided. The built-in PyDiameter server, SIPp compiler, and rule-based RCA engine require zero external connectivity.
