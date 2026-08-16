"""SIPp XML Scenario Generator and Dynamic Data Compiler."""
from pathlib import Path
import re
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


def _generate_sip_message_content(step: ScenarioStep, actor_name: str) -> str:
    lines: List[str] = []

    if step.action == ActionType.SEND_REQUEST:
        lines.append(f"{step.type} sip:[service]@[remote_ip]:[remote_port] SIP/2.0")
        lines.append("Via: SIP/2.0/[transport] [local_ip]:[local_port];branch=[branch]")
        lines.append("Max-Forwards: 70")

        # Inject custom or default headers
        hdrs = step.headers or {}
        hdr_keys_lower = {k.lower() for k in hdrs.keys()}
        if "from" not in hdr_keys_lower:
            lines.append("From: <sip:sipp@[local_ip]:[local_port]>;tag=[pid]SIPpTag00[call_number]")
        if "to" not in hdr_keys_lower:
            lines.append("To: <sip:[service]@[remote_ip]:[remote_port]>")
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
        lines.append("[last_To:]")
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


def _format_assertion(ass: Union[HeaderAssertion, AVPAssignment]) -> Optional[str]:
    if isinstance(ass, HeaderAssertion) and ass.header:
        if ass.matches:
            return f'<ereg regexp="{ass.matches}" search_in="hdr" header="{ass.header}" check_it="true"/>'
        elif ass.equals is not None:
            escaped = re.escape(ass.equals)
            return f'<ereg regexp="^{escaped}$" search_in="hdr" header="{ass.header}" check_it="true"/>'
        elif ass.exists is True:
            return f'<ereg regexp=".*" search_in="hdr" header="{ass.header}" check_it="true"/>'
        elif ass.exists is False:
            return f'<ereg regexp=".*" search_in="hdr" header="{ass.header}" check_it_inverse="true"/>'
    return None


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

    for actor in sip_actors:
        actor_steps = [
            s
            for s in test_case.scenario
            if s.actor == actor
            and getattr(s.protocol, "value", s.protocol) in ("SIP", "RTP")
        ]
        if not actor_steps:
            continue

        xml_lines = [
            '<?xml version="1.0" encoding="ISO-8859-1" ?>',
            '<!DOCTYPE scenario SYSTEM "sipp.dtd">',
            f'<scenario name="{actor}">',
        ]

        for step in actor_steps:
            if step.action in (ActionType.SEND_REQUEST, ActionType.SEND_RESPONSE):
                msg = _generate_sip_message_content(step, actor)
                xml_lines.append("  <send>")
                xml_lines.append("    <![CDATA[")
                xml_lines.append(msg)
                xml_lines.append("    ]]>")
                xml_lines.append("  </send>")

            elif step.action == ActionType.RECEIVE_RESPONSE:
                status_code = step.type
                action_tags: List[str] = []
                if step.assertions:
                    for ass in step.assertions:
                        tag = _format_assertion(ass)
                        if tag:
                            action_tags.append(tag)
                if action_tags:
                    xml_lines.append(f'  <recv response="{status_code}">')
                    xml_lines.append("    <action>")
                    for tag in action_tags:
                        xml_lines.append(f"      {tag}")
                    xml_lines.append("    </action>")
                    xml_lines.append("  </recv>")
                else:
                    xml_lines.append(f'  <recv response="{status_code}">')
                    xml_lines.append("  </recv>")

            elif step.action == ActionType.RECEIVE_REQUEST:
                method = step.type
                action_tags = []
                if step.assertions:
                    for ass in step.assertions:
                        tag = _format_assertion(ass)
                        if tag:
                            action_tags.append(tag)
                if action_tags:
                    xml_lines.append(f'  <recv request="{method}">')
                    xml_lines.append("    <action>")
                    for tag in action_tags:
                        xml_lines.append(f"      {tag}")
                    xml_lines.append("    </action>")
                    xml_lines.append("  </recv>")
                else:
                    xml_lines.append(f'  <recv request="{method}">')
                    xml_lines.append("  </recv>")

            elif step.action == ActionType.WAIT_CONDITION:
                pause_ms = step.timeout_ms or 1000
                xml_lines.append(f'  <pause milliseconds="{pause_ms}"/>')

            elif step.action == ActionType.STREAM_AUDIO:
                pcap = (step.body or {}).get("pcap_file", "audio.pcap")
                xml_lines.append("  <nop>")
                xml_lines.append("    <action>")
                xml_lines.append(f'      <exec play_pcap_audio="{pcap}"/>')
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
