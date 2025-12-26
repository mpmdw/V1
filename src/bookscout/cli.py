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
        help="Actually load the model to verify it works (slow).",
    ),
) -> None:
    """Check system health: data files, model availability."""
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
        table.add_row("books.json", "[yellow]NOT FOUND[/yellow]", "Will be created in Phase 2")

    # Check publishers.json
    if settings.publishers_path.exists():
        table.add_row("publishers.json", "[green]OK[/green]", str(settings.publishers_path))
    else:
        table.add_row(
            "publishers.json", "[yellow]NOT FOUND[/yellow]", "Will be created in Phase 2"
        )

    # Check logs directory
    if settings.logs_dir.exists():
        table.add_row("Logs directory", "[green]OK[/green]", str(settings.logs_dir))
    else:
        table.add_row("Logs directory", "[yellow]MISSING[/yellow]", "Will be created on first use")

    # Check model
    import torch

    cuda_available = torch.cuda.is_available()
    mps_available = hasattr(torch, "mps") and torch.backends.mps.is_available()

    if cuda_available:
        device_info = "CUDA available"
    elif mps_available:
        device_info = "MPS (Apple Silicon) available"
    else:
        device_info = "CPU only"

    table.add_row("PyTorch", "[green]OK[/green]", device_info)
    table.add_row("Model ID", "[blue]CONFIG[/blue]", settings.model_id)

    if load_model:
        console.print("\n[yellow]Loading model (this may take a while)...[/yellow]")
        try:
            from bookscout.models import get_vlm_client

            client = get_vlm_client()
            client.load()
            health_info = client.health_check()
            table.add_row(
                "Model loaded",
                "[green]OK[/green]",
                f"Device: {health_info.get('actual_device', 'unknown')}",
            )
        except Exception as e:
            table.add_row("Model loaded", "[red]FAILED[/red]", str(e)[:50])
            all_ok = False
    else:
        table.add_row(
            "Model loaded", "[yellow]SKIPPED[/yellow]", "Use --load-model to test"
        )

    console.print(table)

    if all_ok:
        console.print("\n[green]All checks passed![/green]")
    else:
        console.print("\n[red]Some checks failed.[/red]")
        raise typer.Exit(1)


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

    # Placeholder - will be implemented in Phase 5
    console.print("[yellow]Identify command not yet implemented.[/yellow]")
    console.print(f"Image: {image}")
    console.print(f"Verbose: {verbose}")
    console.print(f"JSON: {json_output}")


@app.command()
def extract(
    image: Path = typer.Argument(..., help="Path to copyright page image."),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON."),
) -> None:
    """Extract fields from copyright page (debugging tool)."""
    if not image.exists():
        console.print(f"[red]Error: Image not found: {image}[/red]")
        raise typer.Exit(1)

    # Placeholder - will be implemented in Phase 3
    console.print("[yellow]Extract command not yet implemented.[/yellow]")
    console.print(f"Image: {image}")


if __name__ == "__main__":
    app()
