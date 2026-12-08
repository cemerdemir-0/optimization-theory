"""Run every experiment (E1-E7) in order, or only redraw all figures with --plot.

Runs are resumable: rows already in results/*.csv are skipped. Run nothing else on the machine at the
same time, otherwise the measured runtimes are distorted.

Usage:
    python -m experiments.run_all           # full run (about 3 h on an Apple M2, mostly E1)
    python -m experiments.run_all --plot    # figures and summary tables from the committed CSVs (seconds)
"""

from __future__ import annotations

import argparse
import importlib
import sys

EXPERIMENTS = ["e1_scalability", "e2_optimality_gap", "e3_fairness", "e4_context", "e5_sensitivity",
               "e6_group_types", "e7_time_resolution", "example_plan", "graphical_abstract"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plot", action="store_true", help="only redraw figures and summaries")
    args = ap.parse_args()
    for name in EXPERIMENTS:
        print(f"=== {name}", flush=True)
        module = importlib.import_module(f"experiments.{name}")
        if name in ("example_plan", "graphical_abstract") and args.plot:
            sys.argv = [name]  # solves two small MILPs (seconds), no --plot mode
        else:
            sys.argv = [name] + (["--plot"] if args.plot else [])
        module.main()


if __name__ == "__main__":
    main()
