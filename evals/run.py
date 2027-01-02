"""Quality check: ask fixed questions, score the answers, compare with a saved baseline.

    python -m evals.run --save-baseline      save today's score
    python -m evals.run                      check a change against it
    python -m evals.run --prompt "..."       try a different system prompt

Exit code: 0 = passed, 1 = quality dropped, 2 = could not finish.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

from app import config, llm

FOLDER = Path(__file__).parent
CASES_FILE = FOLDER / "cases.json"
BASELINE_FILE = FOLDER / "baseline.json"
ALLOWED_DROP = 0  # number of extra questions allowed to fail


def is_correct(reply: str, must_include: list) -> bool:
    """Every group needs at least one of its words in the reply."""
    text = (reply or "").lower()
    return all(any(word in text for word in group) for group in must_include)


async def evaluate(cases, pause):
    failed, errors = [], []
    for number, case in enumerate(cases, 1):
        try:
            reply, *_ = await llm.ask_model(case["question"])
        except llm.LLMError as error:
            errors.append(case["question"])
            print(f"{number:2} ERROR {error}")
        else:
            ok = is_correct(reply, case["must_include"])
            if not ok:
                failed.append(case["question"])
            print(f"{number:2} {'PASS' if ok else 'FAIL'}  {case['question']}")
        if number < len(cases):
            await asyncio.sleep(pause)
    await llm.close_client()
    return failed, errors


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--save-baseline", action="store_true")
    parser.add_argument("--prompt", help="system prompt to test")
    parser.add_argument("--pause", type=float, default=10, help="seconds between questions")
    args = parser.parse_args(argv)

    if not config.LLM_API_KEY:
        print("No API key in .env, so there is no real model to test.")
        return 2
    config.LLM_BACKUP_MODEL = ""  # test only the main model
    if args.prompt:
        llm.SYSTEM_PROMPT = args.prompt

    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    failed, errors = asyncio.run(evaluate(cases, args.pause))
    if errors:
        print(f"\nINCOMPLETE: {len(errors)} request(s) errored. Try again later.")
        return 2

    passed = len(cases) - len(failed)
    print(f"\nScore: {passed}/{len(cases)}")
    if args.save_baseline:
        BASELINE_FILE.write_text(json.dumps({"model": config.LLM_MODEL, "passed": passed, "total": len(cases)}), encoding="utf-8")
        print("Baseline saved.")
        return 0
    if not BASELINE_FILE.exists():
        print("No baseline yet. Run with --save-baseline first.")
        return 2
    baseline = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
    if baseline["total"] != len(cases):
        print("The questions changed. Save a new baseline.")
        return 2
    if passed < baseline["passed"] - ALLOWED_DROP:
        print(f"BLOCKED: quality dropped from {baseline['passed']} to {passed}.")
        return 1
    print("PASSED: no drop in quality.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
