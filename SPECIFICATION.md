# Technical Specification: Standalone IMS Test Automation Module (`ims_test`)

**Project Name:** `IMS_TEST` — Standalone 3GPP IMS/VoLTE/VoNR Emulation & Test Automation Framework  
**Document Type:** Architecture, Module Design & Implementation Specification  
**Language / Stack:** Python 3.11+ (Asyncio, Pydantic v2, Typer, Rich)  
**Target Under Test (SUT):** Flexible / Composable — Isolated Unit (`mod_mmtel`, `mod_atcf`, `mod_diameter`, Kamailio P/I/S-CSCF) to Composite Subsystems and Full E2E IMS Core  
**Status:** Approved Technical Design  

---

## 1. Executive Summary & Goals

The `IMS_TEST` module is a standalone, developer-friendly, and AI-native test automation framework engineered for telecom voice and core networks. Based on the architecture defined in `IMS_Automation_Framework_Spec.md`, `IMS_TEST` enables engineers and autonomous AI agents to validate single telecom components in strict isolation as well as composite multi-node IMS topologies.

### Core Objectives
1. **Dynamic SUT Boundary Isolation:** Automatically determine which boundary nodes to emulate based on declared SUT components (e.g., when testing `mod_mmtel` alone, the framework auto-emulates S-CSCF ISC SIP proxy, HSS Sh Diameter server, and MRF media endpoints).
2. **Multi-Protocol Emulation:** Native scenario compilation for:
   * **SIP / SDP / RTP:** Auto-compiled SIPp XML state machines and dynamic CSV injection.
   * **Diameter (Cx, Dx, Sh, Rx, Ro, Rf):** 3GPP Vendor 10415 Seagull XML/dictionaries with fallback to a pure-Python async Diameter server.
   * **5G SBA (HTTP/2):** Built-in async mock servers for N5 (`Npcf_PolicyAuthorization`) and N70/Nudm (`Nudm_SDM`).
3. **Multi-Scope Declarative DSL:** Strict Pydantic v2 YAML schema defining test metadata, SUT definitions, emulated topologies, ordered scenario steps, and protocol-level assertions.
4. **Non-Intrusive Network Isolation:** Dual-mode network provisioning supporting Linux network namespaces (`ip netns`), loopback virtual IPs (`lo` aliases), and unprivileged port multiplexing.
5. **Rich Telemetry & Visual Reporting:** Test-scoped PCAP capture, automated Mermaid sequence diagram generator, RTP audio QoS / MOS evaluation (ITU-T G.107 E-model), and structured JSON metrics.
6. **Integrated AI Agent Loop:** Inbound Natural Language-to-DSL synthesis with closed-loop schema validation, alongside outbound 3GPP Root-Cause Analysis (RCA) from PCAP and SUT error traces.

---

## 2. Directory Structure & Package Layout

The project resides in `IMS_TEST/` with the following clean architecture:

```text
IMS_TEST/
├── pyproject.toml                  # Package dependencies & build configuration
├── README.md                       # Setup, CLI usage & architecture overview
├── SPECIFICATION.md                # This comprehensive technical specification
├── ims_test/                       # Core Python Package
│   ├── __init__.py                 # Version & public API exports
│   ├── cli.py                      # Typer CLI application (`ims-test`)
│   ├── dsl/                        # Module A: Declarative Multi-Scope DSL
│   │   ├── __init__.py
│   │   ├── models.py               # Pydantic v2 models (TestCase, SUT, Topology, Steps, Assertions)
│   │   ├── validator.py            # 3GPP semantic checks & boundary completeness rules
│   │   └── loader.py               # YAML parser with schema export & serialization
│   ├── compiler/                   # Module B: Scenario Compilers & Protocol Stubs
│   │   ├── __init__.py
│   │   ├── sipp.py                 # SIPp XML UAC/UAS/Proxy generator & CSV builder
│   │   ├── seagull.py              # Seagull XML scenario & 3GPP Diameter dictionary compiler
│   │   ├── py_diameter.py          # Built-in pure-Python async Diameter server (zero-dep fallback)
│   │   └── http2_mock.py           # 5G SBA REST/HTTP2 mock server (N5 / N70)
│   ├── network/                    # Module C1: Network & Topology Isolation
│   │   ├── __init__.py
│   │   ├── manager.py              # IP Alias, Linux netns & port allocation coordinator
│   │   └── probe.py                # SUT socket health checks (SIP, Diameter, HTTP/2)
│   ├── runtime/                    # Module C2: Process Supervisor & Orchestration
│   │   ├── __init__.py
│   │   ├── supervisor.py           # Async multi-daemon manager (SIPp, Seagull, SUT lifecycle)
│   │   ├── barrier.py              # Synchronization barrier for deterministic inter-daemon startup
│   │   └── sut_adapters/           # SUT process adapters (FreeSWITCH sandbox, Kamailio, External IP)
│   │       ├── __init__.py
│   │       ├── base.py
│   │       ├── freeswitch.py
│   │       ├── kamailio.py
│   │       └── external.py
│   ├── telemetry/                  # Module D: Post-Processing & Diagnostics
│   │   ├── __init__.py
│   │   ├── capture.py              # tshark/dumpcap packet sniffer & test-scoped PCAP slicer
│   │   ├── flow_diagram.py         # PCAP packet dissector to Mermaid.js sequence diagram generator
│   │   └── audio_metrics.py        # RTP stream QoS analysis (jitter, loss, MOS score)
│   ├── ai/                         # Module E: AI Agent Integration Layer
│   │   ├── __init__.py
│   │   ├── synthesizer.py          # Inbound: NL -> validated YAML DSL generator
│   │   ├── rca_engine.py           # Outbound: Logs + Assertions + PCAP -> 3GPP RCA diagnostics
│   │   └── providers.py            # Gemini, OpenAI, Ollama client interfaces & offline rule fallback
│   └── templates/                  # Base XML dictionaries & SIP headers
│       ├── diameter/               # 3GPP TS 29.214 (Rx), TS 29.229 (Cx), TS 29.328 (Sh), TS 32.299 (Ro)
│       └── sipp/                   # Base UAC, UAS, and ISC Proxy XML templates
├── scenarios/                      # Pre-built DSL test suites
│   ├── unit_mmtel/                 # MMTel AS tests (CDIV, OIP/OIR, TIP/TIR, CONF, MWI)
│   ├── unit_atcf/                  # ATCF / EATF SRVCC handover & registration tests
│   ├── unit_diameter/              # Diameter Cx/Sh/Rx interface tests
│   └── composite_core/             # Full VoLTE/VoNR composite core scenarios
└── tests/                          # Framework unit & integration test suite
```

---

## 3. Declarative Multi-Scope DSL (Module A)

The DSL allows defining tests from single isolated modules up to full E2E core networks.

### 3.1 Pydantic Model Schema (`ims_test/dsl/models.py`)

```python
from enum import Enum
from typing import List, Dict, Optional, Union, Any
from pydantic import BaseModel, Field, IPvAnyAddress

class TestScope(str, Enum):
    UNIT = "UNIT"
    SUBSYSTEM = "SUBSYSTEM"
    E2E_CORE = "E2E_CORE"

class SUTType(str, Enum):
    SINGLE_COMPONENT = "SINGLE_COMPONENT"
    COMPOSITE_NODES = "COMPOSITE_NODES"

class ActorType(str, Enum):
    SIP_CLIENT = "SIP_CLIENT"
    SIP_PROXY = "SIP_PROXY"
    DIAMETER_SERVER = "DIAMETER_SERVER"
    HTTP2_SBA_SERVER = "HTTP2_SBA_SERVER"

class ProtocolType(str, Enum):
    SIP = "SIP"
    DIAMETER = "DIAMETER"
    HTTP2 = "HTTP2"
    RTP = "RTP"

class ActionType(str, Enum):
    SEND_REQUEST = "send request"
    RECEIVE_REQUEST = "receive request"
    SEND_RESPONSE = "send response"
    RECEIVE_RESPONSE = "receive response"
    STREAM_AUDIO = "stream audio"
    WAIT_CONDITION = "wait condition"

class HeaderAssertion(BaseModel):
    header: Optional[str] = None
    matches: Optional[str] = None
    equals: Optional[str] = None
    exists: Optional[bool] = None

class AVPAssignment(BaseModel):
    avp: str
    expected: Optional[Union[str, int]] = None
    matches: Optional[str] = None

class ScenarioStep(BaseModel):
    step: int
    actor: str
    action: ActionType
    protocol: ProtocolType
    type: str # SIP Method / Status Code, Diameter Command, HTTP Method
    destination: Optional[str] = None
    headers: Optional[Dict[str, str]] = None
    avps: Optional[Dict[str, Any]] = None
    body: Optional[Dict[str, Any]] = None
    assertions: Optional[List[Union[HeaderAssertion, AVPAssignment]]] = None
    timeout_ms: Optional[int] = 5000

class SUTComponent(BaseModel):
    name: str
    role: Optional[str] = None
    ip: str
    port: int
    diameter_port: Optional[int] = None
    http_port: Optional[int] = None

class SUTConfig(BaseModel):
    type: SUTType
    component: Optional[str] = None
    host: Optional[str] = None
    sip_port: Optional[int] = None
    diameter_port: Optional[int] = None
    components: Optional[List[SUTComponent]] = None

class EmulatedNode(BaseModel):
    name: str
    type: ActorType
    interface: Optional[str] = None # e.g., Sh, Cx, Rx, Gm, Mw, ISC
    ip: str
    port: int
    identity: Optional[str] = None

class TopologyConfig(BaseModel):
    emulated_nodes: List[EmulatedNode]

class VerificationCheck(BaseModel):
    check: str # sip_flow_complete, rtp_packet_loss, max_jitter_ms, min_mos_score
    expected_status: Optional[str] = None
    threshold_percent: Optional[float] = None
    threshold_ms: Optional[float] = None
    min_score: Optional[float] = None

class TestCase(BaseModel):
    id: str
    title: str
    scope: TestScope
    standard_ref: Optional[str] = None
    timeout_seconds: int = 30
    sut: SUTConfig
    topology: TopologyConfig
    scenario: List[ScenarioStep]
    verifications: List[VerificationCheck] = Field(default_factory=list)
```

### 3.2 Semantic Boundary Validation (`ims_test/dsl/validator.py`)
1. **Actor Boundary Resolution:** Verifies that every step `actor` exists in `topology.emulated_nodes` or `sut`.
2. **Interface Complement Check:**
   * If SUT is `MMTEL_AS`, topology must provide an ISC SIP proxy/S-CSCF emulator and an Sh Diameter server.
   * If SUT is `P_CSCF`, topology must provide UEs (Gm), S-CSCF (Mw), and PCRF (Rx).
   * If SUT is `ATCF`, topology must provide UE (Gm), P-CSCF/S-CSCF (Mw), and MSC/MGW (I2/Mg).
3. **Sequential Step Consistency:** Validates that `send request` is paired with appropriate `receive request` or `send response` targets, preventing hanging wait conditions.

---

## 4. Compilers & Protocol Stubs (Module B)

### 4.1 SIPp Compiler (`ims_test/compiler/sipp.py`)
* Converts DSL scenario steps into SIPp XML scenarios:
  * **UAC (User Agent Client):** Sends INVITE/REGISTER/UPDATE/BYE, receives 100/180/200, sends ACK/PRACK.
  * **UAS (User Agent Server):** Listens for incoming calls, sends provisional 180 Ringing with SDP, answers 200 OK.
  * **3GPP ISC Proxy / S-CSCF Stub:** Receives INVITE on ISC port, evaluates routing headers (`History-Info`, `Route`, `P-Served-User`), and forward-proxies to terminating leg.
* **Header & Regex Injection:** Automatically injects standard SIP headers (`Via`, `From`, `To`, `Call-ID`, `CSeq`, `Contact`, `Max-Forwards`) and extracts assertion targets using SIPp `<ereg search_in="hdr" .../>`.
* **Dynamic CSV Generation:** Injects CSV files for subscriber credentials (`[field0]`, `[field1]`).
* **Media Injection:** Embeds `<exec play_pcap_audio="..."/>` tags for RTP audio streaming.

### 4.2 Seagull Diameter Compiler & Dictionaries (`ims_test/compiler/seagull.py`)
* Compiles Seagull XML scenario files and XML dictionaries for 3GPP Vendor 10415:
  * **Cx / Dx (3GPP TS 29.229):** UAR/UAA, MAR/MAA, SAR/SAA, LIR/LIA.
  * **Sh (3GPP TS 29.328):** UDR/UDA, PUR/PUA, SNR/SNA, PNR/PNA with XML user data injection (e.g. CDIV rules, MMTel service profile).
  * **Rx (3GPP TS 29.214):** AAR/AAA, STR/STA for PCRF/PCF QoS session establishment.
  * **Ro / Rf (3GPP TS 32.299):** CCR/CCA for online credit control charging.

### 4.3 Pure-Python Async Diameter Server (`ims_test/compiler/py_diameter.py`)
* A zero-dependency, pure-Python `asyncio` TCP/SCTP server implementation.
* Parses Diameter Base Protocol (RFC 6733) & 3GPP AVPs natively.
* Dispatches incoming requests based on the DSL scenario:
  * Receives `UDR` -> validates `Data-Reference` AVP -> replies `UDA` with Result-Code 2001 and configured XML payload.
  * Receives `AAR` -> validates `Auth-Application-Id` (16777236) -> replies `AAA` (Result-Code 2001).
* Serves as an immediate fallback when the `seagull` binary is not installed on the system.

### 4.4 5G SBA HTTP/2 Mock Server (`ims_test/compiler/http2_mock.py`)
* Asynchronous `aiohttp` / `hypercorn` server mocking 5G Core SBI REST endpoints:
  * `POST /npcf-policyauthorization/v1/app-sessions` (N5 Policy Auth).
  * `GET /nudm-sdm/v2/{supi}/ims-data` (Nudm IMS subscription).

---

## 5. Network Isolation & Runtime Supervisor (Module C)

### 5.1 Network Manager (`ims_test/network/manager.py`)
* **IP Alias Mode (Default / Root):** Adds virtual IP aliases to `lo` (e.g. `10.200.1.10/32`, `10.200.1.100/32`), allowing all nodes to bind standard 3GPP ports (5060, 3868) on separate IP endpoints without container overhead.
* **Linux Network Namespace Mode (`netns`):** Creates dedicated namespaces (`netns_ue_a`, `netns_scscf`, `netns_sut`) connected via virtual Ethernet pairs to a Linux bridge (`ims-br0`).
* **Unprivileged Local Mode:** Allocates distinct localhost ports (`127.0.0.1:5060`, `127.0.0.1:5070`, etc.) when running without root privileges.
* **Guaranteed Cleanup:** Automatic teardown on exit using Python context managers and signal handlers.

### 5.2 Process Supervisor & Barrier (`ims_test/runtime/supervisor.py` & `barrier.py`)
* **Execution Sequence:**
  1. Allocate network interfaces / virtual IPs.
  2. Start packet sniffer (`tshark` / `dumpcap`) in background.
  3. Start or probe SUT instance (FreeSWITCH / Kamailio).
  4. Launch helper servers (Seagull / PyDiameter, HTTP/2 SBA server) -> wait for socket listen state.
  5. Launch SIP UAS / Proxy listener stubs (SIPp) -> wait for SIP port ready.
  6. Release Barrier -> Launch SIP UAC trigger stubs (SIPp).
  7. Monitor all subprocesses asynchronously; enforce scenario timeouts.
  8. Terminate helper daemons, stop capture, and trigger post-processing.

### 5.3 SUT Process Adapters (`ims_test/runtime/sut_adapters/`)
* **`FreeSwitchAdapter`**: Generates ephemeral configuration directories (`conf/`, `log/`, `db/`) and launches `freeswitch -nonat -conf <dir>` to test `mod_mmtel`, `mod_atcf`, and `mod_diameter`.
* **`KamailioAdapter`**: Spawns isolated Kamailio instances with dedicated `.cfg` scripts.
* **`ExternalAdapter`**: Connects directly to external or pre-running SUT nodes.

---

## 6. Telemetry, Metrics & Reporting (Module D)

### 6.1 Packet Sniffing & Slicing (`ims_test/telemetry/capture.py`)
* Captures traffic via `dumpcap` / `tshark` filtered exclusively by scenario IP/port tuples.
* Writes clean, noise-free `trace_capture.pcap` into `reports/<TEST_ID>_<TIMESTAMP>/`.

### 6.2 Mermaid Sequence Diagram Generator (`ims_test/telemetry/flow_diagram.py`)
* Dissects SIP and Diameter packets from `trace_capture.pcap` using `tshark -T json`.
* Maps IP:port tuples to scenario actor names (`UE_Alice`, `P-CSCF`, `MMTel_AS`, `HSS`).
* Extracts SIP methods, responses, CSeq, P-Asserted-Identity, History-Info, and Diameter commands with Result-Codes.
* Generates `call_flow.md` rendering an interactive sequence diagram.

### 6.3 RTP Audio QoS & MOS Evaluator (`ims_test/telemetry/audio_metrics.py`)
* Parses RTP streams (`tshark -z rtp,streams -q -r trace_capture.pcap`).
* Calculates:
  * **Packet Loss Percentage (%)**
  * **Max and Mean Jitter (ms)**
  * **Codec Format (AMR, AMR-WB 16kHz, EVS, G.711)**
  * **Estimated Mean Opinion Score (MOS 1.0 – 5.0)** based on ITU-T G.107 E-model transmission rating factor \(R\):
    \[
    R = R_0 - I_s - I_d - I_{e,eff} + A
    \]
    \[
    \text{MOS} = 1 + 0.035 R + R(R - 60)(100 - R) \cdot 7 \times 10^{-6}
    \]
* Writes `rtp_analysis.json` and evaluates DSL thresholds.

---

## 7. AI Agent Layer (Module E)

### 7.1 Inbound NL-to-DSL Synthesizer (`ims_test/ai/synthesizer.py`)
* Takes natural language descriptions (e.g. *"Test VoLTE call forwarding on busy from Alice to Bob with CFU over ISC and Sh"*).
* Generates valid YAML DSL complying with `TestCase` Pydantic models.
* **Closed-Loop Schema Validation:** Runs `dsl.validator` on generated YAML; feeds validation exceptions back into the model prompt to auto-correct syntax errors prior to finalizing.

### 7.2 Outbound 3GPP Root-Cause Analysis (`ims_test/ai/rca_engine.py`)
* On test failure, analyzes:
  * `run_summary.json` (failed assertions)
  * `engine_sipp.log` / `engine_seagull.log`
  * SUT process logs (`freeswitch.log`)
  * Dissected PCAP ladder diagram
* Outputs `ai_diagnostic_report.md` detailing:
  1. Executive Summary & Failure Point
  2. 3GPP Specification Reference & Expected Behavior
  3. Root-Cause Analysis
  4. Concrete Remediation Steps for SUT config or C source code.
* **Offline Deterministic Fallback:** Parses SIP status codes (e.g. 403 Forbidden, 488 Not Acceptable, 500 Server Error) and failed regex patterns using built-in telecom diagnostic rules without requiring external API calls.

---

## 8. CLI Command Specification (`ims_test/cli.py`)

The Typer CLI provides standard commands:

* `ims-test run <scenario.yaml> [--sut-mode=sandbox|external] [--net-mode=alias|netns|port] [--report-dir=DIR]`: Executes test scenarios and prints real-time Rich terminal UI.
* `ims-test validate <scenario.yaml>`: Validates DSL syntax and 3GPP actor completeness without execution.
* `ims-test generate "<Natural Language Prompt>" [--output=FILE]`: Generates a YAML test case using the AI inbound synthesizer.
* `ims-test rca <report_directory>`: Runs AI / deterministic root-cause analysis on an existing test run artifact directory.
* `ims-test probe <host> <port> [--proto=sip|diameter|http]`: Probes target SUT endpoint health.

---

## 9. Phased Implementation Roadmap

| Phase | Core Deliverables | Verification Milestone |
| :--- | :--- | :--- |
| **Phase 1: DSL Engine & SIPp Compiler** | • Pydantic DSL models & loader (`dsl/`)<br>• SIPp UAC/UAS/Proxy XML & CSV compiler (`compiler/sipp.py`)<br>• Network Manager with loopback IP aliases (`network/manager.py`)<br>• Typer CLI `ims-test validate` & `ims-test run` | Successfully execute SIP UAC-to-UAS loopback test via CLI. |
| **Phase 2: Protocol Stubs & Runtime Orchestration** | • Seagull Diameter compiler & 3GPP dictionaries (`compiler/seagull.py`)<br>• Built-in Python Async Diameter Server fallback (`compiler/py_diameter.py`)<br>• Process Supervisor & Sync Barrier (`runtime/`)<br>• FreeSWITCH SUT Sandbox Adapter (`runtime/sut_adapters/freeswitch.py`) | Execute isolated unit test for `mod_mmtel` over ISC & Sh Diameter stub. |
| **Phase 3: Telemetry, PCAP & Visual Flow Diagrams** | • `tshark` live capture & slicer (`telemetry/capture.py`)<br>• Mermaid sequence diagram generator (`telemetry/flow_diagram.py`)<br>• RTP QoS & MOS evaluator (`telemetry/audio_metrics.py`) | Every test produces `trace_capture.pcap`, `call_flow.md`, and `rtp_analysis.json`. |
| **Phase 4: AI Layer & Pre-built Test Suites** | • Inbound Prompt-to-DSL Synthesizer (`ai/synthesizer.py`)<br>• Outbound 3GPP RCA Engine (`ai/rca_engine.py`)<br>• Complete pre-built test suites for `mod_mmtel`, `mod_atcf`, and composite core | End-to-end prompt-to-test execution with automated RCA on failure. |
