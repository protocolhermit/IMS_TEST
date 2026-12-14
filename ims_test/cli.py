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

"""Typer CLI Entry Point for IMS_TEST."""
import asyncio
import json
from pathlib import Path
import shutil
from typing import Any, Dict, Optional
import typer
from rich.console import Console

import ims_test
from ims_test.dsl.loader import load_yaml_scenario
from ims_test.dsl.validator import validate_testcase
from ims_test.dsl.models import TestCase
from ims_test.ai.synthesizer import synthesize_dsl_scenario
from ims_test.ai.rca_engine import run_rca_diagnostic
from ims_test.network.probe import probe_socket
from ims_test.network.manager import MODES as NET_MODES
from ims_test.runtime.runner import (
    evaluate_verifications as _evaluate_verifications,
    execute_scenario_async as _run_scenario_async,
)
from ims_test.runtime.supervisor import ProcessSupervisor
from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter

app = typer.Typer(
    name="ims-test",
    help="IMS_TEST - 3GPP IMS/VoLTE/VoNR Test Automation CLI",
    add_completion=False,
)
console = Console()


async def execute_scenario_async(tc: TestCase, report_dir: Path, net_mode: str = "port") -> Dict[str, Any]:
    """Delegate scenario execution to the runtime runner using CLI console and hooks."""
    return await _run_scenario_async(
        tc,
        report_dir,
        net_mode=net_mode,
        console=console,
        adapter_cls=ModuleSandboxAdapter,
        supervisor_cls=ProcessSupervisor,
        which_fn=shutil.which,
        sleep_fn=asyncio.sleep,
    )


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
    # ponytail: no LLM provider is wired up yet -- say so instead of implying the prompt was used
    typer.echo("note: offline template only; the prompt is not used yet (no LLM provider wired up)", err=True)
    yaml_content = synthesize_dsl_scenario(prompt)
    if output:
        output.write_text(yaml_content, encoding="utf-8")
        console.print(f"[bold green]Saved synthesized test case to {output}[/bold green]")
    else:
        console.print(yaml_content)


@app.command()
def rca(report_dir: Path = typer.Argument(..., help="Directory with test run artifacts")):
    """Run 3GPP root-cause analysis on a test run directory (reads its summary.json)."""
    summary_file = report_dir / "summary.json"
    try:
        summary = json.loads(summary_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        console.print(f"[bold red]No readable run summary at {summary_file}:[/bold red] {e}")
        raise typer.Exit(code=1)
    failures = summary.get("failures") or []
    diagnostic = run_rca_diagnostic(
        {
            "status": summary.get("status", "UNKNOWN"),
            "failed_assertion": "; ".join(failures) if failures else "No failures recorded",
            "sut_component": summary.get("sut_component") or "SUT",
        },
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


@app.command()
def run(
    scenario_path: Path = typer.Argument(..., help="Path to scenario YAML"),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Validate and prepare scenario without execution"
    ),
    report_dir: Optional[Path] = typer.Option(
        None, "--report-dir", "-r", help="Directory to store test artifacts and reports"
    ),
    net_mode: str = typer.Option(
        "port", "--net-mode", envvar="IMS_NET_MODE",
        help="Network isolation: port (rootless, ports >= 20000), alias (declared ip:port, IPs added to lo; root) or netns (non-loopback actors in their own namespaces on bridge ims-br0; root)",
    ),
):
    """Run an IMS test scenario."""
    if net_mode not in NET_MODES:
        console.print(f"[bold red]Unsupported --net-mode {net_mode!r}; choose one of: {', '.join(NET_MODES)}[/bold red]")
        raise typer.Exit(code=2)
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
        summary = asyncio.run(execute_scenario_async(tc, out_report_dir, net_mode=net_mode))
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
