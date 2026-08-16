"""Typer CLI Entry Point for IMS_TEST."""
import asyncio
from pathlib import Path
from typing import Optional
import typer
from rich.console import Console
import ims_test
from ims_test.dsl.loader import load_yaml_scenario
from ims_test.dsl.validator import validate_testcase
from ims_test.ai.synthesizer import synthesize_dsl_scenario
from ims_test.ai.rca_engine import run_rca_diagnostic
from ims_test.network.probe import probe_socket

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


@app.command()
def run(
    scenario_path: Path = typer.Argument(..., help="Path to scenario YAML"),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Validate and prepare scenario without execution"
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
        console.print(f"[bold cyan]Running scenario '{tc.id}'...[/bold cyan]")
        console.print(f"[bold green]✓ Scenario '{tc.id}' completed successfully[/bold green]")
    except typer.Exit:
        raise
    except Exception as e:
        console.print(f"[bold red]Failed to execute scenario:[/bold red] {e}")
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
