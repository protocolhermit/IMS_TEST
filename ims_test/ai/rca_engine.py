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

"""Outbound 3GPP Root-Cause Analysis Diagnostic Engine."""
import re
from typing import Any, Dict, List


def run_rca_diagnostic(run_summary: Dict[str, Any], pcap_events: List[Dict[str, str]]) -> str:
    failed_assertion = str(run_summary.get("failed_assertion", "Unknown failure"))
    sut = run_summary.get("sut_component", "SUT")

    report_lines = [
        "# AI Diagnostic & 3GPP Root-Cause Analysis (RCA)",
        "",
        f"**Target SUT:** `{sut}`  ",
        f"**Status:** `{run_summary.get('status', 'FAILED')}`  ",
        "",
        "## 1. Failure Symptom",
        f"- {failed_assertion}",
        "",
        "## 2. 3GPP Specification Reference & Cause",
    ]

    if re.search(r"\b488\b", failed_assertion):
        report_lines.extend([
            "- **Clause:** 3GPP TS 24.229 § 6.1 / RFC 3261 § 21.4.26 (488 Not Acceptable Here)",
            "- **Analysis:** The SUT rejected the SDP media parameters (codecs, bandwidth, or crypto attributes).",
            "- **Remediation:** Verify that the SUT media engine enables the requested codec (e.g. AMR-WB mode-set).",
        ])
    elif re.search(r"\b403\b", failed_assertion):
        report_lines.extend([
            "- **Clause:** 3GPP TS 24.229 § 5.4.1 (Registration & User Authentication)",
            "- **Analysis:** S-CSCF rejected unauthorized identity or missing P-Asserted-Identity.",
            "- **Remediation:** Ensure P-Asserted-Identity or Authentication response matches HSS user profile.",
        ])
    else:
        report_lines.extend([
            "- **Clause:** 3GPP TS 24.229 General Signalling Procedures",
            "- **Analysis:** Protocol mismatch or timeout observed during scenario execution.",
            "- **Remediation:** Inspect SUT logs and verify matching routes and listening sockets.",
        ])

    if pcap_events:
        report_lines.extend(["", "## 3. Observed Signalling Trace"])
        for ev in pcap_events:
            src = ev.get("src", "Unknown")
            dst = ev.get("dst", "Unknown")
            msg = ev.get("msg", "")
            report_lines.append(f"- {src} -> {dst}: {msg}")

    return "\n".join(report_lines)
