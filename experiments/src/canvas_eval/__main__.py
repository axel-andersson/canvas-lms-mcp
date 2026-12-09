"""CLI: `canvas-eval run | judge | report`."""

import argparse
import asyncio
from pathlib import Path

EXPERIMENTS = Path(__file__).parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(prog="canvas-eval")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run the agent on datasets, once per component config")
    run.add_argument("--datasets", nargs="+", type=Path, required=True)
    run.add_argument(
        "--components", nargs="+", type=Path, required=True, help="configs/components/*.yaml"
    )
    run.add_argument("--agent", type=Path, default=EXPERIMENTS / "configs" / "agent.yaml")
    run.add_argument("--results", type=Path, default=EXPERIMENTS / "results")
    run.add_argument("--run-id", help="Resume this run (default: new id from time and model)")
    run.add_argument("--limit", type=int, help="Only the first N questions")
    run.add_argument("--concurrency", type=int, default=4, help="Questions run at once")
    judge = sub.add_parser("judge", help="Judge a run's stored traces")
    judge.add_argument("run_id")
    report = sub.add_parser("report", help="Compute metrics for a judged run")
    report.add_argument("run_id")

    args = parser.parse_args()
    match args.command:
        case "run":
            from canvas_eval.run import run as run_all

            run_dir = asyncio.run(
                run_all(
                    args.datasets,
                    args.components,
                    args.agent,
                    args.results,
                    run_id=args.run_id,
                    limit=args.limit,
                    concurrency=args.concurrency,
                )
            )
            print(f"Traces: {run_dir / 'traces.jsonl'}")
        case _:
            parser.exit(1, f"canvas-eval {args.command}: not implemented yet\n")


if __name__ == "__main__":
    main()
