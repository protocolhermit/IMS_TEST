"""Seagull XML Scenario & Dictionary Compiler for Diameter Emulation."""
from pathlib import Path
from typing import Dict, List, Optional
import xml.sax.saxutils as saxutils
from ims_test.dsl.models import ActionType, AVPAssignment, ProtocolType, ScenarioStep, TestCase


def _escape(val: str) -> str:
    return saxutils.escape(str(val), {'"': "&quot;"})


def compile_seagull_scenario(test_case: TestCase, output_dir: Path) -> Dict[str, Path]:
    """Compiles a DSL TestCase scenario into a Seagull Diameter XML scenario file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    scenario_file = output_dir / f"seagull_{test_case.id}.xml"

    lines: List[str] = [
        '<?xml version="1.0" encoding="ISO-8859-1" ?>',
        '<scenario>',
        f'  <!-- Seagull 3GPP Diameter Emulation Scenario for {test_case.id}: {test_case.title} -->',
    ]

    diameter_steps = [s for s in test_case.scenario if s.protocol == ProtocolType.DIAMETER]

    for step in diameter_steps:
        cmd_type = step.type.upper()
        if step.action in (ActionType.RECEIVE_REQUEST, ActionType.RECEIVE_RESPONSE):
            lines.append('  <receive channel="trans-ip-v4">')
            lines.append(f'    <command name="{cmd_type}">')
            if step.assertions:
                for assertion in step.assertions:
                    if isinstance(assertion, AVPAssignment):
                        exp_str = f' value="{_escape(str(assertion.expected))}"' if assertion.expected is not None else ""
                        lines.append(f'      <avp name="{assertion.avp}"{exp_str}>')
                        lines.append('      </avp>')
            lines.append('    </command>')
            lines.append('    <action>')
            lines.append('      <store name="HbH-id" entity="HbH-id"></store>')
            lines.append('      <store name="EtE-id" entity="EtE-id"></store>')
            lines.append('      <store name="Session-Id" entity="Session-Id"></store>')
            lines.append('    </action>')
            lines.append('  </receive>')

        elif step.action in (ActionType.SEND_REQUEST, ActionType.SEND_RESPONSE):
            lines.append('  <send channel="trans-ip-v4">')
            lines.append(f'    <command name="{cmd_type}">')
            lines.append('      <avp name="Session-Id" value="$(Session-Id)">')
            lines.append('      </avp>')
            if step.avps:
                for k, v in step.avps.items():
                    if k != "Session-Id":
                        lines.append(f'      <avp name="{k}" value="{_escape(str(v))}">')
                        lines.append('      </avp>')
            lines.append('    </command>')
            lines.append('    <action>')
            lines.append('      <restore name="HbH-id" entity="HbH-id"></restore>')
            lines.append('      <restore name="EtE-id" entity="EtE-id"></restore>')
            lines.append('    </action>')
            lines.append('  </send>')

    lines.append('</scenario>')
    scenario_file.write_text("\n".join(lines), encoding="utf-8")

    result = {"scenario": scenario_file}

    # Also generate per-actor scenarios if multiple emulated diameter nodes exist
    diameter_nodes = [
        node for node in test_case.topology.emulated_nodes
        if node.type.value == "DIAMETER_SERVER" or (node.interface and node.interface.upper() in ("SH", "CX", "RX", "RO"))
    ]
    for node in diameter_nodes:
        actor_steps = [s for s in diameter_steps if s.actor == node.name]
        if actor_steps:
            actor_file = output_dir / f"seagull_{test_case.id}_{node.name}.xml"
            actor_lines = [
                '<?xml version="1.0" encoding="ISO-8859-1" ?>',
                '<scenario>',
                f'  <!-- Actor {node.name} Diameter Scenario -->',
            ]
            for step in actor_steps:
                cmd_type = step.type.upper()
                if step.action in (ActionType.RECEIVE_REQUEST, ActionType.RECEIVE_RESPONSE):
                    actor_lines.append('  <receive channel="trans-ip-v4">')
                    actor_lines.append(f'    <command name="{cmd_type}">')
                    if step.assertions:
                        for assertion in step.assertions:
                            if isinstance(assertion, AVPAssignment):
                                exp_str = f' value="{_escape(str(assertion.expected))}"' if assertion.expected is not None else ""
                                actor_lines.append(f'      <avp name="{assertion.avp}"{exp_str}>')
                                actor_lines.append('      </avp>')
                    actor_lines.append('    </command>')
                    actor_lines.append('    <action>')
                    actor_lines.append('      <store name="HbH-id" entity="HbH-id"></store>')
                    actor_lines.append('      <store name="EtE-id" entity="EtE-id"></store>')
                    actor_lines.append('      <store name="Session-Id" entity="Session-Id"></store>')
                    actor_lines.append('    </action>')
                    actor_lines.append('  </receive>')
                elif step.action in (ActionType.SEND_REQUEST, ActionType.SEND_RESPONSE):
                    actor_lines.append('  <send channel="trans-ip-v4">')
                    actor_lines.append(f'    <command name="{cmd_type}">')
                    actor_lines.append('      <avp name="Session-Id" value="$(Session-Id)">')
                    actor_lines.append('      </avp>')
                    if step.avps:
                        for k, v in step.avps.items():
                            if k != "Session-Id":
                                actor_lines.append(f'      <avp name="{k}" value="{_escape(str(v))}">')
                                actor_lines.append('      </avp>')
                    actor_lines.append('    </command>')
                    actor_lines.append('    <action>')
                    actor_lines.append('      <restore name="HbH-id" entity="HbH-id"></restore>')
                    actor_lines.append('      <restore name="EtE-id" entity="EtE-id"></restore>')
                    actor_lines.append('    </action>')
                    actor_lines.append('  </send>')
            actor_lines.append('</scenario>')
            actor_file.write_text("\n".join(actor_lines), encoding="utf-8")
            result[node.name] = actor_file

    return result
