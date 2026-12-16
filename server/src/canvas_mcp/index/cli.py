"""`canvas-mcp index`: build the search index. Imports nothing heavy at module level, so
`__main__` can import it for every command."""

import argparse
import sys

from canvas_mcp.config import Settings


def add_parser(sub: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    index = sub.add_parser("index", help="Build or update the search index")
    index.add_argument(
        "--rebuild", action="store_true", help="Discard the existing index and build from scratch"
    )


def run(args: argparse.Namespace, settings: Settings) -> int:
    """Exit code for the process."""
    print("canvas-mcp index: not built yet (docs/design/search-plan.md, step 3)", file=sys.stderr)
    return 1
