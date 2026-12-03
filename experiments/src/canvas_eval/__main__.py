"""CLI: `canvas-eval run | judge | report`."""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="canvas-eval")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run the agent on datasets, once per component config")
    run.add_argument("--datasets", nargs="+", required=True)
    run.add_argument("--components", nargs="+", required=True, help="configs/components/*.yaml")
    judge = sub.add_parser("judge", help="Judge a run's stored traces")
    judge.add_argument("run_id")
    report = sub.add_parser("report", help="Compute metrics for a judged run")
    report.add_argument("run_id")

    args = parser.parse_args()
    # TODO: dispatch to run.py / judge / report.py
    raise NotImplementedError(args.command)


if __name__ == "__main__":
    main()
