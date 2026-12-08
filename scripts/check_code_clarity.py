#!/usr/bin/env python3
"""Clarity ratchet for the product source.

The ECC coding-standards floor is 200-400 lines per file, 800 as the hard
ceiling, and short functions. Six files predate that floor. Rewriting them in
one pass would be a behaviour risk, so they are frozen in the baseline:
a baselined file may shrink but never grow, and any new file or function over
budget fails.

Run from the repository root:

    python scripts/check_code_clarity.py
    python scripts/check_code_clarity.py --update-baseline

`--update-baseline` records the current offenders. It is for recording a
shrink, not for making room for new code; split the file or extract the
function instead.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

DEFAULT_FILE_BUDGET = 800
DEFAULT_FUNCTION_BUDGET = 60
BASELINE_RELATIVE_PATH = Path("scripts/code_clarity_baseline.json")
PYTHON_ROOTS = (Path("api/app"),)
TYPESCRIPT_ROOTS = (Path("app/src"),)
SKIPPED_DIRECTORIES = {"node_modules", ".venv", "__pycache__", "dist", "build"}


def _iter_files(root: Path, roots: tuple[Path, ...], suffixes: tuple[str, ...]):
    for relative_root in roots:
        for path in (root / relative_root).rglob("*"):
            if not path.is_file() or path.suffix not in suffixes:
                continue
            if SKIPPED_DIRECTORIES.intersection(path.parts):
                continue
            yield path


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


def _python_functions(path: Path) -> dict[str, int]:
    """Map qualified function name to line count, including nested functions."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: dict[str, int] = {}

    def walk(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f"{prefix}{child.name}"
                end = getattr(child, "end_lineno", child.lineno)
                found[name] = end - child.lineno + 1
                walk(child, f"{name}.")
            elif isinstance(child, ast.ClassDef):
                walk(child, f"{prefix}{child.name}.")
            else:
                walk(child, prefix)

    walk(tree, "")
    return found


def _load_baseline(path: Path) -> dict:
    if not path.exists():
        return {"files": {}, "functions": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def _collect(root: Path, file_budget: int, function_budget: int) -> tuple[dict, dict]:
    files: dict[str, int] = {}
    functions: dict[str, int] = {}

    for path in _iter_files(root, PYTHON_ROOTS + TYPESCRIPT_ROOTS, (".py", ".ts", ".tsx")):
        relative = _relative(path, root)
        lines = _line_count(path)
        if lines > file_budget:
            files[relative] = lines
        if path.suffix != ".py":
            continue
        for name, function_lines in _python_functions(path).items():
            if function_lines > function_budget:
                functions[f"{relative}::{name}"] = function_lines

    return dict(sorted(files.items())), dict(sorted(functions.items()))


def _check(root: Path, baseline: dict, file_budget: int, function_budget: int) -> int:
    baseline_files = baseline.get("files", {})
    baseline_functions = baseline.get("functions", {})
    failures: list[str] = []

    for relative, lines in baseline_files.items():
        path = root / relative
        if not path.exists():
            print(f"note: baselined file is gone: {relative}")
            continue
        current = _line_count(path)
        if current > lines:
            failures.append(
                f"{relative}: {current} lines, baseline {lines}. "
                "Split the file or extract a function; do not raise the baseline."
            )

    for key, lines in baseline_functions.items():
        relative, _, name = key.partition("::")
        path = root / relative
        if not path.exists():
            print(f"note: baselined function is gone: {key}")
            continue
        current = _python_functions(path).get(name)
        if current is None:
            print(f"note: baselined function is gone: {key}")
        elif current > lines:
            failures.append(
                f"{key}: {current} lines, baseline {lines}. "
                "Extract helpers; do not raise the baseline."
            )

    current_files, current_functions = _collect(root, file_budget, function_budget)
    for relative, lines in current_files.items():
        if relative not in baseline_files:
            failures.append(
                f"{relative}: {lines} lines, budget {file_budget}. Split the file."
            )
    for key, lines in current_functions.items():
        if key not in baseline_functions:
            failures.append(
                f"{key}: {lines} lines, budget {function_budget}. Extract a helper."
            )

    print(
        f"Clarity ratchet: {len(baseline_files)} files / "
        f"{len(baseline_functions)} functions baselined"
    )
    if not failures:
        print("PASS")
        return 0
    for failure in failures:
        print(f"FAIL {failure}")
    print("Run `python scripts/check_code_clarity.py --update-baseline` only after a shrink.")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root (default: the script's parent repository).",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        default=None,
        help="Baseline path (default: scripts/code_clarity_baseline.json under root).",
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="Record the current offenders instead of checking.",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    baseline_path = args.baseline or root / BASELINE_RELATIVE_PATH
    baseline = _load_baseline(baseline_path)
    file_budget = baseline.get("budgets", {}).get("file_lines", DEFAULT_FILE_BUDGET)
    function_budget = baseline.get("budgets", {}).get(
        "function_lines", DEFAULT_FUNCTION_BUDGET
    )

    if args.update_baseline:
        files, functions = _collect(root, file_budget, function_budget)
        baseline_path.write_text(
            json.dumps(
                {
                    "budgets": {
                        "file_lines": file_budget,
                        "function_lines": function_budget,
                    },
                    "files": files,
                    "functions": functions,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"Wrote {baseline_path} ({len(files)} files, {len(functions)} functions)")
        return 0

    return _check(root, baseline, file_budget, function_budget)


if __name__ == "__main__":
    sys.exit(main())
