"""Windows-friendly zero-dependency local CLI."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import InvalidData, load_cards, match_task, validate_card
from .evaluation import compare_experiment
from .reframing import review_goal_case
from .research import review_research
from .context import review_context
from .workflow import review_workflow
from . import __version__


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidData(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise InvalidData(f"non-finite JSON number: {value}")


def _load(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"),
                      object_pairs_hook=_unique_object, parse_constant=_invalid_constant)


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m thinking_leap", description="Thinking Leap bounded decision review")
    parser.add_argument("--version", action="version", version=__version__)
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
    research = commands.add_parser("research", help="Review a bounded research plan; no searches are executed")
    research.add_argument("plan")
    for action, help_text in (("think", "Review goal, assumptions, research and context together"),
                              ("context", "Review a reversible context compression candidate")):
        sub = commands.add_parser(action, help=help_text)
        sub.add_argument("case")
        sub.add_argument("--encoding", help="Explicit tiktoken encoding; never infer from language")
        sub.add_argument("--allow-tokenizer-download", action="store_true",
                         help="Opt in to downloading public tokenizer vocabulary if needed; no model calls")
    args = parser.parse_args()
    try:
        if args.action == "match":
            result = match_task(_load(args.task), load_cards(Path(args.cards)), minimum_overlap=args.minimum_overlap)
        elif args.action == "validate-card":
            validate_card(_load(args.card))
            result = {"valid_structure": True, "notice": "Schema validity does not validate the factual claims or evidence."}
        elif args.action == "compare":
            result = compare_experiment(_load(args.experiment))
        elif args.action == "reframe":
            result = review_goal_case(_load(args.case))
        elif args.action == "research":
            result = review_research(_load(args.plan))
        else:
            data = _load(args.case)
            if not isinstance(data, dict):
                raise InvalidData("case must be an object")
            context_case = data if args.action == "context" else data.get("context")
            if args.encoding:
                if not isinstance(context_case, dict):
                    raise InvalidData("--encoding requires a context object")
                context_case["encoding"] = args.encoding
            if args.allow_tokenizer_download and (not isinstance(context_case, dict) or not context_case.get("encoding")):
                raise InvalidData("--allow-tokenizer-download requires an explicit encoding")
            fn = review_workflow if args.action == "think" else review_context
            result = fn(data, allow_tokenizer_download=args.allow_tokenizer_download)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, json.JSONDecodeError, InvalidData) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
