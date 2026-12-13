"""Command-line interface for impex-check.

Usage:
    python -m impex_check file.impex
    impex-check file.impex [--json]

Exit code 1 when any error is found, 0 otherwise (warnings do not
fail the run).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .validator import Issue, has_errors, validate_file


def _format_human(path: str, issues: list[Issue]) -> str:
    if not issues:
        return f"{path}: OK"
    lines = [f"{path}:"]
    for issue in issues:
        lines.append(f"  {issue}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="impex-check",
        description="Validate SAP Commerce Cloud Impex files.",
    )
    parser.add_argument(
        "files",
        nargs="+",
        help="Impex file(s) to validate.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print issues as JSON instead of human-readable text.",
    )
    args = parser.parse_args(argv)

    all_issues: dict[str, list[Issue]] = {}
    failed = False
    for filename in args.files:
        path = Path(filename)
        if not path.is_file():
            print(f"{filename}: error: file not found", file=sys.stderr)
            failed = True
            continue
        try:
            issues = validate_file(str(path))
        except UnicodeDecodeError:
            print(f"{filename}: error: file is not valid UTF-8", file=sys.stderr)
            failed = True
            continue
        all_issues[filename] = issues
        if has_errors(issues):
            failed = True

    if args.json:
        payload = {
            filename: [
                {
                    "line": issue.line,
                    "severity": issue.severity,
                    "code": issue.code,
                    "message": issue.message,
                }
                for issue in issues
            ]
            for filename, issues in all_issues.items()
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        for filename, issues in all_issues.items():
            print(_format_human(filename, issues))

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
