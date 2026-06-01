"""CLI entry point for Reporting AI Agent."""

from __future__ import annotations

import argparse
import logging
import sys

from src.agent.orchestrator import ReportingAgent
from src.config import DEFAULT_SEED, REPORT_MD, SUBSCRIPTIONS_CSV, MONTHLY_METRICS_CSV


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reporting AI Agent — churn & revenue")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Random seed")
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Skip LLM; use template narrative only",
    )
    parser.add_argument(
        "--llm-only",
        action="store_true",
        help="Regenerate report narrative from existing CSV (retry LLM)",
    )
    parser.add_argument(
        "--check-openrouter",
        action="store_true",
        help="Test OpenRouter connectivity (models + chat), then exit",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Debug logging")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    if args.check_openrouter:
        import runpy
        from pathlib import Path

        script = Path(__file__).resolve().parent.parent / "scripts" / "check_openrouter.py"
        runpy.run_path(str(script), run_name="__main__")
        return 0

    agent = ReportingAgent(seed=args.seed, use_llm=not args.no_llm)
    result = agent.run(llm_only=args.llm_only)

    print("\n=== Reporting AI Agent — done ===")
    print(f"Subscriptions: {SUBSCRIPTIONS_CSV}")
    print(f"Metrics:       {MONTHLY_METRICS_CSV}")
    print(f"Report:        {result.report_path}")
    print(f"Validation:    {'PASSED' if result.validation.passed else 'FAILED'}")
    print(f"Narrative:     {result.narrative_source}")

    return 0 if result.validation.passed else 1


if __name__ == "__main__":
    sys.exit(main())
