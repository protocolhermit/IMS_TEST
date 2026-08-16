"""Outbound 3GPP Root-Cause Analysis Diagnostic Engine."""
from typing import Dict, List, Any

def run_rca_diagnostic(run_summary: Dict[str, Any], pcap_events: List[Dict[str, str]]) -> str:
    failed_assertion = run_summary.get("failed_assertion", "Unknown failure")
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
    
    if "488" in failed_assertion:
        report_lines.extend([
            "- **Clause:** 3GPP TS 24.229 § 6.1 / RFC 3261 § 21.4.26 (488 Not Acceptable Here)",
            "- **Analysis:** The SUT rejected the SDP media parameters (codecs, bandwidth, or crypto attributes).",
            "- **Remediation:** Verify that the SUT media engine enables the requested codec (e.g. AMR-WB mode-set)."
        ])
    elif "403" in failed_assertion:
        report_lines.extend([
            "- **Clause:** 3GPP TS 24.229 § 5.4.1 (Registration & User Authentication)",
            "- **Analysis:** S-CSCF rejected unauthorized identity or missing P-Asserted-Identity.",
            "- **Remediation:** Ensure P-Asserted-Identity or Authentication response matches HSS user profile."
        ])
    else:
        report_lines.extend([
            "- **Clause:** 3GPP TS 24.229 General Signalling Procedures",
            "- **Analysis:** Protocol mismatch or timeout observed during scenario execution.",
            "- **Remediation:** Inspect SUT logs and verify matching routes and listening sockets."
        ])
        
    return "\n".join(report_lines)
