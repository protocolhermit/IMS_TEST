"""Seagull XML Scenario & Dictionary Compiler for Diameter Emulation."""
from pathlib import Path
from typing import Dict, List, Optional
import xml.sax.saxutils as saxutils
from ims_test.dsl.models import ActionType, AVPAssignment, ProtocolType, ScenarioStep, TestCase


def _escape(val: str) -> str:
    return saxutils.escape(str(val), {'"': "&quot;"})


def _steps_xml(steps: List[ScenarioStep]) -> List[str]:
    lines: List[str] = []
    for step in steps:
        cmd_type = _escape(step.type.upper())
        if step.action in (ActionType.RECEIVE_REQUEST, ActionType.RECEIVE_RESPONSE):
            lines.append('  <receive channel="trans-ip-v4">')
            lines.append(f'    <command name="{cmd_type}">')
            for assertion in step.assertions or []:
                if isinstance(assertion, AVPAssignment):
                    exp_str = f' value="{_escape(assertion.expected)}"' if assertion.expected is not None else ""
                    lines.append(f'      <avp name="{_escape(assertion.avp)}"{exp_str}>')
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
            for k, v in (step.avps or {}).items():
                if k != "Session-Id":
                    lines.append(f'      <avp name="{_escape(k)}" value="{_escape(v)}">')
                    lines.append('      </avp>')
            lines.append('    </command>')
            lines.append('    <action>')
            lines.append('      <restore name="HbH-id" entity="HbH-id"></restore>')
            lines.append('      <restore name="EtE-id" entity="EtE-id"></restore>')
            lines.append('    </action>')
            lines.append('  </send>')
    return lines


def _write(path: Path, comment: str, steps: List[ScenarioStep]) -> Path:
    lines = ['<?xml version="1.0" encoding="ISO-8859-1" ?>', '<scenario>', f'  <!-- {comment} -->']
    lines += _steps_xml(steps)
    lines.append('</scenario>')
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def compile_seagull_scenario(test_case: TestCase, output_dir: Path) -> Dict[str, Path]:
    """Compiles a DSL TestCase scenario into Seagull Diameter XML scenario files:
    one for the whole flow, plus one per emulated Diameter node."""
    output_dir.mkdir(parents=True, exist_ok=True)
    diameter_steps = [s for s in test_case.scenario if s.protocol == ProtocolType.DIAMETER]
    # "--" is not allowed inside an XML comment
    title = f"{test_case.id}: {test_case.title}".replace("--", "- -")
    result = {"scenario": _write(
        output_dir / f"seagull_{test_case.id}.xml",
        f"Seagull 3GPP Diameter Emulation Scenario for {title}",
        diameter_steps,
    )}
    for node in test_case.topology.emulated_nodes:
        is_diameter = node.type.value == "DIAMETER_SERVER" or (
            node.interface and node.interface.upper() in ("SH", "CX", "RX", "RO")
        )
        actor_steps = [s for s in diameter_steps if s.actor == node.name]
        if is_diameter and actor_steps:
            result[node.name] = _write(
                output_dir / f"seagull_{test_case.id}_{node.name}.xml",
                f"Actor {node.name} Diameter Scenario",
                actor_steps,
            )
    return result
