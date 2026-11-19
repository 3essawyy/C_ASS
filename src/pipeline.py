"""Glue code: regex -> NFA (Part 1) -> minimized DFA (Part 2), plus JSON + PNG outputs."""
import json
import os

from part1_thompson import RegexError, regex_to_nfa_json
from part2_dfa import nfa_json_to_min_dfa
from visualize import render_fsm


def run(regex: str, out_dir: str = "outputs") -> dict:
    """Produce the 4 required outputs for one regex.

    Writes <out_dir>/nfa.json, nfa.png, min_dfa.json, min_dfa.png and returns their paths.
    Raises RegexError if the regex is invalid (nothing is written in that case).
    """
    nfa = regex_to_nfa_json(regex)          # Part 1 (validates first)

    os.makedirs(out_dir, exist_ok=True)
    nfa_json_path = os.path.join(out_dir, "nfa.json")
    with open(nfa_json_path, "w", encoding="utf-8") as f:
        json.dump(nfa, f, indent=2, ensure_ascii=False)
    nfa_png = render_fsm(nfa, os.path.join(out_dir, "nfa"), title=f"NFA for {regex}")

    # Part 2 takes the NFA *file* as its input, exactly as the assignment states.
    with open(nfa_json_path, encoding="utf-8") as f:
        nfa_from_file = json.load(f)
    dfa = nfa_json_to_min_dfa(nfa_from_file)

    dfa_json_path = os.path.join(out_dir, "min_dfa.json")
    with open(dfa_json_path, "w", encoding="utf-8") as f:
        json.dump(dfa, f, indent=2, ensure_ascii=False)
    dfa_png = render_fsm(dfa, os.path.join(out_dir, "min_dfa"), title=f"Minimized DFA for {regex}")

    return {"nfa_json": nfa_json_path, "nfa_png": nfa_png,
            "dfa_json": dfa_json_path, "dfa_png": dfa_png,
            "nfa": nfa, "dfa": dfa}


__all__ = ["run", "RegexError"]
