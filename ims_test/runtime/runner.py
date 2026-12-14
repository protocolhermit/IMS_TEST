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

"""Async scenario execution engine: peer stubs, SUT sandbox, SIPp/Diameter orchestration, and reporting."""
import asyncio
import json
from pathlib import Path
import re
import shutil
from typing import Any, Callable, Dict, List, Optional, Tuple, Type
from rich.console import Console

from ims_test.dsl.models import ActionType, ActorType, ProtocolType, SUTType, TestCase
from ims_test.network.manager import BRIDGE, NetworkError, NetworkManager, is_loopback
from ims_test.compiler.sipp import compile_sipp_scenarios
from ims_test.compiler.seagull import compile_seagull_scenario
from ims_test.compiler.py_diameter import AsyncDiameterServer, COMMAND_CODES, check_avp_assertions
from ims_test.compiler.http2_mock import AsyncHTTP2MockServer
from ims_test.runtime.supervisor import ProcessSupervisor
from ims_test.runtime.sut_adapters.module_sandbox import (
    ModuleSandboxAdapter,
    SANDBOXES,
    DIAMETER_AS_TRIGGER_EXTENSIONS,
)
from ims_test.telemetry.capture import PacketCapture
from ims_test.telemetry.flow_diagram import generate_mermaid_flow

_RECEIVE_ACTIONS = (ActionType.RECEIVE_REQUEST, ActionType.RECEIVE_RESPONSE)


def evaluate_verifications(
    tc: TestCase,
    compiled_sipp: Dict[str, Path],
    sipp_results: Dict[str, Dict[str, Any]],
    diameter_ok: bool,
    sut_log: Optional[str] = None,
) -> List[str]:
    """Evaluates the scenario's `verifications:` block. An unknown check is a
    failure, not a silent pass. `log_contains` regex-searches `sut_log` (this
    run's slice of the SUT's own log); expected_status FAILURE asserts the
    pattern does NOT appear."""
    sip_ok = bool(compiled_sipp) and set(sipp_results) == set(compiled_sipp) and all(
        r.get("returncode") == 0 for r in sipp_results.values()
    )
    outcome = {"sip_flow_complete": sip_ok, "diameter_flow_complete": diameter_ok}
    known = sorted([*outcome, "log_contains"])
    errors: List[str] = []
    for v in tc.verifications:
        if v.check == "log_contains":
            if not v.pattern:
                errors.append("Verification 'log_contains': missing pattern")
                continue
            if sut_log is None:
                errors.append(f"Verification 'log_contains' {v.pattern!r}: no SUT log captured")
                continue
            try:
                found = re.search(v.pattern, sut_log, re.MULTILINE) is not None
            except re.error as e:
                errors.append(f"Verification 'log_contains': bad pattern {v.pattern!r}: {e}")
                continue
            actual = "SUCCESS" if found else "FAILURE"
            expected = (v.expected_status or "SUCCESS").upper()
            if actual != expected:
                errors.append(f"Verification 'log_contains' {v.pattern!r}: expected {expected}, got {actual}")
            continue
        if v.check not in outcome:
            errors.append(f"Verification {v.check!r}: unsupported check (known: {known})")
            continue
        actual = "SUCCESS" if outcome[v.check] else "FAILURE"
        expected = (v.expected_status or "SUCCESS").upper()
        if actual != expected:
            errors.append(f"Verification {v.check!r}: expected {expected}, got {actual}")
    return errors


def _first_sip_actions(tc: TestCase) -> Dict[str, ActionType]:
    first_action: Dict[str, ActionType] = {}
    for step in tc.scenario:
        if step.protocol == ProtocolType.SIP and step.actor not in first_action:
            first_action[step.actor] = step.action
    return first_action


def _allocate_node_ports(
    tc: TestCase,
    net_mgr: NetworkManager,
    first_sip_action: Dict[str, ActionType],
    console: Console,
) -> Dict[str, int]:
    """Allocates ephemeral source ports only for dialing-out SIP UAC actors;
    server stubs (Diameter/HTTP2) and SIP UAS actors keep their declared ports."""
    local_ports: Dict[str, int] = {}
    for node in tc.topology.emulated_nodes:
        is_sip = node.type in (ActorType.SIP_CLIENT, ActorType.SIP_PROXY)
        is_uas = first_sip_action.get(node.name) in _RECEIVE_ACTIONS
        if is_sip and not is_uas:
            port = net_mgr.allocate_port(node.name, node.port)
        else:
            port = node.port
        local_ports[node.name] = port
        console.print(f"   - Emulated node [bold]{node.name}[/bold] ({node.type.value}): port {port}")
    return local_ports


async def _start_peer_servers(
    tc: TestCase, console: Console
) -> Tuple[List[Any], Dict[str, Any]]:
    servers: List[Any] = []
    servers_by_node: Dict[str, Any] = {}
    for node in tc.topology.emulated_nodes:
        if node.type == ActorType.DIAMETER_SERVER:
            diameter_kwargs: Dict[str, Any] = {}
            if node.identity:
                diameter_kwargs["origin_host"] = node.identity
                diameter_kwargs["origin_realm"] = (
                    node.identity.split(".", 1)[1] if "." in node.identity else node.identity
                )
            d_srv = AsyncDiameterServer(
                host=node.ip, port=node.port, test_case=tc, actor=node.name, **diameter_kwargs
            )
            await d_srv.start()
            servers.append(d_srv)
            servers_by_node[node.name] = d_srv
            console.print(f"   - Diameter server active on {node.ip}:{node.port}")
        elif node.type == ActorType.HTTP2_SBA_SERVER:
            h_srv = AsyncHTTP2MockServer(host=node.ip, port=node.port)
            await h_srv.start()
            servers.append(h_srv)
            servers_by_node[node.name] = h_srv
            console.print(f"   - HTTP/2 Mock server active on {node.ip}:{node.port}")
    return servers, servers_by_node


async def _start_sut_sandbox(
    tc: TestCase,
    component: Optional[str],
    report_dir: Path,
    failures: List[str],
    console: Console,
    adapter_cls: Type[ModuleSandboxAdapter],
) -> Tuple[Optional[ModuleSandboxAdapter], bool]:
    if component and component in SANDBOXES:
        sut_adapter = adapter_cls(
            component, log_dir=report_dir, env=tc.sut.env, redis_port=tc.sut.redis_port
        )
        try:
            await sut_adapter.start()
            console.print(f"   - {component} sandbox up (ESL port {sut_adapter.spec.esl_port})")
        except Exception as e:
            failures.append(f"SUT sandbox failed to start: {e}")
            console.print(f"   - [bold red]SUT sandbox failed to start: {e}[/bold red]")
            return None, False
        if tc.sut.setup_api:
            try:
                failures.extend(await sut_adapter.run_setup_api(tc.sut.setup_api))
            except Exception as e:
                failures.append(f"SUT setup_api failed: {e}")
                console.print(f"   - [bold red]SUT setup_api failed: {e}[/bold red]")
                return sut_adapter, False
        return sut_adapter, True
    if component:
        msg = (
            f"No tests/fs_sandbox exists yet for sut.component={component!r}; "
            f"cannot execute against a real SUT (validate/dry-run only)."
        )
        failures.append(msg)
        console.print(f"   - [bold yellow]{msg}[/bold yellow]")
    else:
        console.print("   - [dim]COMPOSITE_NODES / no sut.component: no module sandbox to launch.[/dim]")
    return None, True


async def _wait_for_diameter_cer(
    diameter_servers: List[AsyncDiameterServer],
    sleep_fn: Callable[[float], Any],
) -> bool:
    for _ in range(60):
        if any(m.cmd_code == 257 for s in diameter_servers for m in s.received_messages):
            # Allow the SUT to receive and process our CEA and mark the peer routable.
            await sleep_fn(8)
            return True
        await sleep_fn(0.5)
    return False


async def _execute_diameter_requests(
    tc: TestCase,
    component: Optional[str],
    sut_adapter: Optional[ModuleSandboxAdapter],
    servers_by_node: Dict[str, Any],
    failures: List[str],
    console: Console,
    sleep_fn: Callable[[float], Any],
) -> bool:
    """Runs ESL-triggered SUT Diameter requests and server-pushed Diameter requests.
    Returns True if any Diameter trigger/send error occurred."""
    had_error = False
    for step in tc.scenario:
        if step.protocol != ProtocolType.DIAMETER or step.action != ActionType.SEND_REQUEST:
            continue
        if step.actor == "sut" and sut_adapter and component == "DIAMETER_AS":
            ext = DIAMETER_AS_TRIGGER_EXTENSIONS.get(step.type.upper())
            if not ext:
                had_error = True
                failures.append(f"Step {step.step}: no known dialplan trigger for DIAMETER {step.type}")
                continue
            out = await sut_adapter.fs_cli(f"originate loopback/{ext}/default &park()")
            console.print(f"   - Triggered sut DIAMETER {step.type} via extension {ext}: {out.strip()[:80]}")
            if "-USAGE" in out:
                had_error = True
                failures.append(f"Step {step.step}: originate loopback/{ext}/default failed: {out.strip()}")
            await sleep_fn(1)
        elif (
            step.actor in servers_by_node
            and isinstance(servers_by_node[step.actor], AsyncDiameterServer)
        ):
            srv = servers_by_node[step.actor]
            req_code = COMMAND_CODES.get(step.type.upper())
            prior_answers = (
                sum(1 for m in srv.received_messages if not m.is_request and m.cmd_code == req_code)
                if req_code is not None
                else 0
            )
            sent = await srv.send_request(step.type, step.avps)
            if not sent:
                had_error = True
                failures.append(f"Step {step.step}: {step.actor} has no connected peer to send {step.type} to")
                continue
            console.print(f"   - {step.actor} sent {step.type} to the SUT")
            if req_code is not None:
                wait_s = (step.timeout_ms or 5000) / 1000.0
                deadline = asyncio.get_running_loop().time() + wait_s
                while asyncio.get_running_loop().time() < deadline:
                    got_answers = sum(
                        1 for m in srv.received_messages if not m.is_request and m.cmd_code == req_code
                    )
                    if got_answers > prior_answers:
                        break
                    await sleep_fn(0.05)
    return had_error


async def _run_sipp_actors(
    tc: TestCase,
    compiled_sipp: Dict[str, Path],
    first_sip_action: Dict[str, ActionType],
    local_ports: Dict[str, int],
    net_mgr: NetworkManager,
    supervisor: ProcessSupervisor,
    sipp_dir: Path,
    dest_host: str,
    dest_port: Optional[int],
    failures: List[str],
    console: Console,
    which_fn: Callable[[str], Optional[str]],
    sleep_fn: Callable[[float], Any],
) -> Dict[str, Dict[str, Any]]:
    sipp_results: Dict[str, Dict[str, Any]] = {}
    if not compiled_sipp:
        return sipp_results
    sipp_bin = which_fn("sipp")
    if not sipp_bin:
        failures.append(f"sipp not found on PATH; SIP actors {sorted(compiled_sipp)} were never run")
        return sipp_results

    node_by_name = {n.name: n for n in tc.topology.emulated_nodes}
    ordered_actors = sorted(
        compiled_sipp.items(),
        key=lambda kv: 0 if first_sip_action.get(kv[0]) in _RECEIVE_ACTIONS else 1,
    )
    for actor, xml_path in ordered_actors:
        is_uas = first_sip_action.get(actor) in _RECEIVE_ACTIONS
        node = node_by_name.get(actor)
        if is_uas:
            listen_port = node.port if node else local_ports.get(actor, 0)
            cmd = [
                sipp_bin, "-sf", str(xml_path),
                "-i", node.ip if node else "127.0.0.1",
                "-p", str(listen_port), "-m", "1", "-timeout", f"{tc.timeout_seconds}s",
                "-timeout_error", "-nostdin", "-trace_err",
                "-error_file", str(sipp_dir / f"{actor}_errors.log"),
            ]
            proc = await supervisor.spawn_daemon(actor, net_mgr.wrap(actor, cmd), log_path=sipp_dir / f"{actor}.log")
            console.print(f"   - Spawned SIPp actor [bold]{actor}[/bold] (UAS) listening on {listen_port}")
            await sleep_fn(0.5)
        elif dest_port is None:
            failures.append(f"SIPp actor {actor}: sut has no SIP port to dial")
            continue
        else:
            lp = local_ports.get(actor, 0)
            bind_ip = ["-i", node.ip] if net_mgr.mode in ("alias", "netns") and node else []
            actor_dest = net_mgr.sut_host_for(actor, dest_host)
            cmd = [
                sipp_bin, "-sf", str(xml_path), f"{actor_dest}:{dest_port}", *bind_ip,
                "-p", str(lp), "-m", "1", "-timeout", f"{tc.timeout_seconds}s",
                "-timeout_error", "-nostdin", "-trace_err",
                "-error_file", str(sipp_dir / f"{actor}_errors.log"),
            ]
            proc = await supervisor.spawn_daemon(actor, net_mgr.wrap(actor, cmd), log_path=sipp_dir / f"{actor}.log")
            console.print(f"   - Spawned SIPp actor [bold]{actor}[/bold] -p {lp} -> {actor_dest}:{dest_port}")
        sipp_results[actor] = {"proc": proc}

    for actor, info in sipp_results.items():
        proc = info["proc"]
        try:
            await asyncio.wait_for(proc.wait(), timeout=tc.timeout_seconds + 5)
            info["returncode"] = proc.returncode
            if proc.returncode != 0:
                log_file = sipp_dir / f"{actor}.log"
                log_tail = log_file.read_text(errors="replace")[-500:] if log_file.is_file() else ""
                failures.append(f"SIPp actor {actor} exited {proc.returncode}: {log_tail}")
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()
            info["returncode"] = None
            failures.append(f"SIPp actor {actor} did not complete within {tc.timeout_seconds + 5}s")

    return sipp_results


def _verify_diameter_steps(
    tc: TestCase,
    servers_by_node: Dict[str, Any],
    diameter_actor_names: Dict[str, List[str]],
    failures: List[str],
) -> None:
    seen_count: Dict[tuple, int] = {}
    for step in tc.scenario:
        if step.protocol != ProtocolType.DIAMETER or step.actor not in diameter_actor_names:
            continue
        if step.action not in _RECEIVE_ACTIONS:
            continue
        key = (step.actor, step.action, step.type.upper())
        nth = seen_count[key] = seen_count.get(key, 0) + 1
        want_request = step.action == ActionType.RECEIVE_REQUEST
        matching = [
            m for m in servers_by_node[step.actor].received_messages
            if m.is_request == want_request and m.command_name == step.type.upper()
        ]
        if step.action == ActionType.RECEIVE_REQUEST:
            if len(matching) < nth:
                failures.append(
                    f"Step {step.step}: {step.actor} never received {step.type} #{nth} "
                    f"(got: {diameter_actor_names[step.actor]})"
                )
        else:
            answer = matching[nth - 1] if len(matching) >= nth else None
            if answer is None:
                failures.append(
                    f"Step {step.step}: {step.actor} never received a {step.type} "
                    f"(got: {diameter_actor_names[step.actor]})"
                )
            else:
                failures.extend(
                    f"Step {step.step}: {err}" for err in check_avp_assertions(answer, step.assertions)
                )


def _build_call_flow_events(tc: TestCase) -> List[Dict[str, str]]:
    events: List[Dict[str, str]] = []
    default_peer = tc.sut.component or "SUT"
    for step in tc.scenario:
        proto_str = step.protocol.value if hasattr(step.protocol, "value") else str(step.protocol)
        peer = step.destination or default_peer
        if step.action in _RECEIVE_ACTIONS:
            src, dst = peer, step.actor
        else:
            src, dst = step.actor, peer
        events.append({"src": src, "dst": dst, "msg": f"{proto_str} {step.type}"})
    return events


async def execute_scenario_async(
    tc: TestCase,
    report_dir: Path,
    net_mode: str = "port",
    *,
    console: Optional[Console] = None,
    adapter_cls: Type[ModuleSandboxAdapter] = ModuleSandboxAdapter,
    supervisor_cls: Type[ProcessSupervisor] = ProcessSupervisor,
    which_fn: Callable[[str], Optional[str]] = shutil.which,
    sleep_fn: Callable[[float], Any] = asyncio.sleep,
) -> Dict[str, Any]:
    """Execute scenario steps against a real SUT sandbox, spin up emulated peer
    servers, manage subprocess supervision, and collect telemetry."""
    out_console = console or Console()
    report_dir.mkdir(parents=True, exist_ok=True)
    failures: List[str] = []

    out_console.print(f"[bold cyan]1. Allocating network ports (net-mode={net_mode})...[/bold cyan]")
    net_mgr = NetworkManager(mode=net_mode)
    first_sip_action = _first_sip_actions(tc)
    local_ports = _allocate_node_ports(tc, net_mgr, first_sip_action, out_console)

    out_console.print("[bold cyan]2. Compiling protocol test artifacts...[/bold cyan]")
    sipp_dir = report_dir / "sipp"
    compiled_sipp = compile_sipp_scenarios(tc, sipp_dir)
    seagull_dir = report_dir / "seagull"
    compiled_seagull = compile_seagull_scenario(tc, seagull_dir)
    out_console.print(f"   - Compiled {len(compiled_sipp)} SIPp XML scenario(s)")
    out_console.print(f"   - Compiled Seagull scenario: {compiled_seagull.get('scenario', 'N/A')}")

    out_console.print("[bold cyan]3. Initializing packet capture (dumpcap)...[/bold cyan]")
    pcap_file = report_dir / f"{tc.id}_traffic.pcap"
    capture = PacketCapture(output_pcap=pcap_file, interface="lo")

    servers: List[Any] = []
    servers_by_node: Dict[str, Any] = {}
    sut_adapter: Optional[ModuleSandboxAdapter] = None
    sut_ready = True
    sut_log: Optional[str] = None
    component = tc.sut.component if tc.sut.type == SUTType.SINGLE_COMPONENT else None
    supervisor = supervisor_cls()
    sipp_results: Dict[str, Dict[str, Any]] = {}
    diameter_ok = False
    diameter_had_error = False

    try:
        if net_mgr.mode == "netns":
            stuck = [
                n.name for n in tc.topology.emulated_nodes
                if n.type in (ActorType.DIAMETER_SERVER, ActorType.HTTP2_SBA_SERVER) and not is_loopback(n.ip)
            ]
            if stuck:
                raise NetworkError(
                    f"netns mode can't isolate in-process stubs {stuck}; keep them on 127.0.0.1"
                )
        await asyncio.to_thread(
            net_mgr.provision,
            [(n.name, n.ip, n.port) for n in tc.topology.emulated_nodes],
        )
        for cidr in net_mgr.added_aliases:
            out_console.print(f"   - Added alias {cidr} on {net_mgr.interface}")
        for actor, ns in net_mgr.namespaces.items():
            out_console.print(f"   - {actor} isolated in netns {ns} (gateway {net_mgr.gateways[actor]} via {BRIDGE})")
        capture.interface = net_mgr.capture_interfaces
        await capture.start()

        out_console.print("[bold cyan]4. Starting background emulated peer servers...[/bold cyan]")
        servers, servers_by_node = await _start_peer_servers(tc, out_console)

        out_console.print("[bold cyan]5. Starting the SUT sandbox...[/bold cyan]")
        sut_adapter, sut_ready = await _start_sut_sandbox(
            tc, component, report_dir, failures, out_console, adapter_cls
        )

        out_console.print("[bold cyan]6. Executing scenario and supervising processes...[/bold cyan]")
        if not sut_ready:
            out_console.print("   - [bold yellow]Skipping scenario execution because SUT failed to initialize.[/bold yellow]")
        else:
            diameter_servers = [s for s in servers if isinstance(s, AsyncDiameterServer)]
            if sut_adapter and diameter_servers:
                if not await _wait_for_diameter_cer(diameter_servers, sleep_fn):
                    diameter_had_error = True
                    failures.append("SUT never completed CER/CEA with any Diameter peer stub within 30s")

            if await _execute_diameter_requests(
                tc, component, sut_adapter, servers_by_node, failures, out_console, sleep_fn
            ):
                diameter_had_error = True

            dest_host = tc.sut.host or "127.0.0.1"
            dest_port = tc.sut.sip_port or (sut_adapter.spec.sip_port if sut_adapter else None)
            sipp_results = await _run_sipp_actors(
                tc, compiled_sipp, first_sip_action, local_ports, net_mgr, supervisor,
                sipp_dir, dest_host, dest_port, failures, out_console, which_fn, sleep_fn,
            )
    finally:
        out_console.print("[bold cyan]7. Tearing down SUT, peers, and capturing telemetry...[/bold cyan]")

        async def _teardown(label: str, coro) -> None:
            try:
                await coro
            except Exception as e:
                failures.append(f"Teardown: {label} failed: {e!r}")

        await _teardown("SIPp actors", supervisor.terminate_all())
        if sut_adapter:
            await _teardown("SUT sandbox", sut_adapter.stop())
            sut_log = sut_adapter.capture_run_log()
        diameter_actor_names: Dict[str, List[str]] = {
            name: [m.command_name for m in srv.received_messages]
            for name, srv in servers_by_node.items()
            if isinstance(srv, AsyncDiameterServer)
        }
        for name, names in diameter_actor_names.items():
            out_console.print(f"   - [dim]{name} received: {names}[/dim]")
        for srv in servers:
            await _teardown(f"peer server {type(srv).__name__}", srv.stop())
            for err in getattr(srv, "assertion_errors", []):
                failures.append(f"Diameter assertion: {err}")

        failures_before_diameter = len(failures)
        _verify_diameter_steps(tc, servers_by_node, diameter_actor_names, failures)
        diameter_ok = (
            bool(diameter_actor_names)
            and sut_ready
            and not diameter_had_error
            and len(failures) == failures_before_diameter
            and not any(getattr(srv, "assertion_errors", []) for srv in servers)
        )
        await _teardown("packet capture", capture.stop())
        net_err = await asyncio.to_thread(net_mgr.cleanup)
        if net_err:
            failures.append(f"Teardown: network cleanup failed: {net_err}")

    failures.extend(evaluate_verifications(tc, compiled_sipp, sipp_results, diameter_ok, sut_log))

    call_flow_file = report_dir / "call_flow.md"
    call_flow_file.write_text(generate_mermaid_flow(_build_call_flow_events(tc)), encoding="utf-8")

    summary = {
        "test_id": tc.id,
        "title": tc.title,
        "scope": tc.scope.value if hasattr(tc.scope, "value") else str(tc.scope),
        "sut_component": tc.sut.component,
        "status": "PASSED" if not failures else "FAILED",
        "failures": failures,
        "steps_executed": len(tc.scenario),
        "artifacts": {
            "sipp_dir": str(sipp_dir),
            "seagull_dir": str(seagull_dir) if compiled_seagull else None,
            "call_flow": str(call_flow_file),
            "pcap": str(pcap_file) if pcap_file.exists() else None,
        },
    }
    (report_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
