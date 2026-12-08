# IMS_TEST Server Installation, Deployment & Multi-SUT Practical Cookbook

**Document Type:** Practical Deployment Guide & Multi-SUT Recipe Book  
**Framework:** `IMS_TEST` — Standalone AI-Driven 3GPP IMS/VoLTE/VoNR Emulation & Test Automation Framework  
**Version:** 0.1.0  
**Target Audience:** DevOps / SRE Engineers, Telecom Test Engineers, Linux Sysadmins, FreeSWITCH & Kamailio Core Developers  
**Tested Operating Systems:** Ubuntu 22.04/24.04 LTS, Debian 12, Rocky Linux 9, RHEL 9  
**Standards Implemented:** 3GPP TS 24.229, TS 24.604 (CDIV/CFU), TS 24.607 (OIR), TS 24.237 (ATCF/SRVCC), TS 29.328 (Sh), TS 29.229 (Cx), ITU-T G.107 (E-Model MOS).

---

## Table of Contents

- [1. Server Preparation & System Prerequisites](#1-server-preparation--system-prerequisites)
  - [1.1 Hardware & OS Requirements](#11-hardware--os-requirements)
  - [1.2 Package Installation by Linux Distribution](#12-package-installation-by-linux-distribution)
  - [1.3 Non-Root Permissions & Linux Capabilities](#13-non-root-permissions--linux-capabilities)
  - [1.4 Kernel Tuning for High-Concurrency Testing](#14-kernel-tuning-for-high-concurrency-testing)
- [2. Framework Installation & Environment Configuration](#2-framework-installation--environment-configuration)
  - [2.1 Dedicated Service Account Setup](#21-dedicated-service-account-setup)
  - [2.2 Git Clone & Python 3.11+ Virtual Environment](#22-git-clone--python-311-virtual-environment)
  - [2.3 Package Installation (Editable / AI Enabled)](#23-package-installation-editable--ai-enabled)
  - [2.4 Global Environment Configuration (`/etc/ims_test/env`)](#24-global-environment-configuration-etcims_testenv)
  - [2.5 Verifying the Installation](#25-verifying-the-installation)
- [3. Server-Level Network Isolation Modes](#3-server-level-network-isolation-modes)
  - [3.1 Mode 1: Rootless Port Multiplexing (`--net-mode=port`)](#31-mode-1-rootless-port-multiplexing---net-modeport)
  - [3.2 Mode 2: Multi-IP Loopback Aliasing (`--net-mode=alias`)](#32-mode-2-multi-ip-loopback-aliasing---net-modealias)
  - [3.3 Mode 3: Linux Network Namespaces (`--net-mode=netns`)](#33-mode-3-linux-network-namespaces---net-modenetns)
  - [3.4 Firewall Rules (UFW / Firewalld)](#34-firewall-rules-ufw--firewalld)
- [4. Practical Step-by-Step Recipes for Different SUTs](#4-practical-step-by-step-recipes-for-different-suts)
  - [4.1 SUT Target 1: FreeSWITCH MMTel Application Server (`mod_mmtel`)](#41-sut-target-1-freeswitch-mmtel-application-server-mod_mmtel)
    - [4.1.1 Architecture & Interface Mapping](#411-architecture--interface-mapping)
    - [4.1.2 FreeSWITCH Configuration Blueprint](#412-freeswitch-configuration-blueprint)
    - [4.1.3 Scenario Definition: Communication Forwarding Unconditional (CFU)](#413-scenario-definition-communication-forwarding-unconditional-cfu)
    - [4.1.4 Executing the Test & Console Walkthrough](#414-executing-the-test--console-walkthrough)
    - [4.1.5 Scenario Definition: Originating Identity Restriction (OIR / Privacy)](#415-scenario-definition-originating-identity-restriction-oir--privacy)
  - [4.2 SUT Target 2: FreeSWITCH ATCF / EATF Node (`mod_atcf`)](#42-sut-target-2-freeswitch-atcf--eatf-node-mod_atcf)
    - [4.2.1 Architecture & Interface Mapping](#421-architecture--interface-mapping)
    - [4.2.2 Scenario Definition: SRVCC Handover Session Transfer](#422-scenario-definition-srvcc-handover-session-transfer)
    - [4.2.3 Execution & Verification](#423-execution--verification)
  - [4.3 SUT Target 3: Kamailio CSCF Subsystem (P-CSCF + S-CSCF)](#43-sut-target-3-kamailio-cscf-subsystem-p-cscf--s-cscf)
    - [4.3.1 Architecture & Interface Mapping](#431-architecture--interface-mapping)
    - [4.3.2 Scenario Definition: VoLTE Session with Audio MOS Quality Check](#432-scenario-definition-volte-session-with-audio-mos-quality-check)
    - [4.3.3 Execution & QoS Analysis](#433-execution--qos-analysis)
  - [4.4 SUT Target 4: Remote / Bare-Metal External Live IMS Core](#44-sut-target-4-remote--bare-metal-external-live-ims-core)
    - [4.4.1 Remote Attaching & Network Mapping](#441-remote-attaching--network-mapping)
    - [4.4.2 Blackbox Verification Recipe](#442-blackbox-verification-recipe)
- [5. Automated Headless & CI/CD Pipeline Integration](#5-automated-headless--cicd-pipeline-integration)
  - [5.1 GitHub Actions Workflow Blueprint](#51-github-actions-workflow-blueprint)
  - [5.2 GitLab CI / Jenkins Server Pipeline Script](#52-gitlab-ci--jenkins-server-pipeline-script)
- [6. Post-Execution Telemetry Inspection & Server Troubleshooting](#6-post-execution-telemetry-inspection--server-troubleshooting)
  - [6.1 Inspecting Server PCAPs with TShark](#61-inspecting-server-pcaps-with-tshark)
  - [6.2 Reviewing Generated Sequence Diagrams (`call_flow.md`)](#62-reviewing-generated-sequence-diagrams-call_flowmd)
  - [6.3 Audio Quality & MOS Validation (`rtp_analysis.json`)](#63-audio-quality--mos-validation-rtp_analysisjson)
  - [6.4 Common Server Issues & Quick Resolution](#64-common-server-issues--quick-resolution)

---

## 1. Server Preparation & System Prerequisites

### 1.1 Hardware & OS Requirements

| Resource | Minimum Requirement | Recommended (CI/CD / Multi-SUT Server) |
| :--- | :--- | :--- |
| **CPU** | 2 Cores (x86_64 / ARM64) | 4 to 8 Cores |
| **RAM** | 4 GB | 16 GB |
| **Disk** | 20 GB SSD | 100 GB NVMe (for PCAP & report retention) |
| **OS** | Ubuntu 22.04 LTS, Debian 12 | Ubuntu 24.04 LTS or Rocky Linux 9 |
| **Kernel** | Linux Kernel >= 5.15 | Linux Kernel >= 6.1 (with netns & veth support) |

---

### 1.2 Package Installation by Linux Distribution

#### For Ubuntu 22.04 / 24.04 LTS & Debian 12:
```bash
# 1. Update system repositories
sudo apt-get update && sudo apt-get upgrade -y

# 2. Install Python 3.11+, Git, build essentials, and networking utilities
sudo apt-get install -y \
    python3 python3-pip python3-venv python3-dev \
    git curl wget build-essential iproute2 net-tools

# 3. Install SIPp protocol generator
sudo apt-get install -y sipp

# 4. Install TShark & Dumpcap for test-scoped packet capture
sudo apt-get install -y tshark dumpcap libcap2-bin
```

#### For Rocky Linux 9 / RHEL 9:
```bash
# 1. Enable EPEL and CodeReady repositories
sudo dnf install -y epel-release
sudo dnf config-manager --set-enabled crb

# 2. Install Python 3.11+, development tools, and networking utilities
sudo dnf install -y \
    python3.11 python3.11-pip python3.11-devel \
    git gcc gcc-c++ make iproute net-tools wireshark-cli

# 3. Install or compile SIPp
sudo dnf install -y sipp || {
    # If not in repository, build from source:
    sudo dnf install -y cmake ncurses-devel libpcap-devel openssl-devel
    git clone https://github.com/SIPp/sipp.git /tmp/sipp
    cd /tmp/sipp && cmake . -DUSE_SSL=1 -DUSE_PCAP=1 && make -j$(nproc) && sudo make install
}
```

---

### 1.3 Non-Root Permissions & Linux Capabilities

Running test suites as `root` is a major security risk. `IMS_TEST` is engineered to execute safely under a standard unprivileged user account. To enable non-root packet captures and optional network namespace manipulations:

```bash
# 1. Allow dumpcap execution by users in the 'wireshark' group
sudo groupadd -f wireshark
sudo usermod -a -G wireshark $USER
sudo chgrp wireshark /usr/bin/dumpcap
sudo chmod 750 /usr/bin/dumpcap

# 2. Grant packet capture capabilities to dumpcap
sudo setcap cap_net_raw,cap_net_admin+eip /usr/bin/dumpcap

# 3. Verify capabilities
getcap /usr/bin/dumpcap
# Output: /usr/bin/dumpcap cap_net_admin,cap_net_raw=eip
```

---

### 1.4 Kernel Tuning for High-Concurrency Testing

Add the following socket and networking parameters to `/etc/sysctl.d/99-ims-test.conf`:

```ini
# Allow fast port recycling for ephemeral SIP/Diameter connections
net.ipv4.tcp_tw_reuse = 1
net.ipv4.ip_local_port_range = 10240 65535

# Increase socket buffer sizes for heavy RTP media streams
net.core.rmem_max = 16777216
net.core.wmem_max = 16777216
net.core.netdev_max_backlog = 10000

# Enable IP forwarding if using network namespaces (netns mode)
net.ipv4.ip_forward = 1
```

Apply immediately:
```bash
sudo sysctl --system
```

---

## 2. Framework Installation & Environment Configuration

### 2.1 Dedicated Service Account Setup

For standalone server deployments or automated runners, create a dedicated system user:

```bash
sudo useradd -m -s /bin/bash -G wireshark imstest
sudo su - imstest
```

---

### 2.2 Git Clone & Python 3.11+ Virtual Environment

```bash
# Clone the repository
git clone https://github.com/your-org/mod_IMS.git /home/imstest/mod_IMS
cd /home/imstest/mod_IMS/IMS_TEST

# Create isolated virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Upgrade packaging tools
pip install --upgrade pip setuptools wheel
```

---

### 2.3 Package Installation (Editable / AI Enabled)

Install `IMS_TEST` with all protocol compilers, runtime supervisors, and optional AI agent modules:

```bash
# Install core + development + AI dependencies
pip install -e ".[dev,ai]"
```

---

### 2.4 Global Environment Configuration (`/etc/ims_test/env`)

Create a system-wide or user-level environment configuration file:

```bash
# Create configuration directory
sudo mkdir -p /etc/ims_test
sudo tee /etc/ims_test/env << 'EOF'
# ==============================================================================
# IMS_TEST SERVER ENVIRONMENT CONFIGURATION
# ==============================================================================

# Default Network Isolation Mode (port | alias | netns)
IMS_NET_MODE=port

# Base Report Artifacts Output Directory
IMS_REPORT_DIR=/var/log/ims_test/reports

# AI Provider Configuration (auto | gemini | openai | ollama | offline)
IMS_AI_PROVIDER=auto

# AI API Keys (Optional - leaving empty falls back to deterministic offline engine)
# GEMINI_API_KEY="AIzaSyYourGeminiApiKey"
# OPENAI_API_KEY="sk-YourOpenAiApiKey"

# Local LLM Endpoint (Optional - for private Ollama server)
# OLLAMA_BASE_URL="http://127.0.0.1:11434"
# IMS_AI_MODEL="qwen2.5-coder:14b"
EOF

# Link configuration to user environment
echo "set -a && source /etc/ims_test/env && set +a" >> ~/.bashrc
source ~/.bashrc
```

Ensure report directories exist with proper write permissions:
```bash
sudo mkdir -p /var/log/ims_test/reports
sudo chown -R imstest:imstest /var/log/ims_test
```

---

### 2.5 Verifying the Installation

Validate that all CLI binaries, Python modules, and external utilities are functioning:

```bash
# Check CLI version
ims-test --version
# Output: ims-test version: 0.1.0

# Verify SIPp binary availability
sipp -v | head -n 2

# Verify TShark & Dumpcap
dumpcap -v | head -n 1

# Run the complete test suite to verify system integrity (67/67 tests passing)
pytest -v
```

---

## 3. Server-Level Network Isolation Modes

`IMS_TEST` supports three distinct networking modes configured via the `--net-mode` flag or `IMS_NET_MODE` environment variable.

```text
+───────────────────────────────────────────────────────────────────────────────────────────+
|                               NETWORK ISOLATION SELECTION                                 |
+───────────────────────────────────────────────────────────────────────────────────────────+
| 1. PORT MODE (Default)     | 2. ALIAS MODE (Fast Linux)  | 3. NETNS MODE (Strict VM-like) |
| • Rootless (Non-root user) | • Root / sudo required      | • Root / sudo required         |
| • Single IP: 127.0.0.1     | • Adds 10.200.1.x/32 to 'lo'| • Isolated network namespaces  |
| • Dynamic Ports >= 20000   | • Standard ports (5060,3868)| • Dedicated veth pairs & bridge|
+───────────────────────────────────────────────────────────────────────────────────────────+
```

---

### 3.1 Mode 1: Rootless Port Multiplexing (`--net-mode=port`)

* **Best for:** CI/CD runners, Docker containers, unprivileged developer servers.
* **Mechanism:** All emulated actors bind to `127.0.0.1` using dynamically allocated ports above 20000:
  * `UE_ALICE`: `127.0.0.1:20000`
  * `S_CSCF_STUB`: `127.0.0.1:20001`
  * `HSS_SH_STUB`: `127.0.0.1:20002`
* **Execution:**
  ```bash
  ims-test run scenarios/unit_mmtel/cdiv_cfu.yaml --net-mode=port
  ```

---

### 3.2 Mode 2: Multi-IP Loopback Aliasing (`--net-mode=alias`)

* **Best for:** Dedicated bare-metal or VM test servers where actors must use standard 3GPP ports (`5060`, `5080`, `3868`).
* **Mechanism:** Every emulated node keeps the `ip`/`port` declared in the scenario's `topology.emulated_nodes` (SIPp clients bind it with `-i`). Any declared IP the host cannot already bind is added to `lo` as a `/32` before the peers start and removed at teardown (only the aliases that run added; `127.0.0.0/8` needs none). Two nodes declaring the same `ip:port` abort the run before `lo` is touched. Example topology:
  * `UE_ALICE` → `ip: "10.200.1.10"`, `port: 5060`
  * `HSS_SH_STUB` → `ip: "10.200.1.50"`, `port: 3868`
  * The SUT side is unchanged: point its peer config (e.g. freeDiameter `ConnectPeer`) at these IPs yourself.
* **Execution:**
  ```bash
  sudo .venv/bin/ims-test run scenarios/unit_mmtel/cdiv_cfu.yaml --net-mode=alias
  ```

---

### 3.3 Mode 3: Linux Network Namespaces (`--net-mode=netns`)

* **Best for:** Deep packet inspection, routing isolation, and testing overlapping IP pools.
* **Mechanism:** Every SIPp actor whose declared `ip` is not loopback gets its own namespace (`ims-<actor>`, e.g. `ims-s-cscf-stub`) with that IP on a `veth` pair attached to bridge `ims-br0`. The bridge holds a gateway on `.254` of each actor's `/24` (e.g. `10.200.1.254`) and is the actor's default route. Namespaced actors dial the SUT at that gateway, which an nftables rule (table `ims_test`) DNATs to `127.0.0.1` with `route_localnet` enabled on the bridge, so a SUT bound to loopback works unchanged. Packet capture listens on `lo` and `ims-br0`. Teardown deletes the namespaces, the nft table and the bridge.
* **Limits:**
  * Nodes on `127.x` stay in the host namespace. Loopback is per-namespace, and a SUT that dials peers at `127.0.0.1` can only find them there.
  * The in-process Diameter/HTTP2 stubs must stay on loopback (the run aborts otherwise). IPv4 only, and `.254` is reserved.
  * A non-loopback SUT host isn't reachable from a namespace; the host sets up no forwarding/masquerade.
  * A run that crashed may leave state behind. Remove only what IMS_TEST created: `for n in $(ip netns list | awk '/^ims-/{print $1}'); do sudo ip netns del "$n"; done; sudo nft delete table ip ims_test; sudo ip link del ims-br0`.
* **Execution:**
  ```bash
  sudo .venv/bin/ims-test run scenarios/unit_mmtel/cdiv_cfu_alias.yaml --net-mode=netns
  ```

---

### 3.4 Firewall Rules (UFW / Firewalld)

If your Linux server has an active firewall, allow traffic across the loopback and test subnet:

#### UFW (Ubuntu/Debian):
```bash
# Allow all loopback and local test network traffic
sudo ufw allow in on lo
sudo ufw allow in from 10.200.0.0/16
sudo ufw reload
```

#### Firewalld (RHEL / Rocky Linux):
```bash
sudo firewall-cmd --permanent --zone=trusted --add-interface=lo
sudo firewall-cmd --permanent --zone=trusted --add-source=10.200.0.0/16
sudo firewall-cmd --reload
```

---

## 4. Practical Step-by-Step Recipes for Different SUTs

---

### 4.1 SUT Target 1: FreeSWITCH MMTel Application Server (`mod_mmtel`)

#### 4.1.1 Architecture & Interface Mapping

In this topology, FreeSWITCH acts as a pure 3GPP MMTel Application Server (`mod_mmtel`). `IMS_TEST` isolates FreeSWITCH by generating:
* An **S-CSCF ISC Proxy Stub** sending SIP `INVITE` with `Route: <sip:mmtel@10.200.1.100:5080;lr;mode=orig>` and `P-Served-User`.
* An **HSS Sh Diameter Server Stub** answering `UDR`/`UDA` with subscriber XML diversion rules.

```text
+───────────────────────────────────────────────────────────────────────────────────────────+
|                                    ISOLATED UNIT TEST                                     |
|                                                                                           |
|  +─────────────────────────+                         +─────────────────────────────────+  |
|  |     S_CSCF_STUB         | ──── ISC SIP INVITE ───►|  SYSTEM UNDER TEST (SUT)        |  |
|  |    (Emulated SIPp)      | ◄─── Diverted INVITE ───|  FreeSWITCH mod_mmtel           |  |
|  +─────────────────────────+                         |  (Listening on port 5080)       |  |
|                                                      +─────────────────────────────────+  |
|  +─────────────────────────+                                          │                   |
|  |     HSS_SH_STUB         | ◄─── Diameter Sh UDR (Data-Ref=0) ───────┤                   |
|  | (PyDiameter Port 3868)  | ──── Diameter Sh UDA (CFU->Charlie) ────┘                   |
|  +─────────────────────────+                                                              |
+───────────────────────────────────────────────────────────────────────────────────────────+
```

---

#### 4.1.2 FreeSWITCH Configuration Blueprint

Ensure FreeSWITCH is loaded with `mod_sofia` and `mod_mmtel`. In your FreeSWITCH configuration:

`autoload_configs/modules.conf.xml`:
```xml
<configuration name="modules.conf" description="Modules">
  <modules>
    <load module="mod_sofia"/>
    <load module="mod_mmtel"/>
    <load module="mod_diameter"/>
  </modules>
</configuration>
```

`autoload_configs/mmtel.conf.xml`:
```xml
<configuration name="mmtel.conf" description="MMTel Application Server">
  <settings>
    <param name="hss-diameter-host" value="10.200.1.50"/>
    <param name="hss-diameter-port" value="3868"/>
    <param name="origin-realm" value="ims.example.com"/>
    <param name="destination-realm" value="ims.example.com"/>
    <param name="enable-cdiv" value="true"/>
    <param name="enable-oir" value="true"/>
  </settings>
</configuration>
```

---

#### 4.1.3 Scenario Definition: Communication Forwarding Unconditional (CFU)

Save this scenario as `scenarios/unit_mmtel/cdiv_cfu.yaml`:

```yaml
test_case:
  id: "TC_UNIT_MMTEL_CDIV_001"
  title: "MMTel AS Communication Diversion (CDIV / CFU) over ISC & Sh"
  scope: "UNIT"
  standard_ref: "3GPP TS 24.604 § 4.5.2.4 / TS 29.328 § 6.1.1"
  timeout_seconds: 20

sut:
  type: "SINGLE_COMPONENT"
  component: "MMTEL_AS"
  host: "10.200.1.100"
  sip_port: 5080
  diameter_port: 3868

topology:
  emulated_nodes:
    - name: "S_CSCF_STUB"
      type: "SIP_PROXY"
      ip: "10.200.1.10"
      port: 5060
      identity: "sip:scscf.ims.example.com"

    - name: "HSS_SH_STUB"
      type: "DIAMETER_SERVER"
      interface: "Sh"
      ip: "10.200.1.50"
      port: 3868

scenario:
  # 1. S-CSCF forwards incoming session to MMTel AS via ISC
  - step: 1
    actor: "S_CSCF_STUB"
    action: "send request"
    protocol: "SIP"
    type: "INVITE"
    destination: "sut"
    headers:
      Route: "<sip:mmtel@10.200.1.100:5080;lr;mode=orig>"
      From: "<sip:alice@ims.example.com>;tag=99981"
      To: "<sip:bob@ims.example.com>"
      P-Asserted-Identity: "<sip:alice@ims.example.com>"
      P-Served-User: "<sip:bob@ims.example.com>;sescase=term;regstate=reg"
      Content-Type: "application/sdp"
    body:
      sdp_media: "audio"
      codec: "AMR-WB/16000"

  # 2. MMTel AS queries HSS over Sh for Bob's diversion profile
  - step: 2
    actor: "HSS_SH_STUB"
    action: "receive request"
    protocol: "DIAMETER"
    type: "UDR"
    assertions:
      - avp: "Data-Reference"
        expected: 0  # RepositoryData

  # 3. HSS returns UDA with CFU active forwarding to Charlie
  - step: 3
    actor: "HSS_SH_STUB"
    action: "send response"
    protocol: "DIAMETER"
    type: "UDA"
    avps:
      Result-Code: 2001  # DIAMETER_SUCCESS
      User-Data: "<CommunicationDiversion><NoReplyTimer>0</NoReplyTimer><ForwardTo>sip:charlie@ims.example.com</ForwardTo></CommunicationDiversion>"

  # 4. MMTel AS forwards diverted INVITE back to S-CSCF with History-Info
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

  # 5. S-CSCF returns 200 OK
  - step: 5
    actor: "S_CSCF_STUB"
    action: "send response"
    protocol: "SIP"
    type: "200"

verifications:
  - check: "sip_flow_complete"
    expected_status: "SUCCESS"
```

---

#### 4.1.4 Executing the Test & Console Walkthrough

1. **Step 1: Check SUT Reachability**
   ```bash
   ims-test probe 10.200.1.100 5080
   # Output: ✓ Socket 10.200.1.100:5080 is reachable.
   ```

2. **Step 2: Execute the Test Scenario**
   ```bash
   ims-test run scenarios/unit_mmtel/cdiv_cfu.yaml --report-dir=/var/log/ims_test/reports
   ```

3. **Step 3: Console Output Walkthrough**
   ```text
   ╭────────────────────────────────────────────────────────────────────────────╮
   │ IMS_TEST Automation Runner v0.1.0                                          │
   │ Scenario: TC_UNIT_MMTEL_CDIV_001                                           │
   │ Scope: UNIT | Standard: 3GPP TS 24.604 § 4.5.2.4                           │
   ╰────────────────────────────────────────────────────────────────────────────╯
   [1/6] 📋 Loading & validating scenario DSL...                      [  OK  ]
   [2/6] 🌐 Allocating network interfaces (port mode)...               [  OK  ]
   [3/6] 🛠️  Compiling SIPp XML & Diameter AVP state machines...       [  OK  ]
   [4/6] 📡 Starting packet sniffer (dumpcap -> trace_capture.pcap)... [  OK  ]
   [5/6] 🚀 Launching background daemons & Synchronization Barrier...  [  OK  ]
         • PyDiameter Server listening on 127.0.0.1:20002
         • SIPp S_CSCF UAS listening on 127.0.0.1:20001
         • Sync Barrier released.
   [6/6] ⚡ Triggering Active Traffic (SIPp UAC)...                    [  OK  ]
         • Step 1: S_CSCF_STUB -> SUT INVITE                         [  PASS ]
         • Step 2: SUT -> HSS_SH_STUB Diameter UDR                   [  PASS ]
         • Step 3: HSS_SH_STUB -> SUT Diameter UDA                   [  PASS ]
         • Step 4: SUT -> S_CSCF_STUB Diverted INVITE (History-Info) [  PASS ]
         • Step 5: S_CSCF_STUB -> SUT 200 OK                         [  PASS ]

   ══════════════════════════════════════════════════════════════════════════════
   VERIFICATION RESULT: PASSED (5/5 Steps, 0 Failures)
   Duration: 1.84s | Packet Capture: /var/log/ims_test/reports/TC_001/trace.pcap
   Call Flow Diagram: /var/log/ims_test/reports/TC_001/call_flow.md
   ══════════════════════════════════════════════════════════════════════════════
   ```

---

#### 4.1.5 Scenario Definition: Originating Identity Restriction (OIR / Privacy)

Save as `scenarios/unit_mmtel/oir_privacy.yaml`:

```yaml
test_case:
  id: "TC_UNIT_MMTEL_OIR_002"
  title: "MMTel AS Originating Identity Restriction (OIR) Privacy Test"
  scope: "UNIT"
  standard_ref: "3GPP TS 24.607 § 4.5.2.1"
  timeout_seconds: 15

sut:
  type: "SINGLE_COMPONENT"
  component: "MMTEL_AS"
  host: "10.200.1.100"
  sip_port: 5080

topology:
  emulated_nodes:
    - name: "S_CSCF_STUB"
      type: "SIP_PROXY"
      ip: "10.200.1.10"
      port: 5060

scenario:
  - step: 1
    actor: "S_CSCF_STUB"
    action: "send request"
    protocol: "SIP"
    type: "INVITE"
    destination: "sut"
    headers:
      From: "<sip:alice@ims.example.com>;tag=1829"
      To: "<sip:bob@ims.example.com>"
      P-Asserted-Identity: "<sip:alice@ims.example.com>"
      Privacy: "id;header"
      P-Served-User: "<sip:alice@ims.example.com>;sescase=orig;regstate=reg"

  - step: 2
    actor: "S_CSCF_STUB"
    action: "receive request"
    protocol: "SIP"
    type: "INVITE"
    assertions:
      - header: "From"
        matches: ".*Anonymous.*|.*anonymous.*"
      - header: "Privacy"
        matches: ".*id.*"

  - step: 3
    actor: "S_CSCF_STUB"
    action: "send response"
    protocol: "SIP"
    type: "200"

verifications:
  - check: "sip_flow_complete"
    expected_status: "SUCCESS"
```

Execute with:
```bash
ims-test run scenarios/unit_mmtel/oir_privacy.yaml
```

---

### 4.2 SUT Target 2: FreeSWITCH ATCF / EATF Node (`mod_atcf`)

#### 4.2.1 Architecture & Interface Mapping

In SRVCC (Single Radio Voice Call Continuity, 3GPP TS 24.237), FreeSWITCH `mod_atcf` acts as the Access Transfer Control Function:
* **Gm Interface:** UE registers and establishes an active VoLTE call. ATCF inserts its Session Transfer Number (`STN-SR`) and anchors the RTP media in the ATGW.
* **I2 Interface:** When LTE signal drops, the 3G/2G MSC Server initiates an `INVITE` to the target `STN-SR`. ATCF transfers the active call leg without dropping audio.

```text
+───────────────────────────────────────────────────────────────────────────────────────────+
|                              ATCF SRVCC SESSION TRANSFER                                  |
|                                                                                           |
|  [ UE_ALICE (SIPp) ] ─── 1. Gm VoLTE Call ───► [ SUT: FreeSWITCH mod_atcf (ATGW Anchor) ] |
|                                                              │                            |
|                                                   2. Forward to Remote Leg                |
|                                                              ▼                            |
|                                                    [ S_CSCF_STUB (SIPp) ]                 |
|                                                              ▲                            |
|  [ MSC_SERVER_STUB ] ─── 3. I2 Handover (STN-SR) ────────────┘                            |
+───────────────────────────────────────────────────────────────────────────────────────────+
```

---

#### 4.2.2 Scenario Definition: SRVCC Handover Session Transfer

Save as `scenarios/unit_atcf/srvcc_handover.yaml`:

```yaml
test_case:
  id: "TC_UNIT_ATCF_SRVCC_001"
  title: "ATCF SRVCC Handover Session Transfer"
  scope: "UNIT"
  standard_ref: "3GPP TS 24.237 § 6.3.3"
  timeout_seconds: 25

sut:
  type: "SINGLE_COMPONENT"
  component: "ATCF"
  host: "10.200.1.100"
  sip_port: 5060

topology:
  emulated_nodes:
    - name: "UE_ALICE"
      type: "SIP_CLIENT"
      ip: "10.200.1.10"
      port: 5060
      identity: "sip:alice@ims.example.com"

    - name: "S_CSCF_STUB"
      type: "SIP_PROXY"
      ip: "10.200.1.20"
      port: 5060

    - name: "MSC_SERVER_STUB"
      type: "SIP_CLIENT"
      ip: "10.200.1.30"
      port: 5060

scenario:
  # 1. Alice establishes call through ATCF
  - step: 1
    actor: "UE_ALICE"
    action: "send request"
    protocol: "SIP"
    type: "INVITE"
    destination: "sut"
    headers:
      To: "<sip:bob@ims.example.com>"
      From: "<sip:alice@ims.example.com>;tag=11223"
      Content-Type: "application/sdp"
    body:
      sdp_media: "audio"
      codec: "AMR-WB/16000"

  # 2. ATCF forwards INVITE to Core S-CSCF with ATCF management headers
  - step: 2
    actor: "S_CSCF_STUB"
    action: "receive request"
    protocol: "SIP"
    type: "INVITE"
    assertions:
      - header: "Feature-Caps"
        matches: ".*g.3gpp.atcf.*"

  # 3. Core answers 200 OK with STN-SR
  - step: 3
    actor: "S_CSCF_STUB"
    action: "send response"
    protocol: "SIP"
    type: "200"

  # 4. MSC Server triggers SRVCC Handover to STN-SR
  - step: 4
    actor: "MSC_SERVER_STUB"
    action: "send request"
    protocol: "SIP"
    type: "INVITE"
    destination: "sut"
    headers:
      Request-Line: "INVITE sip:+15550009999@10.200.1.100:5060 SIP/2.0"
      P-Asserted-Identity: "<tel:+15550001111>"
      Target-Dialog: "call-id=11223"

  # 5. ATCF acknowledges handover with 200 OK
  - step: 5
    actor: "MSC_SERVER_STUB"
    action: "receive response"
    protocol: "SIP"
    type: "200"

verifications:
  - check: "sip_flow_complete"
    expected_status: "SUCCESS"
```

---

#### 4.2.3 Execution & Verification

```bash
ims-test run scenarios/unit_atcf/srvcc_handover.yaml
```

---

### 4.3 SUT Target 3: Kamailio CSCF Subsystem (P-CSCF + S-CSCF)

#### 4.3.1 Architecture & Interface Mapping

In this subsystem test, `IMS_TEST` tests a composite core (Kamailio P-CSCF at `10.200.1.1:5060` and S-CSCF at `10.200.1.2:5060`). The framework emulates both `UE_ALICE` and `UE_BOB` and streams real AMR-WB voice RTP audio:

```text
  [ UE_ALICE Stub ] ── Gm SIP/RTP ──► [ Kamailio P-CSCF ]
                                              │
                                           Mw SIP
                                              ▼
  [ UE_BOB Stub ]   ◄── Gm SIP/RTP ─── [ Kamailio S-CSCF ]
```

---

#### 4.3.2 Scenario Definition: VoLTE Session with Audio MOS Quality Check

Save as `scenarios/composite_core/volte_basic_call.yaml`:

```yaml
test_case:
  id: "TC_COMPOSITE_CORE_001"
  title: "Composite Core VoLTE Session Setup & RTP Voice Quality"
  scope: "SUBSYSTEM"
  standard_ref: "3GPP TS 24.229 / ITU-T G.107"
  timeout_seconds: 30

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
      identity: "sip:alice@ims.example.com"

    - name: "UE_BOB"
      type: "SIP_CLIENT"
      ip: "10.200.1.20"
      port: 5060
      identity: "sip:bob@ims.example.com"

scenario:
  - step: 1
    actor: "UE_ALICE"
    action: "send request"
    protocol: "SIP"
    type: "INVITE"
    destination: "sut.P_CSCF"
    headers:
      From: "<sip:alice@ims.example.com>;tag=11223"
      To: "<sip:bob@ims.example.com>"
      P-Preferred-Identity: "<sip:alice@ims.example.com>"
      Content-Type: "application/sdp"
    body:
      sdp_media: "audio"
      codec: "AMR-WB/16000"

  - step: 2
    actor: "UE_BOB"
    action: "receive request"
    protocol: "SIP"
    type: "INVITE"
    assertions:
      - header: "To"
        matches: ".*sip:bob@ims.example.com.*"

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

  - step: 5
    actor: "UE_ALICE"
    action: "stream audio"
    protocol: "RTP"
    body:
      codec: "AMR-WB/16000"
      duration_seconds: 5

verifications:
  - check: "sip_flow_complete"
    expected_status: "SUCCESS"
  - check: "rtp_packet_loss"
    threshold_percent: 0.5
  - check: "min_mos_score"
    min_score: 4.0
```

---

#### 4.3.3 Execution & QoS Analysis

```bash
ims-test run scenarios/composite_core/volte_basic_call.yaml
```

Inspect generated audio quality metrics in `/var/log/ims_test/reports/TC_COMPOSITE_CORE_001/rtp_analysis.json`:

```json
{
  "test_id": "TC_COMPOSITE_CORE_001",
  "codec": "AMR-WB/16000",
  "packets_sent": 250,
  "packets_lost": 0,
  "packet_loss_pct": 0.0,
  "jitter_ms": 1.42,
  "r_factor": 93.1,
  "mos_score": 4.43,
  "verifications": {
    "rtp_packet_loss": "PASSED (0.0% <= 0.5%)",
    "min_mos_score": "PASSED (4.43 >= 4.0)"
  }
}
```

---

### 4.4 SUT Target 4: Remote / Bare-Metal External Live IMS Core

#### 4.4.1 Remote Attaching & Network Mapping

To test an external lab or cloud IMS Core running on remote IP addresses (e.g. `172.16.10.100:5060`), configure `sut.host` with the external IP address:

```yaml
sut:
  type: "SINGLE_COMPONENT"
  component: "REMOTE_IMS_CORE"
  host: "172.16.10.100"
  sip_port: 5060
```

#### 4.4.2 Blackbox Verification Recipe

Run probe check and test execution:

```bash
# 1. Verify network route to remote lab
ims-test probe 172.16.10.100 5060

# 2. Execute blackbox test suite
ims-test run scenarios/composite_core/volte_basic_call.yaml --report-dir=/var/log/ims_test/reports
```

---

## 5. Automated Headless & CI/CD Pipeline Integration

### 5.1 GitHub Actions Workflow Blueprint

Add `.github/workflows/ims-test-ci.yml` to your repository:

```yaml
name: IMS Core CI Validation

on:
  push:
    branches: [ main, master, "feature/**" ]
  pull_request:
    branches: [ main, master ]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout Code
        uses: actions/checkout@v4

      - name: Set up Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install System Dependencies
        run: |
          sudo apt-get update
          sudo apt-get install -y sipp tshark dumpcap libcap2-bin iproute2
          sudo setcap cap_net_raw,cap_net_admin+eip /usr/bin/dumpcap

      - name: Install IMS_TEST
        run: |
          cd IMS_TEST
          pip install --upgrade pip
          pip install -e ".[dev]"

      - name: Run Pytest Suite
        run: |
          cd IMS_TEST
          pytest -v

      - name: Validate Packaged Scenarios
        run: |
          cd IMS_TEST
          ims-test validate scenarios/unit_mmtel/cdiv_cfu.yaml
          ims-test validate scenarios/composite_core/volte_basic_call.yaml

      - name: Execute MMTel AS Scenario (Dry-Run Mode)
        run: |
          cd IMS_TEST
          ims-test run scenarios/unit_mmtel/cdiv_cfu.yaml --dry-run

      - name: Archive Test Reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ims-test-reports
          path: IMS_TEST/reports/
```

---

### 5.2 GitLab CI / Jenkins Server Pipeline Script

Add `.gitlab-ci.yml` for GitLab CI runners:

```yaml
stages:
  - test

ims_validation:
  stage: test
  image: python:3.11-bookworm
  before_script:
    - apt-get update && apt-get install -y sipp tshark dumpcap libcap2-bin iproute2
    - setcap cap_net_raw,cap_net_admin+eip /usr/bin/dumpcap
    - cd IMS_TEST
    - pip install -e ".[dev]"
  script:
    - pytest -v
    - ims-test validate scenarios/unit_mmtel/cdiv_cfu.yaml
    - ims-test run scenarios/unit_mmtel/cdiv_cfu.yaml --dry-run
  artifacts:
    when: always
    paths:
      - IMS_TEST/reports/
    expire_in: 7 days
```

---

## 6. Post-Execution Telemetry Inspection & Server Troubleshooting

### 6.1 Inspecting Server PCAPs with TShark

Filter the generated `trace_capture.pcap` directly from the server terminal:

```bash
# View all SIP packets in tabular format
tshark -r /var/log/ims_test/reports/TC_UNIT_MMTEL_CDIV_001/trace_capture.pcap \
  -Y "sip" \
  -T fields -e frame.time -e ip.src -e ip.dst -e sip.Method -e sip.Status-Code -e sip.CSeq

# View Diameter Sh Command Codes and Result-Codes
tshark -r /var/log/ims_test/reports/TC_UNIT_MMTEL_CDIV_001/trace_capture.pcap \
  -Y "diameter" \
  -T fields -e ip.src -e ip.dst -e diameter.cmd.code -e diameter.Result-Code
```

---

### 6.2 Reviewing Generated Sequence Diagrams (`call_flow.md`)

Each test run creates a Markdown Mermaid sequence diagram at `reports/<TEST_ID>/call_flow.md` that renders natively in GitHub, GitLab, and IDE Markdown previews:

```mermaid
sequenceDiagram
    autonumber
    S_CSCF_STUB->>MMTEL_AS: SIP INVITE (From: Alice, To: Bob)
    MMTEL_AS->>HSS_SH_STUB: Diameter UDR (Data-Ref: 0)
    HSS_SH_STUB-->>MMTEL_AS: Diameter UDA (Result-Code 2001, CFU->Charlie)
    MMTEL_AS->>S_CSCF_STUB: SIP INVITE (ReqLine: Charlie, History-Info: Bob)
    S_CSCF_STUB-->>MMTEL_AS: 200 OK
```

---

### 6.3 Audio Quality & MOS Validation (`rtp_analysis.json`)

The computed voice quality metrics are stored in `rtp_analysis.json`:
* `r_factor`: ITU-T G.107 transmission rating factor (0 to 100).
* `mos_score`: Estimated voice Mean Opinion Score (1.0 to 4.5).
* `packet_loss_pct`: Detected dropped RTP sequence numbers.
* `jitter_ms`: Inter-arrival jitter calculated per RFC 3550.

---

### 6.4 Common Server Issues & Quick Resolution

#### Issue 1: `dumpcap: Permission denied`
* **Root Cause:** User account does not belong to the `wireshark` group or `/usr/bin/dumpcap` lacks network capabilities.
* **Resolution:**
  ```bash
  sudo usermod -a -G wireshark $USER
  sudo setcap cap_net_raw,cap_net_admin+eip /usr/bin/dumpcap
  newgrp wireshark
  ```

#### Issue 2: `[Errno 98] Address already in use`
* **Root Cause:** A previous test process or an existing FreeSWITCH/SIP instance is occupying port `5060` or `5080`.
* **Resolution:**
  ```bash
  # Identify process binding port
  sudo netstat -tlunp | grep -E "5060|5080|3868"
  # Or use default port multiplexing mode:
  ims-test run scenario.yaml --net-mode=port
  ```

#### Issue 3: `Probe timeout: Socket 10.200.1.100:5080 unreachable`
* **Root Cause:** SUT is not running, binding to a different IP, or firewall is blocking the port.
* **Resolution:**
  ```bash
  # Check SUT status
  ps aux | grep freeswitch
  # Check if port is open locally
  sudo ss -tulpn | grep 5080
  ```
