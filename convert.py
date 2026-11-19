#!/usr/bin/env python3
"""Command-line tool.

Usage:
    python convert.py "[A-Za-z]+[0-9]*"            # outputs go to ./outputs
    python convert.py "(a|b)*abb" -o my_folder
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from pipeline import RegexError, run  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Regex -> Thompson NFA -> minimized DFA (JSON + PNG)")
    ap.add_argument("regex", help="regular expression, e.g. \"[A-Za-z]+[0-9]*\"")
    ap.add_argument("-o", "--out-dir", default="outputs", help="output folder (default: outputs)")
    args = ap.parse_args()
    try:
        res = run(args.regex, args.out_dir)
    except RegexError as e:
        print(f"Invalid regular expression: {e}", file=sys.stderr)
        return 1
    for key in ("nfa_json", "nfa_png", "dfa_json", "dfa_png"):
        print(f"{key:9s} -> {res[key]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
