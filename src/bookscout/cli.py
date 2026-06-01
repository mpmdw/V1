"""BookScout CLI interface."""

from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from bookscout import __version__
from bookscout.config import settings

app = typer.Typer(
    name="bookscout",
    help="Identify rare book first editions from copyright page images.",
    no_args_is_help=True,
)
console = Console()


def version_callback(value: bool) -> None:
    if value:
        console.print(f"BookScout v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool | None = typer.Option(
        None,
        "--version",
        "-V",
        callback=version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """BookScout: Identify rare book first editions."""
    pass


@app.command()
def health(
    load_model: bool = typer.Option(
        False,
        "--load-model",
        "-m",
        help="Actually initialize the model backend to verify it works.",
    ),
) -> None:
    """Check system health: data files, model backend availability."""
    console.print(Panel.fit("[bold]BookScout Health Check[/bold]"))

    table = Table(show_header=True, header_style="bold")
    table.add_column("Component")
    table.add_column("Status")
    table.add_column("Details")

    all_ok = True

    # Check data directory
    if settings.data_dir.exists():
        table.add_row("Data directory", "[green]OK[/green]", str(settings.data_dir))
    else:
        table.add_row("Data directory", "[red]MISSING[/red]", str(settings.data_dir))
        all_ok = False

    # Check books.json
    if settings.books_path.exists():
        table.add_row("books.json", "[green]OK[/green]", str(settings.books_path))
    else:
        table.add_row("books.json", "[red]NOT FOUND[/red]", str(settings.books_path))
        all_ok = False

    # Check publishers.json
    if settings.publishers_path.exists():
        table.add_row("publishers.json", "[green]OK[/green]", str(settings.publishers_path))
    else:
        table.add_row("publishers.json", "[red]NOT FOUND[/red]", str(settings.publishers_path))
        all_ok = False

    # Check logs directory
    if settings.logs_dir.exists():
        table.add_row("Logs directory", "[green]OK[/green]", str(settings.logs_dir))
    else:
        table.add_row("Logs directory", "[yellow]MISSING[/yellow]", "Will be created on first use")

    # Check model backend
    table.add_row("Backend", "[blue]CONFIG[/blue]", settings.backend)
    table.add_row("Model ID", "[blue]CONFIG[/blue]", settings.model_id)

    if settings.backend == "anthropic":
        if settings.anthropic_api_key:
            table.add_row("Anthropic key", "[green]OK[/green]", "set")
        else:
            table.add_row(
                "Anthropic key",
                "[red]MISSING[/red]",
                "Set ANTHROPIC_API_KEY in env or .env",
            )
            all_ok = False
    elif settings.backend == "openrouter":
        if settings.openrouter_api_key:
            table.add_row("OpenRouter key", "[green]OK[/green]", "set")
        else:
            table.add_row(
                "OpenRouter key",
                "[red]MISSING[/red]",
                "Set OPENROUTER_API_KEY in env or .env",
            )
            all_ok = False

    if load_model:
        console.print("\n[yellow]Initializing model backend...[/yellow]")
        try:
            from bookscout.models import get_vlm_client

            client = get_vlm_client()
            client.load()
            info = client.health_check()
            detail = info.get("actual_device") or info.get("base_url") or "ready"
            table.add_row("Model backend", "[green]OK[/green]", str(detail))
        except Exception as e:
            table.add_row("Model backend", "[red]FAILED[/red]", str(e)[:60])
            all_ok = False
    else:
        table.add_row("Model backend", "[yellow]SKIPPED[/yellow]", "Use --load-model to test")

    console.print(table)

    if all_ok:
        console.print("\n[green]All checks passed![/green]")
    else:
        console.print("\n[red]Some checks failed.[/red]")
        raise typer.Exit(1)


def _format_value_range(vr) -> str:
    if not vr:
        return "—"
    return f"${vr[0]:,} – ${vr[1]:,}"


def _render_verdict(log, verbose: bool) -> None:
    """Pretty-print a verdict (and optionally rule/timing detail) from a ProcessingLog."""
    v = log.verdict
    if v is None:
        console.print("[red]No verdict produced.[/red]")
        return

    # Status line + color
    if v.is_first_edition is True:
        status, color = "First Edition ✓", "green"
    elif v.is_first_edition is False:
        status, color = "Not a first edition ✗", "red"
    else:
        status, color = "Inconclusive", "yellow"

    heading = f"{v.title or 'Unknown title'}"
    if v.author:
        heading += f" by {v.author}"
    console.print(Panel.fit(f"[bold]{heading}[/bold]"))

    table = Table(show_header=False)
    table.add_column("Field", style="bold")
    table.add_column("Value")
    table.add_row("Publisher", v.publisher or "—")
    table.add_row("Year", str(v.year) if v.year else "—")
    table.add_row("Verdict", f"[{color}]{status}[/{color}]")
    table.add_row("Confidence", f"{v.confidence * 100:.0f}%")
    table.add_row("Est. value", _format_value_range(v.value_range))
    console.print(table)

    console.print(f"\n{v.explanation}")

    if v.rules_passed:
        for r in v.rules_passed:
            console.print(f"  [green]✓[/green] {r}")
    if v.rules_failed:
        for r in v.rules_failed:
            console.print(f"  [red]✗[/red] {r}")
    if v.warnings:
        for w in v.warnings:
            console.print(f"  [yellow]![/yellow] {w}")

    if verbose:
        console.print("\n[dim]Rule detail:[/dim]")
        for r in log.rules:
            mark = "[green]PASS[/green]" if r.passed else "[red]FAIL[/red]"
            console.print(f"  {mark} {r.explanation}")
        console.print("\n[dim]Timing:[/dim]")
        for stage, ms in log.timing_ms.items():
            console.print(f"  {stage}: {ms:.0f} ms")
        console.print(f"\n[dim]Log: logs/{log.log_id}.json[/dim]")


@app.command()
def identify(
    image: Path = typer.Argument(..., help="Path to copyright page image."),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed output."),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON."),
    no_log: bool = typer.Option(False, "--no-log", help="Skip saving log file."),
) -> None:
    """Identify a book from its copyright page image."""
    if not image.exists():
        console.print(f"[red]Error: Image not found: {image}[/red]")
        raise typer.Exit(1)

    from bookscout.pipeline import identify as run_pipeline

    log = run_pipeline(image, save_log=not no_log)

    if json_output:
        console.print_json(log.verdict.model_dump_json() if log.verdict else "{}")
        return

    _render_verdict(log, verbose=verbose)


@app.command()
def extract(
    image: Path = typer.Argument(..., help="Path to copyright page image."),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON."),
) -> None:
    """Extract fields from copyright page (debugging tool)."""
    if not image.exists():
        console.print(f"[red]Error: Image not found: {image}[/red]")
        raise typer.Exit(1)

    from bookscout.extraction import extract as run_extract

    result = run_extract(image)

    if not result.success:
        console.print(f"[red]Extraction failed:[/red] {result.error}")
        raise typer.Exit(1)

    if json_output:
        console.print_json(result.extraction.model_dump_json())
        return

    data = result.extraction.model_dump()
    table = Table(show_header=True, header_style="bold")
    table.add_column("Field")
    table.add_column("Value")
    for key, value in data.items():
        if key == "raw_text":
            continue
        table.add_row(key, "—" if value in (None, [], "") else str(value))
    console.print(table)
    console.print(f"\n[dim]Extracted in {result.extraction_time_ms:.0f} ms[/dim]")


if __name__ == "__main__":
    app()
