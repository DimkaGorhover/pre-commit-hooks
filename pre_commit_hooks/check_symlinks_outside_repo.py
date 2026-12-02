from __future__ import annotations

import csv
import os
import sys

import click

from pre_commit_hooks.util import is_ai_agent, project_dir


def _echo(rows: list[tuple[str, str]], fmt: str) -> None:
    if fmt == "csv":
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(("file", "target"))
        writer.writerows(rows)
    else:
        for filename, target in rows:
            click.echo(f"{filename}: points outside repo -> {target}")


@click.command()
@click.option(
    "--format",
    "fmt",
    type=click.Choice(("plain", "csv")),
    default=lambda: "csv" if is_ai_agent() else "plain",
    help="Output format. Default: csv inside an AI agent, plain otherwise.",
)
@click.argument("filenames", nargs=-1)
def main(fmt: str, filenames: tuple[str, ...]) -> int:
    """Checks for symlinks pointing outside the repo root."""
    root = os.path.realpath(project_dir())
    rows = []
    for filename in filenames:
        if not os.path.islink(filename):
            continue
        # non-strict realpath: also resolves broken links and link chains
        target = os.path.realpath(filename)
        try:
            outside = os.path.commonpath([root, target]) != root
        except ValueError:  # Windows: target on another drive
            outside = True
        if outside:
            rows.append((filename, os.readlink(filename)))
    if rows:
        _echo(rows, fmt)
    sys.exit(1 if rows else 0)


if __name__ == "__main__":
    main()
