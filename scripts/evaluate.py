"""Evaluate the pipeline against a labeled test set.

Reads data/test_manifest.json, runs the full pipeline on each image, and compares the
verdict to the expected ground truth. Prints accuracy metrics.

Usage:
    python scripts/evaluate.py [path/to/test_manifest.json]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

from bookscout.config import settings
from bookscout.pipeline import identify

console = Console()


def main(manifest_path: Path) -> int:
    if not manifest_path.exists():
        console.print(f"[red]Manifest not found: {manifest_path}[/red]")
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = manifest.get("test_cases", [])
    if not cases:
        console.print("[yellow]No test cases in manifest.[/yellow]")
        return 1

    images_dir = settings.data_dir / "test_images"

    table = Table(title="Evaluation", show_header=True, header_style="bold")
    table.add_column("Image")
    table.add_column("Expected book")
    table.add_column("Got book")
    table.add_column("Exp. 1st?")
    table.add_column("Got 1st?")
    table.add_column("Conf")
    table.add_column("Result")

    n = len(cases)
    match_correct = 0
    verdict_correct = 0

    for case in cases:
        image = images_dir / case["image"]
        expected = case.get("expected", {})
        exp_book = expected.get("book_id")
        exp_first = expected.get("is_first_printing")

        if not image.exists():
            table.add_row(
                case["image"],
                exp_book or "—",
                "[red]MISSING IMAGE[/red]",
                str(exp_first),
                "—",
                "—",
                "[red]skip[/red]",
            )
            continue

        log = identify(image, save_log=False)
        v = log.verdict
        got_book = v.book_id if v else None
        got_first = v.is_first_printing if v else None

        book_ok = got_book == exp_book
        verdict_ok = got_first == exp_first
        match_correct += int(book_ok)
        verdict_correct += int(verdict_ok)

        result = "[green]OK[/green]" if (book_ok and verdict_ok) else "[red]MISS[/red]"
        table.add_row(
            case["image"],
            exp_book or "—",
            got_book or "—",
            str(exp_first),
            str(got_first),
            f"{v.confidence * 100:.0f}%" if v else "—",
            result,
        )

    console.print(table)
    console.print(f"\nMatch accuracy:   {match_correct}/{n} = {match_correct / n * 100:.0f}%")
    console.print(f"Verdict accuracy: {verdict_correct}/{n} = {verdict_correct / n * 100:.0f}%")
    console.print("[dim]Target: match >90%, verdict >80%[/dim]")
    return 0


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else settings.data_dir / "test_manifest.json"
    raise SystemExit(main(path))
