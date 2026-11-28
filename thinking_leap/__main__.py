"""Windows-friendly zero-dependency local CLI."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import InvalidData, load_cards, match_task, validate_card
from .evaluation import compare_experiment
from .reframing import review_goal_case


def _load(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m thinking_leap", description="Thinking Leap offline prototype")
    commands = parser.add_subparsers(dest="action", required=True)
    match = commands.add_parser("match", help="Find structural analogies and precondition warnings")
    match.add_argument("task", help="task JSON file")
    match.add_argument("--cards", default="memory/cards", help="folder of LeapCard JSON files")
    match.add_argument("--minimum-overlap", type=float, default=0.5)
    validate = commands.add_parser("validate-card", help="Validate a candidate LeapCard (not its truth)")
    validate.add_argument("card")
    compare = commands.add_parser("compare", help="Compare two self-reported runs")
    compare.add_argument("experiment")
    reframe = commands.add_parser("reframe", help="Preflight user goal and proposed method/granularity reframes")
    reframe.add_argument("case", help="goal-reframing case JSON file")
    args = parser.parse_args()
    try:
        if args.action == "match":
            result = match_task(_load(args.task), load_cards(Path(args.cards)), minimum_overlap=args.minimum_overlap)
        elif args.action == "validate-card":
            validate_card(_load(args.card))
            result = {"valid_structure": True, "notice": "Schema validity does not validate the factual claims or evidence."}
        elif args.action == "compare":
            result = compare_experiment(_load(args.experiment))
        else:
            result = review_goal_case(_load(args.case))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, json.JSONDecodeError, InvalidData) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
