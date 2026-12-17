"""`canvas-mcp index --course ID`: build the search index for one course. Imports nothing
heavy at module level, so `__main__` can import it for every command."""

import argparse
import logging
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager

from canvas_mcp.config import Settings


def add_parser(sub: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    index = sub.add_parser("index", help="Index one course for search")
    index.add_argument("--course", required=True, help="Canvas course id to index")
    index.add_argument(
        "--rebuild",
        action="store_true",
        help="Discard the whole index, every course, and build this course from scratch",
    )
    index.add_argument("--limit", type=int, default=1000, help="Stop after this many items")
    index.add_argument("--no-web", action="store_true", help="Don't follow external links")


def run(args: argparse.Namespace, settings: Settings) -> int:
    """Exit code for the process."""
    from canvas_mcp.index.build import index_course
    from canvas_mcp.index.manifest import IndexMismatchError

    course_settings = settings.model_copy(update={"course_id": args.course})
    web = "off" if args.no_web else "on"
    print(f"indexing course {args.course} (limit {args.limit}, web {web})", file=sys.stderr)
    started = time.monotonic()

    try:
        with _progress_to_stderr():
            report = index_course(
                course_settings, rebuild=args.rebuild, limit=args.limit, follow_web=not args.no_web
            )
    except IndexMismatchError as error:
        print(f"canvas-mcp index: {error}", file=sys.stderr)
        return 1

    print(
        f"indexed course {args.course}: {report.items} items, {report.chunks} chunks, "
        f"{len(report.skipped)} skipped ({_duration(time.monotonic() - started)})"
    )
    return 0


@contextmanager
def _progress_to_stderr() -> Generator[None, None, None]:
    """Print build.py's progress lines, and only those: other loggers (httpx logs every
    request at INFO) stay quiet. The handler is removed afterwards."""
    logger = logging.getLogger("canvas_mcp.index.build")
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(message)s"))
    level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    try:
        yield
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
        logger.propagate = True


def _duration(seconds: float) -> str:
    """41 s, or 2 min 41 s."""
    minutes, rest = divmod(round(seconds), 60)
    return f"{minutes} min {rest} s" if minutes else f"{rest} s"
