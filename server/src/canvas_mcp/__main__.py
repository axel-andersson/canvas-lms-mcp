"""CLI: `canvas-mcp serve`, `index`, `check` and `dump`."""

import argparse

from canvas_mcp.config import COMPONENTS, Settings
from canvas_mcp.index import cli as index_cli


def main() -> None:
    args = _build_parser().parse_args()
    settings = Settings()  # type: ignore[call-arg]

    if args.command == "serve":
        _serve(args, settings)
    elif args.command == "index":
        raise SystemExit(index_cli.run(args, settings))
    elif args.command == "check":
        raise SystemExit(_check(args, settings))
    elif args.command == "dump":
        _dump(args, settings)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="canvas-mcp")
    subcommands = parser.add_subparsers(dest="command", required=True)
    _add_serve_parser(subcommands)
    index_cli.add_parser(subcommands)
    _add_check_parser(subcommands)
    _add_dump_parser(subcommands)
    return parser


def _add_serve_parser(subcommands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    serve = subcommands.add_parser("serve", help="Run the MCP server over stdio")
    for component in COMPONENTS:
        serve.add_argument(
            f"--{component}",
            action=argparse.BooleanOptionalAction,
            default=None,
            help=f"Turn the {component} component on or off (default: CANVAS_{component.upper()}, on)",
        )


def _add_check_parser(subcommands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    check = subcommands.add_parser(
        "check", help="Call each Canvas endpoint for the course and report"
    )
    check.add_argument(
        "--dump",
        action="store_true",
        help="Also write raw responses to <data_dir>/dump/<course_id>/",
    )


def _add_dump_parser(subcommands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    dump = subcommands.add_parser(
        "dump", help="Walk the course and write each item as formatted Markdown, for inspection"
    )
    dump.add_argument("--limit", type=int, default=1000, help="Stop after this many items")
    dump.add_argument("--no-web", action="store_true", help="Don't follow external links")


def _serve(args: argparse.Namespace, settings: Settings) -> None:
    from canvas_mcp.app import build_server

    component_flags = {
        component: getattr(args, component)
        for component in COMPONENTS
        if getattr(args, component) is not None  # None: flag not given, keep the setting
    }
    build_server(settings.model_copy(update=component_flags)).run()


def _check(args: argparse.Namespace, settings: Settings) -> int:
    """Exit code for the process."""
    from canvas_mcp.canvas.check import run_check

    return run_check(settings, dump=args.dump)


def _dump(args: argparse.Namespace, settings: Settings) -> None:
    from canvas_mcp.canvas import make_course_api
    from canvas_mcp.content import MB
    from canvas_mcp.export import write_formatted
    from canvas_mcp.walk import walk
    from canvas_mcp.web import make_web_fetcher

    web_fetcher = None if args.no_web else make_web_fetcher(settings)
    entries, visits = walk(
        make_course_api(settings),
        settings.base_url,
        limit=args.limit,
        max_file_bytes=int(settings.max_file_mb * MB),
        web=web_fetcher,
    )
    output_dir = settings.data_dir / "dump" / settings.course_id / "formatted"
    print(f"wrote {write_formatted(entries, visits, output_dir)}")


if __name__ == "__main__":
    main()
