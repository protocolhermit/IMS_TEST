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

"""SIPp XML Scenario Generator and Dynamic Data Compiler."""
from pathlib import Path
import re
from xml.sax.saxutils import escape
from typing import Dict, List, Optional, Union
from ims_test.dsl.models import (
    ActionType,
    AVPAssignment,
    HeaderAssertion,
    ProtocolType,
    ScenarioStep,
    TestCase,
)

SIP_STATUS_REASONS = {
    100: "Trying",
    180: "Ringing",
    181: "Call Is Being Forwarded",
    182: "Queued",
    183: "Session Progress",
    200: "OK",
    202: "Accepted",
    300: "Multiple Choices",
    301: "Moved Permanently",
    302: "Moved Temporarily",
    305: "Use Proxy",
    380: "Alternative Service",
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    405: "Method Not Allowed",
    406: "Not Acceptable",
    407: "Proxy Authentication Required",
    408: "Request Timeout",
    480: "Temporarily Unavailable",
    481: "Call/Transaction Does Not Exist",
    482: "Loop Detected",
    483: "Too Many Hops",
    486: "Busy Here",
    487: "Request Terminated",
    488: "Not Acceptable Here",
    500: "Server Internal Error",
    501: "Not Implemented",
    502: "Bad Gateway",
    503: "Service Unavailable",
    504: "Server Time-out",
    505: "Version Not Supported",
    600: "Busy Everywhere",
    603: "Decline",
    604: "Does Not Exist Anywhere",
    606: "Not Acceptable",
}


def _attr(value: str) -> str:
    """Double-quoted, XML-escaped attribute value (sipp decodes the entities)."""
    return '"' + escape(str(value), {'"': "&quot;"}) + '"'


def _request_uri_for_step(step: ScenarioStep) -> str:
    """Derives the Request-Line target for a SEND_REQUEST step.

    Priority: an explicit "Request-URI" pseudo-header (not a real SIP header,
    stripped before emission below) lets a scenario target a URI that differs
    from To (e.g. an SRVCC STN-SR trigger number); otherwise the target is
    read off the To header (angle brackets and any parameters stripped,
    matching what a UA actually puts in the Request-Line); with neither, the
    SIPp built-in [service]/[remote_ip]/[remote_port] keywords are used,
    which only resolve when the scenario is driven with a -inf CSV file.
    """
    hdrs = step.headers or {}
    for k, v in hdrs.items():
        if k.lower() == "request-uri":
            return v
    for k, v in hdrs.items():
        if k.lower() == "to":
            uri = v
            start = uri.find("<")
            end = uri.find(">", start + 1) if start != -1 else -1
            if start != -1 and end != -1:
                return uri[start + 1 : end].strip()
            return uri.split(";")[0].strip()
    return "sip:[service]@[remote_ip]:[remote_port]"


def _generate_sip_message_content(step: ScenarioStep, actor_name: str, to_tag: bool = False) -> str:
    lines: List[str] = []

    if step.action == ActionType.SEND_REQUEST:
        request_uri = _request_uri_for_step(step)
        lines.append(f"{step.type} {request_uri} SIP/2.0")

        # Inject custom or default headers (skip the Request-URI pseudo-header:
        # it was already consumed into the Request-Line above, not a real header)
        hdrs = {k: v for k, v in (step.headers or {}).items() if k.lower() != "request-uri"}
        hdr_keys_lower = {k.lower() for k in hdrs.keys()}
        if "via" not in hdr_keys_lower:
            lines.append("Via: SIP/2.0/[transport] [local_ip]:[local_port];branch=[branch]")
        if "max-forwards" not in hdr_keys_lower:
            lines.append("Max-Forwards: 70")
        if "from" not in hdr_keys_lower:
            lines.append("From: <sip:sipp@[local_ip]:[local_port]>;tag=[pid]SIPpTag00[call_number]")
        if "to" not in hdr_keys_lower:
            lines.append(f"To: <{request_uri}>")
        if "call-id" not in hdr_keys_lower:
            lines.append("Call-ID: [call_id]")
        if "cseq" not in hdr_keys_lower:
            lines.append(f"CSeq: 1 {step.type}")
        if "contact" not in hdr_keys_lower:
            lines.append("Contact: <sip:sipp@[local_ip]:[local_port]>")

        for k, v in hdrs.items():
            lines.append(f"{k}: {v}")

        if step.body and "sdp" in step.body:
            sdp_content = step.body["sdp"]
            if "content-type" not in hdr_keys_lower:
                lines.append("Content-Type: application/sdp")
            lines.append(f"Content-Length: [len]\n\n{sdp_content}")
        elif step.body and "raw" in step.body:
            raw_content = step.body["raw"]
            lines.append(f"Content-Length: [len]\n\n{raw_content}")
        else:
            lines.append("Content-Length: 0\n")

    elif step.action == ActionType.SEND_RESPONSE:
        status_code_str = str(step.type)
        try:
            status_code_int = int(status_code_str)
            reason = SIP_STATUS_REASONS.get(status_code_int, "Status")
        except ValueError:
            reason = "Status"
        lines.append(f"SIP/2.0 {status_code_str} {reason}")
        lines.append("[last_Via:]")
        lines.append("[last_From:]")
        # A UAS's non-100 response to an initial INVITE creates the dialog,
        # so it must add its own To-tag (SIPp's stock uas.xml idiom) or the
        # caller can't ACK it. ponytail: keyed on "last request received was
        # an INVITE", so an in-dialog re-INVITE would get a second tag; add a
        # dialog-state check when a scenario needs re-INVITE handling.
        lines.append("[last_To:];tag=[pid]SIPpTag01[call_number]" if to_tag else "[last_To:]")
        lines.append("[last_Call-ID:]")
        lines.append("[last_CSeq:]")

        hdrs = step.headers or {}
        hdr_keys_lower = {k.lower() for k in hdrs.keys()}
        if "contact" not in hdr_keys_lower:
            lines.append("Contact: <sip:[local_ip]:[local_port]>")

        for k, v in hdrs.items():
            lines.append(f"{k}: {v}")

        if step.body and "sdp" in step.body:
            sdp_content = step.body["sdp"]
            if "content-type" not in hdr_keys_lower:
                lines.append("Content-Type: application/sdp")
            lines.append(f"Content-Length: [len]\n\n{sdp_content}")
        elif step.body and "raw" in step.body:
            raw_content = step.body["raw"]
            lines.append(f"Content-Length: [len]\n\n{raw_content}")
        else:
            lines.append("Content-Length: 0\n")

    return "\n".join(lines)


def _format_assertion(ass: Union[HeaderAssertion, AVPAssignment], index: int = 0) -> Optional[List[str]]:
    # SIPp's <ereg> action requires assign_to (the variable the match result
    # is stored in) -- real sipp refuses to load a scenario missing it
    # ("assign_to value is missing"), a failure mode only visible once a
    # compiled scenario is actually run through the sipp binary rather than
    # just string-matched in tests. sipp *also* refuses to load a scenario
    # where an assign_to variable is never referenced anywhere else
    # ("Variable $x is referenced 0 times" is fine, but "1 times" -- counting
    # only the assignment itself -- is fatal); a trailing <log> that reads it
    # back satisfies that check and doubles as a useful trace of what matched.
    if not (isinstance(ass, HeaderAssertion) and ass.header):
        return None
    # The start line is not a header; sipp can only see it via search_in="msg".
    is_start_line = ass.header.lower() in ("status-line", "request-line")
    if is_start_line:
        where = 'search_in="msg"'
    else:
        where = f'search_in="hdr" header={_attr(ass.header)}'

    checks: List[tuple] = []
    if ass.matches is not None:
        checks.append((ass.matches, 'check_it="true"'))
    if ass.not_matches is not None:
        checks.append((ass.not_matches, 'check_it_inverse="true"'))
    if ass.equals is not None:
        if is_start_line:
            checks.append((rf"^{re.escape(ass.equals)}\r?$", 'check_it="true"'))
        else:
            # sipp hands a hdr search the text after the header name, colon
            # included (": value"), so a bare ^value$ could never match.
            checks.append((rf"^:\s*{re.escape(ass.equals)}\s*$", 'check_it="true"'))
    if ass.exists is True:
        checks.append((".*", 'check_it="true"'))
    elif ass.exists is False:
        # sipp searches '' for an absent header, and ".*" matches '' -- so the
        # inverse check must need at least one char (a present header always
        # yields ": value").
        checks.append((".+", 'check_it_inverse="true"'))

    if not checks:
        return None

    tags: List[str] = []
    for offset, (regexp, check) in enumerate(checks):
        assign_to = f"ims_test_m{index + offset}"
        tags.append(f'<ereg regexp={_attr(regexp)} {where} {check} assign_to="{assign_to}"/>')
        tags.append(f'<log message={_attr(f"{ass.header}: [${assign_to}]")}/>')
    return tags


def compile_sipp_scenarios(test_case: TestCase, output_dir: Path) -> Dict[str, Path]:
    """Compile test case scenario steps into SIPp XML scenario files for each SIP actor."""
    output_dir.mkdir(parents=True, exist_ok=True)
    compiled: Dict[str, Path] = {}

    # Group SIP steps by actor
    sip_actors = {
        node.name
        for node in test_case.topology.emulated_nodes
        if getattr(node.type, "value", node.type) in ("SIP_CLIENT", "SIP_PROXY")
    }

    for actor in sorted(sip_actors):
        actor_steps = [
            s
            for s in test_case.scenario
            if s.actor == actor
            and getattr(s.protocol, "value", s.protocol) in ("SIP", "RTP")
        ]
        if not actor_steps:
            continue

        xml_lines = [
            '<?xml version="1.0" encoding="UTF-8" ?>',
            '<!DOCTYPE scenario SYSTEM "sipp.dtd">',
            f'<scenario name={_attr(actor)}>',
        ]
        assertion_idx = 0  # assign_to must be unique across the whole compiled scenario
        last_recv_request: Optional[str] = None

        for step in actor_steps:
            if step.action in (ActionType.SEND_REQUEST, ActionType.SEND_RESPONSE):
                to_tag = (
                    step.action == ActionType.SEND_RESPONSE
                    and str(last_recv_request).upper() == "INVITE"
                    and str(step.type) != "100"
                )
                msg = _generate_sip_message_content(step, actor, to_tag)
                safe_msg = msg.replace("]]>", "]]]]><![CDATA[>")
                xml_lines.append("  <send>")
                xml_lines.append("    <![CDATA[")
                xml_lines.append(safe_msg)
                xml_lines.append("    ]]>")
                xml_lines.append("  </send>")

            elif step.action == ActionType.RECEIVE_RESPONSE:
                status_code = step.type
                action_tags: List[str] = []
                if step.assertions:
                    for ass in step.assertions:
                        tags = _format_assertion(ass, assertion_idx)
                        if tags:
                            assertion_idx += len(tags) // 2
                            action_tags.extend(tags)
                if action_tags:
                    xml_lines.append(f'  <recv response={_attr(status_code)}>')
                    xml_lines.append("    <action>")
                    for tag in action_tags:
                        xml_lines.append(f"      {tag}")
                    xml_lines.append("    </action>")
                    xml_lines.append("  </recv>")
                else:
                    xml_lines.append(f'  <recv response={_attr(status_code)}>')
                    xml_lines.append("  </recv>")

            elif step.action == ActionType.RECEIVE_REQUEST:
                method = step.type
                last_recv_request = str(method)
                action_tags = []
                if step.assertions:
                    for ass in step.assertions:
                        tags = _format_assertion(ass, assertion_idx)
                        if tags:
                            assertion_idx += len(tags) // 2
                            action_tags.extend(tags)
                if action_tags:
                    xml_lines.append(f'  <recv request={_attr(method)}>')
                    xml_lines.append("    <action>")
                    for tag in action_tags:
                        xml_lines.append(f"      {tag}")
                    xml_lines.append("    </action>")
                    xml_lines.append("  </recv>")
                else:
                    xml_lines.append(f'  <recv request={_attr(method)}>')
                    xml_lines.append("  </recv>")

            elif step.action == ActionType.WAIT_CONDITION:
                pause_ms = step.timeout_ms or 1000
                xml_lines.append(f'  <pause milliseconds={_attr(str(pause_ms))}/>')

            elif step.action == ActionType.STREAM_AUDIO:
                pcap = (step.body or {}).get("pcap_file", "audio.pcap")
                xml_lines.append("  <nop>")
                xml_lines.append("    <action>")
                xml_lines.append(f'      <exec play_pcap_audio={_attr(pcap)}/>')
                xml_lines.append("    </action>")
                xml_lines.append("  </nop>")

        xml_lines.append("</scenario>")

        xml_file = output_dir / f"{actor}.xml"
        xml_file.write_text("\n".join(xml_lines), encoding="utf-8")
        compiled[actor] = xml_file

    return compiled


def generate_sipp_csv(
    data: List[List[str]],
    output_file: Path,
    sequential: bool = True,
) -> Path:
    """Generate a SIPp CSV injection data file."""
    output_file.parent.mkdir(parents=True, exist_ok=True)
    mode = "SEQUENTIAL" if sequential else "RANDOM"
    lines = [f"{mode};"]
    for row in data:
        lines.append(";".join(str(item) for item in row) + ";")
    output_file.write_text("\n".join(lines), encoding="utf-8")
    return output_file
