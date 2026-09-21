"""Typer CLI Entry Point for IMS_TEST."""
import asyncio
import json
from pathlib import Path
import shutil
from typing import Any, Dict, List, Optional
import typer
from rich.console import Console

import ims_test
from ims_test.dsl.loader import load_yaml_scenario
from ims_test.dsl.validator import validate_testcase
from ims_test.dsl.models import ActionType, ActorType, ProtocolType, SUTType, TestCase
from ims_test.ai.synthesizer import synthesize_dsl_scenario
from ims_test.ai.rca_engine import run_rca_diagnostic
from ims_test.network.probe import probe_socket
from ims_test.network.manager import NetworkManager
from ims_test.compiler.sipp import compile_sipp_scenarios
from ims_test.compiler.seagull import compile_seagull_scenario
from ims_test.compiler.py_diameter import AsyncDiameterServer
from ims_test.compiler.http2_mock import AsyncHTTP2MockServer
from ims_test.runtime.supervisor import ProcessSupervisor
from ims_test.runtime.sut_adapters.module_sandbox import (
    ModuleSandboxAdapter,
    SANDBOXES,
    DIAMETER_AS_TRIGGER_EXTENSIONS,
    UnknownSandboxError,
)
from ims_test.telemetry.capture import PacketCapture
from ims_test.telemetry.flow_diagram import generate_mermaid_flow

app = typer.Typer(
    name="ims-test",
    help="IMS_TEST - 3GPP IMS/VoLTE/VoNR Test Automation CLI",
    add_completion=False,
)
console = Console()


def version_callback(value: bool):
    if value:
        typer.echo(f"ims-test version: {ims_test.__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        "-v",
        callback=version_callback,
        is_eager=True,
        help="Show ims-test version and exit.",
    ),
):
    """IMS_TEST - 3GPP IMS/VoLTE/VoNR Test Automation CLI."""
    pass


@app.command()
def validate(scenario_path: Path = typer.Argument(..., help="Path to scenario YAML")):
    """Validate a YAML DSL scenario without executing."""
    try:
        tc = load_yaml_scenario(scenario_path)
        errors = validate_testcase(tc)
        if errors:
            console.print(f"[bold red]Validation Errors in {scenario_path}:[/bold red]")
            for err in errors:
                console.print(f"  - {err}")
            raise typer.Exit(code=1)
        console.print(f"[bold green]✓ Scenario '{tc.id}' is Valid![/bold green]")
    except typer.Exit:
        raise
    except Exception as e:
        console.print(f"[bold red]Failed to load scenario:[/bold red] {e}")
        raise typer.Exit(code=1)


@app.command()
def generate(
    prompt: str = typer.Argument(..., help="Natural language description"),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output YAML path"
    ),
):
    """Synthesize a new YAML test scenario from a prompt."""
    yaml_content = synthesize_dsl_scenario(prompt)
    if output:
        output.write_text(yaml_content, encoding="utf-8")
        console.print(f"[bold green]Saved synthesized test case to {output}[/bold green]")
    else:
        console.print(yaml_content)


@app.command()
def rca(report_dir: Path = typer.Argument(..., help="Directory with test run artifacts")):
    """Run 3GPP root-cause analysis on a failed test run directory."""
    diagnostic = run_rca_diagnostic(
        {"status": "FAILED", "failed_assertion": "SIP Timeout", "sut_component": "SUT"},
        [],
    )
    console.print(diagnostic)


@app.command()
def probe(
    host: str = typer.Argument(..., help="Target host/IP to probe"),
    port: int = typer.Argument(..., help="Target TCP port to probe"),
    timeout: float = typer.Option(1.0, "--timeout", "-t", help="Timeout in seconds"),
):
    """Probe if a target socket is reachable."""
    is_open = asyncio.run(probe_socket(host, port, timeout=timeout))
    if is_open:
        console.print(f"[bold green]✓ {host}:{port} is REACHABLE[/bold green]")
    else:
        console.print(f"[bold red]✗ {host}:{port} is UNREACHABLE[/bold red]")
        raise typer.Exit(code=1)


async def execute_scenario_async(tc: TestCase, report_dir: Path) -> Dict[str, Any]:
    """Execute scenario steps against a real SUT sandbox, spin up emulated peer
    servers, manage subprocess supervision, and collect telemetry."""
    report_dir.mkdir(parents=True, exist_ok=True)
    failures: List[str] = []

    console.print("[bold cyan]1. Allocating network ports...[/bold cyan]")
    net_mgr = NetworkManager(mode="port")
    local_ports: Dict[str, int] = {}
    for node in tc.topology.emulated_nodes:
        allocated = net_mgr.allocate_port(node.name, node.port)
        local_ports[node.name] = allocated
        console.print(f"   - Emulated node [bold]{node.name}[/bold] ({node.type.value}): port {allocated}")

    console.print("[bold cyan]2. Compiling protocol test artifacts...[/bold cyan]")
    sipp_dir = report_dir / "sipp"
    compiled_sipp = compile_sipp_scenarios(tc, sipp_dir)
    seagull_dir = report_dir / "seagull"
    compiled_seagull = compile_seagull_scenario(tc, seagull_dir)
    console.print(f"   - Compiled {len(compiled_sipp)} SIPp XML scenario(s)")
    console.print(f"   - Compiled Seagull scenario: {compiled_seagull.get('scenario', 'N/A')}")

    console.print("[bold cyan]3. Initializing packet capture (dumpcap)...[/bold cyan]")
    pcap_file = report_dir / f"{tc.id}_traffic.pcap"
    capture = PacketCapture(output_pcap=pcap_file, interface="lo")
    await capture.start()

    console.print("[bold cyan]4. Starting background emulated peer servers...[/bold cyan]")
    servers = []          # flat list, used for generic stop()/assertion collection
    servers_by_node = {}  # node.name -> server instance, so results can be matched back to a specific actor
    for node in tc.topology.emulated_nodes:
        if node.type == ActorType.DIAMETER_SERVER:
            # freeDiameter validates a ConnectPeer's advertised Origin-Host
            # against the peer name configured for it (e.g. sandbox
            # freeDiameter.conf's `ConnectPeer = "hss.mmtel.test" {...}`) --
            # answering CER/CEA with the class default identity here silently
            # fails that check and the SUT never routes application traffic
            # to this peer, even though the base TCP/CER exchange "succeeds".
            diameter_kwargs: Dict[str, Any] = {}
            if node.identity:
                diameter_kwargs["origin_host"] = node.identity
                diameter_kwargs["origin_realm"] = (
                    node.identity.split(".", 1)[1] if "." in node.identity else node.identity
                )
            d_srv = AsyncDiameterServer(host=node.ip, port=node.port, test_case=tc, **diameter_kwargs)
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

    # The SUT is a real per-module FreeSWITCH sandbox (tests/fs_sandbox), not a
    # simulated actor -- it must come up *after* any Diameter/HTTP2 peer stubs
    # it dials out to at boot (e.g. mod_diameter's ConnectPeer), and it needs
    # its own conf tree's seeding (certs, SQLite cfg/NA db) that only that
    # module's start_fs.sh knows how to do. mod_mrf/mod_mgcf_mgw have no
    # sandbox yet, so those scenarios fail loudly here rather than silently
    # doing nothing.
    console.print("[bold cyan]5. Starting the SUT sandbox...[/bold cyan]")
    sut_adapter: Optional[ModuleSandboxAdapter] = None
    component = tc.sut.component if tc.sut.type == SUTType.SINGLE_COMPONENT else None
    if component and component in SANDBOXES:
        sut_adapter = ModuleSandboxAdapter(component)
        try:
            await sut_adapter.start()
            console.print(f"   - {component} sandbox up (ESL port {sut_adapter.spec.esl_port})")
        except Exception as e:
            failures.append(f"SUT sandbox failed to start: {e}")
            console.print(f"   - [bold red]SUT sandbox failed to start: {e}[/bold red]")
            sut_adapter = None
    elif component:
        msg = (
            f"No tests/fs_sandbox exists yet for sut.component={component!r}; "
            f"cannot execute against a real SUT (validate/dry-run only)."
        )
        failures.append(msg)
        console.print(f"   - [bold yellow]{msg}[/bold yellow]")
    else:
        console.print("   - [dim]COMPOSITE_NODES / no sut.component: no module sandbox to launch.[/dim]")

    console.print("[bold cyan]6. Executing scenario and supervising processes...[/bold cyan]")
    supervisor = ProcessSupervisor()
    sipp_results: Dict[str, Dict[str, Any]] = {}
    try:
        # Any SUT that dials out to a Diameter peer stub at boot (mod_diameter
        # itself, but also mod_mmtel -- mmtel_inbound does its own Sh/Ro Diameter
        # dips) needs that CER/CEA handshake to finish before it's told to do
        # anything that would trigger a request, or the request goes nowhere
        # (local 3002) or the SUT falls back to its own "HSS unreachable"
        # policy (e.g. mmtel's on-hss-failure=continue serving an empty
        # profile, silently skipping the very diversion/barring logic a
        # scenario is trying to exercise). Poll for a real CER having arrived
        # instead of guessing how long the handshake takes.
        diameter_servers = [s for s in servers if isinstance(s, AsyncDiameterServer)]
        if sut_adapter and diameter_servers:
            for _ in range(60):
                if any(m.cmd_code == 257 for s in diameter_servers for m in s.received_messages):
                    # The stub receiving CER only proves the handshake
                    # started; the SUT still has to receive and process
                    # our CEA reply and mark the peer routable in its own
                    # table before a request sent moments later would
                    # find it. That round trip is normally fast but not
                    # zero -- give it a beat. This system has shown up to
                    # several extra seconds of slack under sustained load
                    # (see mod_diameter's own run_integration.sh fix for the
                    # identical race), so the margin here is generous on
                    # purpose rather than the bare minimum observed once.
                    await asyncio.sleep(8)
                    break
                await asyncio.sleep(0.5)
            else:
                failures.append("SUT never completed CER/CEA with any Diameter peer stub within 30s")

        # Steps where "sut" is the actor sending a DIAMETER request have no
        # network target to compile a SIPp/Diameter client for -- the real
        # SUT has to be told to originate. mod_diameter's sandbox has no SIP
        # profile at all (see module_sandbox.py), so the only real trigger is
        # the same ESL "originate" its own bash harness uses.
        if sut_adapter and component == "DIAMETER_AS":
            for step in tc.scenario:
                if (
                    step.actor == "sut"
                    and step.protocol == ProtocolType.DIAMETER
                    and step.action == ActionType.SEND_REQUEST
                ):
                    ext = DIAMETER_AS_TRIGGER_EXTENSIONS.get(step.type.upper())
                    if not ext:
                        failures.append(f"Step {step.step}: no known dialplan trigger for DIAMETER {step.type}")
                        continue
                    # originate needs a second arg naming what runs on the
                    # *originating* leg; &park() matches every module's own
                    # run_integration.sh ("originate loopback/$1/default &park()").
                    # No shell is involved here (subprocess_exec, not a shell
                    # pipeline), so unlike the bash harness this needs no quoting
                    # around &park() -- quotes would just become literal characters
                    # in the single argv element fs_cli -x receives.
                    out = await sut_adapter.fs_cli(f"originate loopback/{ext}/default &park()")
                    console.print(f"   - Triggered sut DIAMETER {step.type} via extension {ext}: {out.strip()[:80]}")
                    # -ERR NORMAL_CLEARING is the expected outcome: the
                    # dialplan extension runs diameter_request as its only
                    # action, so the loopback B-leg hangs up right after --
                    # every module's own run_integration.sh ignores
                    # originate's exit status here for the same reason. Only
                    # a malformed-command usage error is a real trigger failure.
                    if "-USAGE" in out:
                        failures.append(f"Step {step.step}: originate loopback/{ext}/default failed: {out.strip()}")
                    await asyncio.sleep(1)  # let the dialplan action + diameter_request actually run

                # The inverse direction: an emulated DIAMETER_SERVER node
                # proactively pushing a request to the SUT (e.g. an Sh PNR),
                # rather than the SUT calling out. AsyncDiameterServer only
                # responds to what it's sent by default; send_request() is
                # the explicit opposite.
                elif (
                    step.actor in servers_by_node
                    and isinstance(servers_by_node[step.actor], AsyncDiameterServer)
                    and step.protocol == ProtocolType.DIAMETER
                    and step.action == ActionType.SEND_REQUEST
                ):
                    sent = await servers_by_node[step.actor].send_request(step.type, step.avps)
                    if not sent:
                        failures.append(f"Step {step.step}: {step.actor} has no connected peer to send {step.type} to")
                    console.print(f"   - {step.actor} sent {step.type} to the SUT")

        sipp_bin = shutil.which("sipp")
        dest_host = tc.sut.host or "127.0.0.1"
        dest_port = tc.sut.sip_port or (sut_adapter.spec.sip_port if sut_adapter else None)
        # An actor whose *first* SIP step is a receive plays a UAS role: the
        # SUT dials out to it (e.g. atcf_inbound forwarding to a hardcoded
        # gateway target), not the other way around. NetworkManager("port")
        # always reassigns actors to sequential ephemeral ports regardless of
        # the topology's declared port, which is fine for a dialing-out
        # client (its source port is arbitrary) but fatal for a UAS actor --
        # the SUT's gateway config is hardcoded to a specific port, so this
        # stub has to actually listen there, not on whatever NetworkManager
        # picked. Launch those in sipp server/UAS mode (-p <declared port>,
        # no destination) instead of dialing the SUT.
        node_by_name = {n.name: n for n in tc.topology.emulated_nodes}
        first_sip_action: Dict[str, ActionType] = {}
        for step in tc.scenario:
            if step.protocol == ProtocolType.SIP and step.actor not in first_sip_action:
                first_sip_action[step.actor] = step.action
        if sipp_bin and compiled_sipp:
            if dest_port is None:
                console.print(
                    "   - [dim]sut has no SIP port configured (e.g. DIAMETER_AS); skipping SIP actor launch.[/dim]"
                )
            else:
                # UAS actors (the SUT dials them) have to be listening before
                # any client actor dials the SUT, or the SUT's own outbound
                # call races an actor that isn't bound yet -- sort UAS first
                # regardless of compiled_sipp's iteration order (it comes
                # from a set, so is not itself deterministic).
                ordered_actors = sorted(
                    compiled_sipp.items(),
                    key=lambda kv: 0 if first_sip_action.get(kv[0]) in (
                        ActionType.RECEIVE_REQUEST, ActionType.RECEIVE_RESPONSE,
                    ) else 1,
                )
                for actor, xml_path in ordered_actors:
                    is_uas = first_sip_action.get(actor) in (
                        ActionType.RECEIVE_REQUEST,
                        ActionType.RECEIVE_RESPONSE,
                    )
                    if is_uas:
                        node = node_by_name.get(actor)
                        listen_port = node.port if node else local_ports.get(actor, 0)
                        cmd = [
                            sipp_bin, "-sf", str(xml_path),
                            "-i", node.ip if node else "127.0.0.1",
                            "-p", str(listen_port), "-m", "1", "-timeout", f"{tc.timeout_seconds}s",
                            "-timeout_error", "-nostdin", "-trace_err",
                            "-error_file", str(sipp_dir / f"{actor}_errors.log"),
                        ]
                        proc = await supervisor.spawn_daemon(actor, cmd)
                        console.print(f"   - Spawned SIPp actor [bold]{actor}[/bold] (UAS) listening on {listen_port}")
                        await asyncio.sleep(0.5)  # let it bind before a client actor dials the SUT
                    else:
                        lp = local_ports.get(actor, 0)
                        cmd = [
                            sipp_bin, "-sf", str(xml_path), f"{dest_host}:{dest_port}",
                            "-p", str(lp), "-m", "1", "-timeout", f"{tc.timeout_seconds}s",
                            "-timeout_error", "-nostdin", "-trace_err",
                            "-error_file", str(sipp_dir / f"{actor}_errors.log"),
                        ]
                        proc = await supervisor.spawn_daemon(actor, cmd)
                        console.print(f"   - Spawned SIPp actor [bold]{actor}[/bold] -p {lp} -> {dest_host}:{dest_port}")
                    sipp_results[actor] = {"proc": proc}

        # Wait for every spawned SIPp actor to actually finish the call
        # (or hit -timeout_error), instead of a fixed sleep that tears
        # everything down before the SUT has had a chance to respond.
        for actor, info in sipp_results.items():
            proc = info["proc"]
            try:
                await asyncio.wait_for(proc.wait(), timeout=tc.timeout_seconds + 5)
                info["returncode"] = proc.returncode
                if proc.returncode != 0:
                    stderr = (await proc.stderr.read()).decode(errors="replace") if proc.stderr else ""
                    failures.append(f"SIPp actor {actor} exited {proc.returncode}: {stderr[-500:]}")
            except asyncio.TimeoutError:
                proc.kill()
                info["returncode"] = None
                failures.append(f"SIPp actor {actor} did not complete within {tc.timeout_seconds + 5}s")
    finally:
        console.print("[bold cyan]7. Tearing down SUT, peers, and capturing telemetry...[/bold cyan]")
        await supervisor.terminate_all()
        if sut_adapter:
            await sut_adapter.stop()
        diameter_actor_names: Dict[str, List[str]] = {
            name: [m.command_name for m in srv.received_messages]
            for name, srv in servers_by_node.items()
            if isinstance(srv, AsyncDiameterServer)
        }
        for name, names in diameter_actor_names.items():
            console.print(f"   - [dim]{name} received: {names}[/dim]")
        for srv in servers:
            await srv.stop()
            for err in getattr(srv, "assertion_errors", []):
                failures.append(f"Diameter assertion: {err}")

        # A stub that never receives the request a scenario step expects
        # otherwise reports PASSED with an empty, silently-do-nothing run
        # (no assertion fires because _match_scenario_response is never
        # called at all when nothing arrives) -- verify every expected
        # DIAMETER receive actually happened.
        for step in tc.scenario:
            if (
                step.protocol == ProtocolType.DIAMETER
                and step.action == ActionType.RECEIVE_REQUEST
                and step.actor in diameter_actor_names
            ):
                if step.type.upper() not in diameter_actor_names[step.actor]:
                    failures.append(
                        f"Step {step.step}: {step.actor} never received a {step.type} "
                        f"(got: {diameter_actor_names[step.actor]})"
                    )
        await capture.stop()
        net_mgr.cleanup()

    # Generate telemetry & sequence call flow
    events = []
    for step in tc.scenario:
        proto_str = step.protocol.value if hasattr(step.protocol, "value") else str(step.protocol)
        events.append({
            "src": step.actor,
            "dst": step.destination or (tc.sut.component or "SUT"),
            "msg": f"{proto_str} {step.type}",
        })
    call_flow_mermaid = generate_mermaid_flow(events)
    call_flow_file = report_dir / "call_flow.md"
    call_flow_file.write_text(call_flow_mermaid, encoding="utf-8")

    summary = {
        "test_id": tc.id,
        "title": tc.title,
        "scope": tc.scope.value if hasattr(tc.scope, "value") else str(tc.scope),
        "status": "PASSED" if not failures else "FAILED",
        "failures": failures,
        "steps_executed": len(tc.scenario),
        "artifacts": {
            "sipp_dir": str(sipp_dir),
            "seagull_dir": str(seagull_dir),
            "call_flow": str(call_flow_file),
            "pcap": str(pcap_file) if pcap_file.exists() else None,
        },
    }
    summary_file = report_dir / "summary.json"
    summary_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return summary


@app.command()
def run(
    scenario_path: Path = typer.Argument(..., help="Path to scenario YAML"),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Validate and prepare scenario without execution"
    ),
    report_dir: Optional[Path] = typer.Option(
        None, "--report-dir", "-r", help="Directory to store test artifacts and reports"
    ),
):
    """Run an IMS test scenario."""
    try:
        tc = load_yaml_scenario(scenario_path)
        errors = validate_testcase(tc)
        if errors:
            console.print(f"[bold red]Validation Errors in {scenario_path}:[/bold red]")
            for err in errors:
                console.print(f"  - {err}")
            raise typer.Exit(code=1)
        console.print(f"[bold green]Loaded scenario '{tc.id}': {tc.title}[/bold green]")
        if dry_run:
            console.print("[yellow]Dry-run mode: scenario validated and ready.[/yellow]")
            return

        out_report_dir = report_dir or Path(f"./reports/{tc.id}")
        console.print(f"[bold cyan]Running scenario '{tc.id}'...[/bold cyan]")
        summary = asyncio.run(execute_scenario_async(tc, out_report_dir))
        console.print(f"[bold green]Report and artifacts saved to: {out_report_dir}[/bold green]")
        if summary["status"] == "PASSED":
            console.print(f"[bold green]✓ Scenario '{tc.id}' PASSED[/bold green]")
        else:
            console.print(f"[bold red]✗ Scenario '{tc.id}' FAILED[/bold red]")
            for f in summary["failures"]:
                console.print(f"  - {f}")
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except Exception as e:
        console.print(f"[bold red]Failed to execute scenario:[/bold red] {e}")
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
