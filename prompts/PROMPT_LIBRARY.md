# IMS_TEST Ready-to-Use AI Prompt Library & Skills Catalog

This library contains ready-to-use natural language prompts for generating 3GPP compliant test scenarios via the `ims-test generate` CLI command.

---

## Quick Usage

You can generate any scenario by running:
```bash
ims-test generate "<PROMPT_TEXT>" -o scenarios/<output_path>.yaml
```

---

## Prompt Catalog (Skills 1 to 7)

### Skill 1: MMTel Communication Diversion (CDIV / CFU)
* **Standard:** 3GPP TS 24.604 / TS 29.328
* **Scope:** Isolated Unit Test
* **Target SUT:** FreeSWITCH `mod_mmtel` (MMTEL_AS)

```bash
ims-test generate "Create an isolated UNIT test for FreeSWITCH MMTEL_AS testing Communication Forwarding Unconditional (CFU) per 3GPP TS 24.604. S-CSCF sends ISC INVITE from Alice to Bob. MMTel queries HSS over Sh with UDR for RepositoryData. HSS answers UDA with forward-to Charlie. MMTel sends diverted INVITE to S-CSCF with History-Info index=1 and Charlie in Request-Line. S-CSCF returns 200 OK." -o scenarios/unit_mmtel/cdiv_cfu.yaml
```

---

### Skill 2: Originating Identity Presentation / Restriction (OIP / OIR)
* **Standard:** 3GPP TS 24.607 / TS 29.328
* **Scope:** Isolated Unit Test
* **Target SUT:** FreeSWITCH `mod_mmtel` (MMTEL_AS)

```bash
ims-test generate "Create a UNIT test for MMTel AS Originating Identity Restriction (OIR) per 3GPP TS 24.607. S-CSCF sends ISC INVITE with Privacy: id. MMTel queries Sh for OIR subscription. MMTel strips P-Asserted-Identity or sets From to Anonymous before proxying to terminating leg." -o scenarios/unit_mmtel/oir_privacy.yaml
```

---

### Skill 3: Call Hold & Resume with SDP Direction Alteration
* **Standard:** 3GPP TS 24.610
* **Scope:** Subsystem Test
* **Target SUT:** CSCF / MMTel Core

```bash
ims-test generate "Create a SUBSYSTEM test for VoLTE Call Hold per 3GPP TS 24.610. Alice and Bob have an established audio session. Alice sends re-INVITE with SDP a=inactive or a=sendonly. Bob answers 200 OK with a=recvonly. Verify RTP audio is paused. Alice then sends re-INVITE with a=sendrecv to resume." -o scenarios/composite_core/call_hold.yaml
```

---

### Skill 4: Three-Way Audio Conference (CONF)
* **Standard:** 3GPP TS 24.605
* **Scope:** Subsystem Test
* **Target SUT:** FreeSWITCH `mod_mmtel` + MRF

```bash
ims-test generate "Create a SUBSYSTEM test for MMTel Conference (CONF) per 3GPP TS 24.605. Alice establishes a call with Bob, then sends an INVITE with URI sip:conference@as.example.com. MMTel AS allocates an MRF media bridge over Mr interface and bridges Charlie into the call." -o scenarios/unit_mmtel/conference_3way.yaml
```

---

### Skill 5: ATCF / EATF SRVCC Handover
* **Standard:** 3GPP TS 24.237
* **Scope:** Isolated Unit Test
* **Target SUT:** FreeSWITCH `mod_atcf` (ATCF)

```bash
ims-test generate "Create a UNIT test for FreeSWITCH mod_atcf Single Radio Voice Call Continuity (SRVCC) per 3GPP TS 24.237. SUT is ATCF. UE registers over Gm (ATCF allocates ATGW RTP anchor and returns STN-SR and ATCF-URI in 200 OK). Later, MSC Server sends I2 INVITE with target STN-SR. ATCF switches media anchor to target MSC." -o scenarios/unit_atcf/srvcc_handover.yaml
```

---

### Skill 6: Diameter Cx User Authentication (MAR / MAA)
* **Standard:** 3GPP TS 29.229
* **Scope:** Isolated Unit Test
* **Target SUT:** Kamailio S-CSCF

```bash
ims-test generate "Create a UNIT test for S-CSCF querying HSS over Cx interface per 3GPP TS 29.229. S-CSCF receives REGISTER and sends Multimedia-Auth-Request (MAR) with Auth-Data-Item. HSS returns MAA with Result-Code 2001 and SIP-Auth-Data-Item vector (RAND/AUTN/XRES)." -o scenarios/unit_diameter/cx_auth.yaml
```

---

### Skill 7: 5G SBA Policy Authorization (Npcf N5)
* **Standard:** 3GPP TS 29.514
* **Scope:** Subsystem Test
* **Target SUT:** Kamailio P-CSCF

```bash
ims-test generate "Create a SUBSYSTEM test for P-CSCF interfacing with 5G PCF over SBA N5 interface per 3GPP TS 29.514. P-CSCF receives VoLTE INVITE with audio SDP and makes an HTTP/2 POST request to /npcf-policyauthorization/v1/app-sessions. PCF Mock returns 201 Created." -o scenarios/composite_core/5g_sba_n5.yaml
```
