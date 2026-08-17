# IMS_TEST System Architecture, Interconnections & Telemetry Pipeline

**Document Type:** Architectural Specification & Component Interconnection Design  
**Framework:** `IMS_TEST` — Standalone AI-Driven 3GPP IMS/VoLTE/VoNR Emulation & Test Automation Framework  
**Version:** 0.1.0  
**Target Audience:** Core Network Architects, Telecom Protocol Engineers, VoIP/QA Developers, Infrastructure Engineers  
**Relevant Standards:** 3GPP TS 24.229, TS 24.604, TS 24.237, TS 29.229, TS 29.328, TS 29.214, TS 32.299, RFC 6733, RFC 3261, ITU-T G.107.

---

## Table of Contents

- [1. Architectural Overview & Design Philosophy](#1-architectural-overview--design-philosophy)
  - [1.1 Core Design Principles](#11-core-design-principles)
  - [1.2 Global Layered Architecture](#12-global-layered-architecture)
- [2. Subsystems & Component Interconnections](#2-subsystems--component-interconnections)
  - [2.1 Declarative Multi-Scope DSL Layer (`ims_test.dsl`)](#21-declarative-multi-scope-dsl-layer-ims_testdsl)
  - [2.2 Protocol Compiler & Generation Engine (`ims_test.compiler`)](#22-protocol-compiler--generation-engine-ims_testcompiler)
  - [2.3 Network & Topology Virtualization Manager (`ims_test.network`)](#23-network--topology-virtualization-manager-ims_testnetwork)
  - [2.4 Runtime Orchestrator & Process Supervisor (`ims_test.runtime`)](#24-runtime-orchestrator--process-supervisor-ims_testruntime)
  - [2.5 Telemetry & Diagnostic Pipeline (`ims_test.telemetry`)](#25-telemetry--diagnostic-pipeline-ims_testtelemetry)
  - [2.6 AI Agentic Layer (`ims_test.ai`)](#26-ai-agentic-layer-ims_testai)
- [3. Comprehensive Block Diagrams](#3-comprehensive-block-diagrams)
  - [3.1 Global Component Interaction Block Diagram](#31-global-component-interaction-block-diagram)
  - [3.2 Protocol Interface & Network Boundary Topology](#32-protocol-interface--network-boundary-topology)
  - [3.3 SUT Scope Isolation Models (Unit vs Subsystem vs E2E)](#33-sut-scope-isolation-models-unit-vs-subsystem-vs-e2e)
- [4. Test Execution Lifecycle & Sequence Diagrams](#4-test-execution-lifecycle--sequence-diagrams)
  - [4.1 Multi-Phase Execution Pipeline](#41-multi-phase-execution-pipeline)
  - [4.2 Detailed Multi-Process Concurrency Timeline](#42-detailed-multi-process-concurrency-timeline)
  - [4.3 Concurrency Synchronization Barrier Mechanics](#43-concurrency-synchronization-barrier-mechanics)
- [5. Telemetry, Packet Capture & Result Processing Pipeline](#5-telemetry-packet-capture--result-processing-pipeline)
  - [5.1 Live Packet Capture & Test-Scoped Slicing (`dumpcap` / `tshark`)](#51-live-packet-capture--test-scoped-slicing-dumpcap--tshark)
  - [5.2 Packet Dissection & Mermaid Sequence Diagram Reconstruction](#52-packet-dissection--mermaid-sequence-diagram-reconstruction)
  - [5.3 Audio QoS & MOS Evaluator (ITU-T G.107 E-Model)](#53-audio-qos--mos-evaluator-itu-t-g107-e-model)
  - [5.4 Result Artifact Generation & Directory Layout](#54-result-artifact-generation--directory-layout)
- [6. Error Handling, Process Teardown & Recovery Mechanics](#6-error-handling-process-teardown--recovery-mechanics)
  - [6.1 Signal Traps, Process Escalation & Resource Reaping](#61-signal-traps-process-escalation--resource-reaping)
  - [6.2 Network De-provisioning & Port Release](#62-network-de-provisioning--port-release)
  - [6.3 Assertion Failure Capture & Diagnostic Packaging](#63-assertion-failure-capture--diagnostic-packaging)

---

## 1. Architectural Overview & Design Philosophy

### 1.1 Core Design Principles

Traditional 3GPP telecom validation environments require configuring and maintaining massive, monolithic deployments containing dozens of stateful servers (HSS, PCRF, CSCFs, MMTel AS, BGCF, MRF, SGW/PGW). When an error occurs, diagnosing whether the failure originated from a misconfigured Diameter peer, an unexpected SIP Record-Route modification, or SUT application logic is notoriously difficult.

`IMS_TEST` was built from the ground up to solve this with four architectural tenets:

1. **Declarative Boundary Complement (Dynamic SUT Isolation):**  
   The test engineer declares only what is under test (e.g., FreeSWITCH `mod_mmtel` or Kamailio `P_CSCF`). The framework computes the mathematical complement of the target interfaces and automatically synthesizes lightweight, high-performance stubs for every surrounding peer.
2. **Zero-External-Daemon Requirement:**  
   To allow immediate execution in developer environments, lightweight virtual machines, and CI/CD pipelines, `IMS_TEST` includes native, pure-Python asynchronous implementations of core telecom protocols (such as an RFC 6733 Diameter server with 3GPP AVP handling and an HTTP/2 5G SBA mock engine). External tools like `seagull` or live core networks are optional.
3. **Non-Intrusive Network Topology Virtualization:**  
   Instead of forcing heavy container networks or VM orchestrations, `IMS_TEST` provides flexible network virtualization: from rootless dynamic port multiplexing to Linux network namespaces (`ip netns`) and loopback virtual IP aliases (`lo /32`), allowing realistic IP-separated topologies on standard Linux workstations.
4. **Closed-Loop AI Synthesis & 3GPP Diagnostics:**  
   The framework interfaces directly with LLMs (Google Gemini, OpenAI, or local Ollama) for bidirectional intelligence: translating natural language specifications into validated YAML DSL test cases, and automatically dissecting test failure traces and PCAPs to pinpoint specific 3GPP specification clause violations.

---

### 1.2 Global Layered Architecture

The system is structured as six decoupled, unidirectional layers:

```text
+───────────────────────────────────────────────────────────────────────────────────────────────────+
|                                        1. PRESENTATION & CLI                                      |
|   • Rich Terminal UI            • Typer CLI Engine (validate, run, generate, rca, probe)          |
+───────────────────────────────────────────────────────────────────────────────────────────────────+
                                                  │
                                                  ▼
+───────────────────────────────────────────────────────────────────────────────────────────────────+
|                                    2. AI INBOUND / OUTBOUND LAYER                                 |
|   • Inbound NL-to-DSL Synthesizer               • Outbound 3GPP Root-Cause Analysis (RCA)         |
|   • Pydantic Closed-Loop Auto-Correction        • Deterministic Offline Rule Diagnostic Engine    |
+───────────────────────────────────────────────────────────────────────────────────────────────────+
                                                  │
                                                  ▼
+───────────────────────────────────────────────────────────────────────────────────────────────────+
|                               3. DECLARATIVE DSL & VALIDATION ENGINE                              |
|   • Pydantic v2 Models (TestCase, SUT, Topology, Scenario, Assertions, Verifications)            |
|   • Boundary Consistency Resolver & 3GPP Semantic Actor Cross-Referencer                          |
+───────────────────────────────────────────────────────────────────────────────────────────────────+
                                                  │
                                                  ▼
+───────────────────────────────────────────────────────────────────────────────────────────────────+
|                               4. PROTOCOL COMPILERS & STUB GENERATORS                             |
|   • SIPp XML & Dynamic CSV Compiler             • Pure-Python Async Diameter Server (RFC 6733)    |
|   • Seagull XML & 3GPP Dictionary Generator     • 5G SBA HTTP/2 Mock REST Server (N5 / N70)       |
+───────────────────────────────────────────────────────────────────────────────────────────────────+
                                                  │
                                                  ▼
+───────────────────────────────────────────────────────────────────────────────────────────────────+
|                               5. NETWORK & RUNTIME ORCHESTRATION                                  |
|   • Linux Netns / IP Alias / Port Allocator     • Async Subprocess Supervisor                     |
|   • Live Packet Sniffer & Slicer (tshark)       • Multi-Daemon Concurrency Synchronization Barrier |
|   • SUT Adapters (FreeSWITCH sandbox, Kamailio cfg runner, External Target Connector)             |
+───────────────────────────────────────────────────────────────────────────────────────────────────+
                                                  │
                                                  ▼
+───────────────────────────────────────────────────────────────────────────────────────────────────+
|                               6. TELEMETRY, QoS & VISUAL REPORTING                                |
|   • Test-Scoped PCAP Slicer                     • Mermaid Sequence Diagram Ladder Dissector       |
|   • ITU-T G.107 E-Model RTP MOS Evaluator       • Structured JSON Run Summaries                   |
+───────────────────────────────────────────────────────────────────────────────────────────────────+
```

---

## 2. Subsystems & Component Interconnections

### 2.1 Declarative Multi-Scope DSL Layer (`ims_test.dsl`)

The DSL layer serves as the single source of truth for test definitions. It parses, validates, and serializes test scenarios.

```text
  [ YAML Scenario File ]
            │
            ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ ims_test.dsl.loader.load_yaml_scenario                      │
  │ • Validates root mapping integrity                          │
  │ • Normalizes sibling blocks (sut, topology, scenario)       │
  └─────────────────────────────────────────────────────────────┘
            │
            ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ ims_test.dsl.models (Pydantic v2 Schema Validation)         │
  │ • TestCase, SUTConfig, TopologyConfig, ScenarioStep         │
  │ • HeaderAssertion, AVPAssignment, VerificationCheck         │
  └─────────────────────────────────────────────────────────────┘
            │
            ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ ims_test.dsl.validator.validate_testcase                    │
  │ • Verifies step.actor ∈ topology.nodes ∪ sut.components     │
  │ • Verifies step.destination ∈ topology.nodes ∪ sut.components│
  │ • Ensures 1-indexed sequential step execution               │
  │ • Validates SUT interface complement completeness           │
  └─────────────────────────────────────────────────────────────┘
            │
            ▼
     Validated TestCase Object
```

* **Data Output:** A strictly typed `TestCase` instance passed to the compilers and runtime supervisor.
* **Error Behavior:** Raises `DSLValidationError` with clear line items indicating missing actors, undeclared destinations, or malformed schema elements before any sockets or processes are created.

---

### 2.2 Protocol Compiler & Generation Engine (`ims_test.compiler`)

The compiler layer receives the validated `TestCase` and translates abstract steps (`send request`, `receive response`, `stream audio`) into executable protocol machine artifacts:

```text
                                  Validated TestCase Object
                                              │
               ┌──────────────────────────────┼──────────────────────────────┐
               ▼                              ▼                              ▼
  ┌─────────────────────────┐   ┌───────────────────────────┐   ┌───────────────────────────┐
  │ ims_test.compiler.sipp  │   │ ims_test.compiler.py_     │   │ ims_test.compiler.http2_  │
  │                         │   │ diameter                  │   │ mock                      │
  │ • Generates UAC / UAS / │   │                           │   │                           │
  │   Proxy XML scenarios   │   │ • Pure-Python RFC 6733    │   │ • Async aiohttp / ASGI    │
  │ • Injects SIP 3GPP hdrs │   │   Diameter Server         │   │   mock server             │
  │   (P-Asserted-Identity, │   │ • Codec for Sh/Cx/Rx/Ro   │   │ • N5 App Sessions (POST)  │
  │   History-Info, etc.)   │   │ • Automatic CER/CEA &     │   │ • Nudm IMS Subscription   │
  │ • Injects dynamic CSVs  │   │   DWR/DWA Handshaking     │   │   Profile (GET)           │
  │ • Inserts <ereg> tests  │   │ • Scenario step response  │   │ • In-memory session store │
  │ • Injects <exec RTP>    │   │   dispatcher              │   │                           │
  └─────────────────────────┘   └───────────────────────────┘   └───────────────────────────┘
```

1. **`compiler.sipp`:** Inspects each actor of type `SIP_CLIENT` or `SIP_PROXY`. For each actor, it compiles a self-contained XML scenario file (e.g. `reports/UE_ALICE.xml`). Headers are normalized case-insensitively, regex assertions are wrapped in `<ereg>` tags, and media streaming directives are emitted as `<exec play_pcap_audio="..."/>`.
2. **`compiler.py_diameter`:** Provides an in-memory asynchronous TCP/SCTP server instance (`AsyncDiameterServer`). It encodes/decodes 20-byte Diameter headers, handles 4-byte AVP boundary padding, answers capabilities exchange (`CER`/`CEA`) autonomously, and dispatches responses (e.g. `UDA` with User-Data XML) according to the scenario definition.
3. **`compiler.seagull`:** Produces XML command sequences and custom 3GPP Vendor 10415 XML dictionaries for environments using external Seagull engines.
4. **`compiler.http2_mock`:** Launches an asynchronous HTTP/2 mock server (`AsyncHTTP2MockServer`) exposing 5G SBI REST endpoints.

---

### 2.3 Network & Topology Virtualization Manager (`ims_test.network`)

The network manager ensures clean network isolation between nodes:

```text
                            NetworkManager Mode Selection
                                          │
            ┌─────────────────────────────┼─────────────────────────────┐
            ▼                             ▼                             ▼
  ┌───────────────────────┐   ┌───────────────────────┐   ┌───────────────────────────┐
  │ Port Multiplexing     │   │ IP Alias Mode         │   │ Linux Network Namespaces  │
  │ Mode: "port"          │   │ Mode: "alias"         │   │ Mode: "netns"             │
  │ (Default / Rootless)  │   │ (Root / Fast Linux)   │   │ (Strict Isolation)        │
  │                       │   │                       │   │                           │
  │ • Binds 127.0.0.1     │   │ • Adds /32 IP aliases │   │ • Creates ip netns per    │
  │ • Maps actors to      │   │   to 'lo' interface   │   │   actor (netns_ue_a, etc.)│
  │   ports >= 20000      │   │   (10.200.1.10/32,    │   │ • Connects veth pairs to  │
  │ • Zero root privileges│   │    10.200.1.50/32)    │   │   virtual bridge 'ims-br0'│
  │   required            │   │ • Allows standard     │   │ • Full stack network and  │
  │                       │   │   ports (5060, 3868)  │   │   routing table isolation │
  └───────────────────────┘   └───────────────────────┘   └───────────────────────────┘
```

* **Socket Prober (`network.probe`):** Provides `probe_socket(host, port, timeout)` to actively verify that target SUT sockets (SIP UDP/TCP, Diameter TCP/SCTP, HTTP/2) are listening and accepting connections before launching traffic triggers.

---

### 2.4 Runtime Orchestrator & Process Supervisor (`ims_test.runtime`)

Coordinates multi-daemon subprocess lifecycles, guarantees sequential startup, and manages SUT sandboxes:

```text
                               ims_test.runtime.supervisor
                                            │
                     ┌──────────────────────┴──────────────────────┐
                     ▼                                             ▼
  ┌─────────────────────────────────────┐       ┌─────────────────────────────────────┐
  │ ProcessSupervisor                   │       │ SyncBarrier                         │
  │ • Spawns subprocesses with async    │       │ • Concurrency rendezvous barrier    │
  │   pipes for stdout/stderr           │       │ • Ensures server daemons are bound  │
  │ • Enforces test timeout deadlines   │       │   before active clients fire        │
  │ • Escalated teardown:               │       │ • Thread-safe asyncio.Lock & Event  │
  │   SIGTERM -> timeout -> SIGKILL     │       └─────────────────────────────────────┘
  └─────────────────────────────────────┘
                     │
                     ▼
  ┌───────────────────────────────────────────────────────────────────────────────────┐
  │ SUT Adapters (ims_test.runtime.sut_adapters)                                      │
  │ • FreeSwitchAdapter: Spawns ephemeral sandbox with isolated conf/log/db directory │
  │ • KamailioAdapter: Launches isolated Kamailio instance with custom cfg script     │
  │ • ExternalAdapter: Attaches to pre-existing or remote host:port SUT endpoints     │
  └───────────────────────────────────────────────────────────────────────────────────┘
```

---

### 2.5 Telemetry & Diagnostic Pipeline (`ims_test.telemetry`)

Captures network traffic, extracts protocol sequences, computes audio quality, and renders visual diagrams:

```text
  [ Network Traffic on Interface (lo / ims-br0) ]
                        │
                        ▼ (Background dumpcap sniffer with IP/Port capture filter)
  ┌───────────────────────────────────────────────────────────┐
  │ reports/<TEST_ID>/trace_capture.pcap                      │
  └───────────────────────────────────────────────────────────┘
            │                                       │
            ▼                                       ▼
  ┌──────────────────────────────────┐    ┌──────────────────────────────────┐
  │ flow_diagram.generate_mermaid    │    │ audio_metrics.calculate_mos_score│
  │ • Dissects SIP/Diameter frames   │    │ • Analyzes RTP stream jitter &   │
  │ • Maps IP:Port to actor names    │    │   packet loss percentage         │
  │ • Produces Markdown Mermaid ladder│   │ • Calculates ITU-T G.107 R-factor│
  └──────────────────────────────────┘    │ • Derives estimated MOS (1.0-4.5)│
            │                             └──────────────────────────────────┘
            ▼                                       │
  ┌──────────────────────────────────┐              ▼
  │ reports/<TEST_ID>/call_flow.md   │    ┌──────────────────────────────────┐
  └──────────────────────────────────┘    │ reports/<TEST_ID>/rtp_analysis.  │
                                          │ json                             │
                                          └──────────────────────────────────┘
```

---

### 2.6 AI Agentic Layer (`ims_test.ai`)

Interfaces with cloud and local LLMs to enable prompt-driven test authoring and root-cause analysis:

```text
  [ Natural Language Prompt ]                [ Test Failure: Logs + Assertions + PCAP ]
              │                                                  │
              ▼                                                  ▼
  ┌──────────────────────────────┐              ┌──────────────────────────────────┐
  │ ai.synthesizer               │              │ ai.rca_engine                    │
  │ • Injects 3GPP Pydantic      │              │ • Ingests run_summary.json,      │
  │   schema prompt context      │              │   failed regex, & SUT error logs │
  │ • Generates candidate YAML   │              │ • Correlates with 3GPP TS clauses│
  │ • Self-validates with        │              │ • Produces C/config fix advice   │
  │   dsl.validator loop         │              │ • Deterministic offline fallback │
  └──────────────────────────────┘              └──────────────────────────────────┘
              │                                                  │
              ▼                                                  ▼
     Executable YAML Scenario                         ai_diagnostic_report.md
```

---

## 3. Comprehensive Block Diagrams

### 3.1 Global Component Interaction Block Diagram

The following block diagram shows how all internal components interact during a test execution session:

```text
+─────────────────────────────────────────────────────────────────────────────────────────────────────────────────+
|                                                   TYPER CLI                                                     |
|                                        (validate, run, generate, rca)                                           |
+─────────────────────────────────────────────────────────────────────────────────────────────────────────────────+
        │                                 │                                │                           │
        ▼                                 ▼                                ▼                           ▼
+─────────────────+             +──────────────────+             +──────────────────+        +──────────────────+
|   AI Inbound    |             |    DSL Loader    |             |    AI Outbound   |        |  Network Manager |
|   Synthesizer   |             |   & Validator    |             |    RCA Engine    |        | (Port/IP/Netns)  |
+─────────────────+             +──────────────────+             +──────────────────+        +──────────────────+
        │                                 │                                ▲                           │
        ▼                                 ▼                                │                           ▼
 [Generated YAML] ─────────────► [ Validated TestCase ]                    │                   [Allocated Ports /]
                                          │                                │                   [Virtual IP Alias ]
                                          ▼                                │                           │
                               +──────────────────────+                    │                           │
                               |  Protocol Compilers  |                    │                           │
                               | (SIPp, PyDiameter,   |                    │                           │
                               |  Seagull, HTTP/2)    |                    │                           │
                               +──────────────────────+                    │                           │
                                          │                                │                           │
                                          ▼                                │                           │
                               +──────────────────────+                    │                           │
                               |  Report Directory &  |                    │                           │
                               |  Generated Artifacts |                    │                           │
                               +──────────────────────+                    │                           │
                                          │                                │                           │
                                          ▼                                │                           │
+──────────────────────────────────────────────────────────────────────────────────────────────────────────────+  │
|                                    PROCESS SUPERVISOR & RUNTIME ENGINE                                       |  │
|                                                                                                              |  │
|  +────────────────────────────────────────────────────────────────────────────────────────────────────────+  |  │
|  | Concurrency Sync Barrier (Locks & Releases Execution)                                                 |  |  │
|  +────────────────────────────────────────────────────────────────────────────────────────────────────────+  |  │
|      │ (1. Start Capture)        │ (2. Probe/Start SUT)       │ (3. Start Servers)      │ (4. Run Clients)   |  │
|      ▼                           ▼                            ▼                         ▼                    |  │
|  +---------------+       +------------------+         +------------------+      +-----------------+          |  │
|  | dumpcap /     |       | SUT Adapter      |         | Background       |      | SIPp UAC        |          |  │
|  | tshark        |       | (FreeSWITCH /    |         | Servers          |      | Active Trigger  |          |  │
|  | Sniffer       |       |  Kamailio / Ext) |         | (PyDiameter,     |      | Client          |          |  │
|  |               |       |                  |         |  HTTP/2 SBA, UAS)|      |                 |          |  │
|  +---------------+       +------------------+         +------------------+      +-----------------+          |  │
|          │                        │                            │                         │                   |  │
+──────────┼────────────────────────┼────────────────────────────┼─────────────────────────┼───────────────────+  │
           │                        │                            │                         │                      │
           ▼                        ▼                            ▼                         ▼                      │
+──────────────────────────────────────────────────────────────────────────────────────────────────────────────+  │
|                                           NETWORK TRANSPORT LAYER                                            |  │
|                       (Local Port Sockets / Linux Loopback Aliases / Linux Netns veth)                       |◄─┘
+──────────────────────────────────────────────────────────────────────────────────────────────────────────────+
           │
           ▼ (Raw Network Packets)
+──────────────────────────────────────────────────────────────────────────────────────────────────────────────+
|                                              TELEMETRY PIPELINE                                              |
|                                                                                                              |
|   [ trace_capture.pcap ] ──► [ flow_diagram.py ] ──────────► [ call_flow.md (Mermaid Ladder Diagram) ]       |
|                          └──► [ audio_metrics.py ] ────────► [ rtp_analysis.json (ITU-T G.107 MOS) ]         |
|                          └──► [ Ingested by AI RCA ] ──────► [ ai_diagnostic_report.md ]                     |
+──────────────────────────────────────────────────────────────────────────────────────────────────────────────+
```

---

### 3.2 Protocol Interface & Network Boundary Topology

The framework manages multi-protocol boundaries simultaneously:

```text
                              +──────────────────────────────────────+
                              |         EMULATED PEER NODES          |
                              +──────────────────────────────────────+
                                │                  │                │
            SIP / SDP (Gm / Mw) │   Diameter (Sh)  │   HTTP/2 (N5)  │
            UDP/TCP 5060        │   TCP/SCTP 3868  │   TCP 8080     │
                                ▼                  ▼                ▼
+──────────────────────────────────────────────────────────────────────────────────────────────+
|                                    NETWORK ISOLATION BOUNDARY                                |
|   (IP Aliases: 10.200.1.10, 10.200.1.50, 10.200.1.80  OR  Port Mappings: 20000, 20001, 20002) |
+──────────────────────────────────────────────────────────────────────────────────────────────+
                                │                  │                │
                                ▼                  ▼                ▼
+──────────────────────────────────────────────────────────────────────────────────────────────+
|                                   SYSTEM UNDER TEST (SUT)                                    |
|                                                                                              |
|   +──────────────────────────+   +──────────────────────────+   +────────────────────────+   |
|   | FreeSWITCH mod_mmtel     |   | FreeSWITCH mod_atcf      |   | Kamailio P/I/S-CSCF    |   |
|   | • ISC SIP Interface      |   | • Gm Access Proxy        |   | • Gm Access / Mw Core  |   |
|   | • Sh Diameter Client     |   | • Mw Core Routing        |   | • Cx / Rx Diameter     |   |
|   | • Ro Online Charging     |   | • I2 / Mg SRVCC Handover |   | • 5G N5 / N70 SBA APIs |   |
|   +──────────────────────────+   +──────────────────────────+   +────────────────────────+   |
+──────────────────────────────────────────────────────────────────────────────────────────────+
```

---

### 3.3 SUT Scope Isolation Models (Unit vs Subsystem vs E2E)

The framework dynamically configures its topology depending on the declared test scope:

```text
1. SCOPE: UNIT (Isolated FreeSWITCH MMTel AS)
+─────────────────────────────────────────────────────────────────────────+
| [ S-CSCF ISC Stub ] ──── SIP (ISC) ───► [ SUT: FreeSWITCH mod_mmtel ]   |
| [ HSS Sh Stub ]    ◄── Diameter (Sh) ── [ SUT: FreeSWITCH mod_mmtel ]   |
| [ OCS Ro Stub ]    ◄── Diameter (Ro) ── [ SUT: FreeSWITCH mod_mmtel ]   |
| [ MRF Media Stub ] ◄──── SIP (Mr) ───── [ SUT: FreeSWITCH mod_mmtel ]   |
+─────────────────────────────────────────────────────────────────────────+

2. SCOPE: SUBSYSTEM (Combined CSCFs + MMTel AS Platform)
+─────────────────────────────────────────────────────────────────────────+
| [ UE Alice Stub ] ───── SIP (Gm) ────► [ SUT: P-CSCF ]                  |
|                                                │                        |
|                                            SIP (Mw)                     |
|                                                ▼                        |
|                                        [ SUT: S-CSCF ] ─── SIP (ISC) ──►|
|                                                │      [ SUT: MMTel AS ] |
|                                            SIP (Mw) ◄───────────────────|
|                                                │                        |
| [ UE Bob Stub ]   ◄──── SIP (Gm) ────── [ SUT: P-CSCF ]                 |
| [ HSS Cx Stub ]   ◄── Diameter (Cx) ─── [ SUT: S-CSCF ]                 |
| [ PCRF Rx Stub ]  ◄── Diameter (Rx) ─── [ SUT: P-CSCF ]                 |
+─────────────────────────────────────────────────────────────────────────+

3. SCOPE: E2E_CORE (Full IMS Core + 5G SBA)
+─────────────────────────────────────────────────────────────────────────+
| [ UE Calling ]    ───── SIP / RTP ────► [ SUT: FULL 3GPP IMS CORE ]     |
| [ UE Called ]     ◄──── SIP / RTP ───── [ SUT: FULL 3GPP IMS CORE ]     |
| [ 5G PCF Mock ]   ◄── HTTP/2 (N5) ───── [ SUT: FULL 3GPP IMS CORE ]     |
| [ 5G UDM Mock ]   ◄── HTTP/2 (N70) ──── [ SUT: FULL 3GPP IMS CORE ]     |
+─────────────────────────────────────────────────────────────────────────+
```

---

## 4. Test Execution Lifecycle & Sequence Diagrams

### 4.1 Multi-Phase Execution Pipeline

Every test run undergoes six discrete execution phases:

```text
Phase 1: Validation & Compiling
  ├── Load YAML & validate Pydantic schemas
  ├── Cross-reference actor and destination matrices
  ├── Allocate network interfaces & port bindings
  └── Compile SIPp XML state machines and Diameter AVP dictionaries

Phase 2: Network & SUT Health Probe
  ├── Start packet sniffer (dumpcap) with test IP/port BPF filter
  └── Probe SUT socket reachability (SIP OPTIONS / TCP Connect)

Phase 3: Background Server Initialization
  ├── Launch Async Diameter Server (PyDiameter / Seagull)
  ├── Launch 5G SBA HTTP/2 Mock Server
  └── Launch SIP UAS / Proxy Listener Stubs

Phase 4: Synchronization Barrier & Trigger
  ├── Barrier verifies all server listening sockets are OPEN
  └── Barrier releases -> Launch SIP UAC Active Trigger Client(s)

Phase 5: Real-Time Traffic & Scenario Execution
  ├── SIP/Diameter messages exchanged across SUT boundaries
  ├── Step-level assertions evaluated (<ereg> headers, AVP matches)
  └── Scenario completes or timeout deadline is reached

Phase 6: Teardown, Telemetry & Analysis
  ├── Stop packet capture & terminate helper daemons gracefully
  ├── De-provision network IP aliases / ports
  ├── Dissect trace_capture.pcap -> generate call_flow.md (Mermaid)
  ├── Parse RTP streams -> calculate ITU-T G.107 MOS (rtp_analysis.json)
  └── (On Failure) Trigger AI Outbound RCA Diagnostic Engine
```

---

### 4.2 Detailed Multi-Process Concurrency Timeline

The following sequence diagram illustrates the exact process and network interactions across time:

```mermaid
sequenceDiagram
    autonumber
    participant CLI as CLI / Test Runner
    participant NetMgr as Network Manager
    participant Comp as Compilers
    participant Sniffer as Packet Sniffer (dumpcap)
    participant Super as Process Supervisor
    participant Barrier as Sync Barrier
    participant PyDiam as PyDiameter Server
    participant SUT as System Under Test (SUT)
    participant SIPp_UAS as SIPp UAS (Receiver)
    participant SIPp_UAC as SIPp UAC (Initiator)
    participant Telem as Telemetry Engine

    CLI->>NetMgr: allocate_ports(actors)
    NetMgr-->>CLI: Port Map {UE_A: 20000, S_CSCF: 20001, HSS: 20002}
    
    CLI->>Comp: compile_sipp_scenarios() & compile_diameter()
    Comp-->>CLI: XML and AVP Artifacts written to reports/

    CLI->>Sniffer: Start dumpcap -i lo -f "port 20000 or port 20001 or port 20002"
    Sniffer-->>CLI: Sniffer running in background

    CLI->>Super: Probe SUT Readiness (probe_socket)
    Super->>SUT: TCP / SIP probe
    SUT-->>Super: Reachable (OK)

    CLI->>PyDiam: Start AsyncDiameterServer(port=20002)
    PyDiam-->>Barrier: Socket Listening
    
    CLI->>SIPp_UAS: Spawn SIPp UAS Listener (port=20001)
    SIPp_UAS-->>Barrier: Socket Listening

    Note over Barrier: All background servers ready.<br/>Release Synchronization Barrier.
    Barrier-->>CLI: Barrier Released

    CLI->>SIPp_UAC: Spawn SIPp UAC (port=20000)
    
    Note over SIPp_UAC,SUT: Live Protocol Exchange Phase
    SIPp_UAC->>SUT: SIP INVITE (From: Alice, To: Bob)
    SUT->>PyDiam: Diameter UDR (Data-Reference: 0)
    PyDiam-->>SUT: Diameter UDA (Result-Code: 2001, CFU->Charlie)
    SUT->>SIPp_UAS: SIP INVITE (ReqLine: Charlie, History-Info: Bob)
    SIPp_UAS-->>SUT: 200 OK
    SUT-->>SIPp_UAC: 200 OK
    SIPp_UAC->>SUT: ACK
    
    SIPp_UAC-->>Super: UAC Exited (Code 0 - SUCCESS)
    
    CLI->>Sniffer: Stop dumpcap (SIGTERM)
    CLI->>PyDiam: Stop Diameter Server
    CLI->>SIPp_UAS: Stop UAS Listener
    CLI->>NetMgr: cleanup()
    
    CLI->>Telem: Process trace_capture.pcap
    Telem->>Telem: Generate call_flow.md (Mermaid ladder)
    Telem->>Telem: Calculate RTP Jitter, Loss & MOS (rtp_analysis.json)
    Telem-->>CLI: Summary (PASS)
```

---

### 4.3 Concurrency Synchronization Barrier Mechanics

In asynchronous distributed testing, race conditions occur if a SIP UAC client attempts to send an `INVITE` before the terminating UAS receiver or Diameter mock server has bound its socket.

`IMS_TEST` eliminates race conditions through the `SyncBarrier` in `ims_test/runtime/barrier.py`:

```python
class SyncBarrier:
    def __init__(self, expected_count: int):
        self.expected_count = expected_count
        self._event = asyncio.Event()
        self._current_count = 0
        self._lock = asyncio.Lock()

    async def wait(self):
        async with self._lock:
            self._current_count += 1
            if self._current_count >= self.expected_count:
                self._event.set()
        await self._event.wait()
```

1. The supervisor initializes `SyncBarrier(expected_count=N)` where `N` is the total number of background servers (Diameter server, HTTP/2 SBA mock, SIP UAS listeners).
2. Each server daemon binds its listening socket, enters its accept loop, and calls `await barrier.wait()`.
3. When the final background server confirms socket readiness, `self._event.set()` unlocks all waiting coroutines simultaneously.
4. The supervisor proceeds to trigger active UAC initiators with guaranteed zero connection refused errors.

---

## 5. Telemetry, Packet Capture & Result Processing Pipeline

### 5.1 Live Packet Capture & Test-Scoped Slicing (`dumpcap` / `tshark`)

Rather than capturing all system network traffic, `ims_test.telemetry.capture` dynamically constructs a Berkeley Packet Filter (BPF) matching only the IP addresses and port numbers declared in the scenario:

$$\text{BPF Filter} = \bigvee_{i} \left( \text{host } IP_i \text{ and port } Port_i \right)$$

* **Command Executed:**
  ```bash
  dumpcap -i lo -w reports/TC_001/trace_capture.pcap -f "port 20000 or port 20001 or port 20002" -q
  ```
* **Performance Benefit:** Zero CPU overhead on non-test traffic; generates pristine, noise-free PCAPs isolated strictly to the test run.

---

### 5.2 Packet Dissection & Mermaid Sequence Diagram Reconstruction

`ims_test.telemetry.flow_diagram` inspects the resulting `trace_capture.pcap` using `tshark -T json` and reconstructs the complete signaling ladder diagram:

1. **Tuple-to-Actor Mapping:** Matches source/destination IP:port pairs back to declared scenario actor names (e.g. `10.200.1.10:5060` $\to$ `UE_ALICE`, `10.200.1.100:5080` $\to$ `MMTEL_AS`).
2. **Protocol Dissection:** Extracts SIP methods, response codes, CSeq, Call-IDs, and Diameter command names (UDR, UDA, AAR, AAA) along with Result-Codes.
3. **Syntax Rendering:** Formats transactions into an interactive Markdown Mermaid sequence diagram saved to `reports/<TEST_ID>/call_flow.md`.

---

### 5.3 Audio QoS & MOS Evaluator (ITU-T G.107 E-Model)

When a test includes RTP audio streaming (`action: "stream audio"`), `ims_test.telemetry.audio_metrics` parses the captured RTP packets (`tshark -z rtp,streams -q -r trace_capture.pcap`) and computes voice quality using the ITU-T G.107 E-Model:

$$\text{Transmission Rating Factor: } R = R_0 - I_s - I_d - I_{e\text{-eff}} + A$$

Where:
* $R_0 = 93.2$ (Basic signal-to-noise ratio)
* $I_d = 0.024 \cdot Jitter + 0.11 \cdot (Jitter - 177.3) \cdot H(Jitter - 177.3)$ (Delay & jitter impairment)
* $I_{e\text{-eff}} = 95.0 \cdot \frac{P_{loss}}{P_{loss} + 10.0}$ (Equipment & packet loss impairment for standard speech codecs)
* $A = 0.0$ (Advantage factor)

The Mean Opinion Score ($\text{MOS}$, scale 1.0 to 4.5) is computed as:

$$\text{MOS} = 1 + 0.035 R + R(R - 60)(100 - R) \cdot 7 \times 10^{-6}$$

The computed metrics are validated against scenario thresholds (`rtp_packet_loss`, `max_jitter_ms`, `min_mos_score`) and saved to `rtp_analysis.json`.

---

### 5.4 Result Artifact Generation & Directory Layout

Every test run outputs a self-contained, auditable diagnostic directory:

```text
reports/TC_UNIT_MMTEL_CDIV_001_20260817_120000/
├── run_summary.json         # Status (PASS/FAIL), duration, step logs, assertion traces
├── trace_capture.pcap       # Noise-free PCAP of all SIP, Diameter & RTP packets
├── call_flow.md             # Rendered Mermaid.js sequence diagram
├── rtp_analysis.json        # Audio QoS metrics (Packet loss %, Jitter ms, R-Factor, MOS)
├── engine_sipp.log          # Raw SIPp stdout/stderr and state transition logs
├── engine_seagull.log       # Raw Seagull logs (if external engine was used)
└── ai_diagnostic_report.md  # 3GPP clause compliance & AI Root-Cause Analysis
```

---

## 6. Error Handling, Process Teardown & Recovery Mechanics

### 6.1 Signal Traps, Process Escalation & Resource Reaping

To prevent orphaned daemons (`freeswitch`, `sipp`, `dumpcap`, or Python servers) from hanging in the background upon unexpected test interruptions:

1. **Signal Trapping:** The runtime supervisor registers signal handlers for `SIGINT` (Ctrl+C), `SIGTERM`, and unhandled Python exceptions.
2. **Escalated Process Teardown:**
   ```text
   Send SIGTERM to all child PIDs
                 │
                 ▼
   Wait up to 1.0 second for graceful exit
                 │
        ┌────────┴────────┐
        ▼                 ▼
   (Exited)        (Still Running)
        │                 │
        ▼                 ▼
     [ Done ]      Send SIGKILL & await proc.wait()
   ```
3. **Zombie Reaper:** Process handles are cleaned from the active process registry `ProcessSupervisor.processes.clear()`.

---

### 6.2 Network De-provisioning & Port Release

Upon scenario termination (success or failure), the `NetworkManager.cleanup()` routine is invoked via Python `finally:` blocks:
* **Port Mode:** Clears allocated port registries and closes open probe sockets.
* **Alias Mode:** Removes temporary `/32` IP addresses added to the loopback interface (`ip addr del ... dev lo`).
* **Netns Mode:** Deletes virtual network namespaces (`ip netns del ...`) and tears down virtual bridge interfaces (`ip link del ims-br0`).

---

### 6.3 Assertion Failure Capture & Diagnostic Packaging

When an assertion fails (e.g. `488 Not Acceptable Here` received instead of `200 OK` or missing `History-Info` header):
1. The step failure is recorded with expected regex vs. actual string in `run_summary.json`.
2. The packet capture is immediately flushed and preserved.
3. The supervisor collects recent SUT log files (`freeswitch.log` / `kamailio.log`).
4. The payload is handed to `ims_test.ai.rca_engine` to generate `ai_diagnostic_report.md` with 3GPP remediation advice.
