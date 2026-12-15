"""CLI: `canvas-mcp serve`, `index`, `check` and `dump`."""

import argparse

from canvas_mcp.config import COMPONENTS, Settings


def main() -> None:
    parser = argparse.ArgumentParser(prog="canvas-mcp")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Run the MCP server over stdio")
    for name in COMPONENTS:
        serve.add_argument(
            f"--{name}",
            action=argparse.BooleanOptionalAction,
            default=None,
            help=f"Turn the {name} component on or off (default: CANVAS_{name.upper()}, on)",
        )
    index = sub.add_parser("index", help="Build or update the search index and link graph")
    index.add_argument(
        "--rebuild", action="store_true", help="Discard the existing index and build from scratch"
    )
    check = sub.add_parser("check", help="Call each Canvas endpoint for the course and report")
    check.add_argument(
        "--dump",
        action="store_true",
        help="Also write raw responses to <data_dir>/dump/<course_id>/",
    )
    dump = sub.add_parser(
        "dump", help="Walk the course and write each item as formatted Markdown, for inspection"
    )
    dump.add_argument("--limit", type=int, default=1000, help="Stop after this many items")
    dump.add_argument("--no-web", action="store_true", help="Don't follow external links")

    args = parser.parse_args()
    settings = Settings()  # type: ignore[call-arg]

    if args.command == "check":
        from canvas_mcp.canvas.check import run_check

        raise SystemExit(run_check(settings, dump=args.dump))
    if args.command == "dump":
        from canvas_mcp.canvas import make_course_api
        from canvas_mcp.content import MB
        from canvas_mcp.export import write_formatted
        from canvas_mcp.walk import walk
        from canvas_mcp.web import make_web_fetcher

        max_bytes = int(settings.max_file_mb * MB)
        web = None if args.no_web else make_web_fetcher(settings)
        entries, visits = walk(
            make_course_api(settings),
            settings.base_url,
            limit=args.limit,
            max_file_bytes=max_bytes,
            web=web,
        )
        out = settings.data_dir / "dump" / settings.course_id / "formatted"
        print(f"wrote {write_formatted(entries, visits, out)}")
        return
    if args.command == "serve":
        from canvas_mcp.app import build_server

        chosen = {n: getattr(args, n) for n in COMPONENTS if getattr(args, n) is not None}
        build_server(settings.model_copy(update=chosen)).run()
    elif args.command == "index":
        from canvas_mcp.index.pipeline import build_pipeline

        build_pipeline(settings).run(rebuild=args.rebuild)


if __name__ == "__main__":
    main()
