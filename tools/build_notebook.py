#!/usr/bin/env python3
"""Builds Regex_to_DFA.ipynb (the Colab deliverable) from the modules in src/.

The notebook is self-contained: each module's source becomes one code cell, with the
cross-module `from part... import ...` lines removed (everything lives in one namespace).
Run:  python tools/build_notebook.py
"""
import os
import re

import nbformat as nbf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
LOCAL_MODULES = ("part1_thompson", "part2_dfa", "visualize", "pipeline")
LOCAL_IMPORT = re.compile(r"^\s*(from\s+(\.?)(%s)\s+import\s+.*|import\s+(%s)\b.*)$"
                          % ("|".join(LOCAL_MODULES), "|".join(LOCAL_MODULES)))


def module_cell(name: str) -> str:
    with open(os.path.join(SRC, name + ".py"), encoding="utf-8") as f:
        lines = f.read().splitlines()
    kept = [ln for ln in lines if not LOCAL_IMPORT.match(ln)]
    # drop a trailing `if __name__ == "__main__":` block, if any
    for i, ln in enumerate(kept):
        if ln.startswith("if __name__"):
            kept = kept[:i]
            break
    return "\n".join(kept).rstrip() + "\n"


def main() -> None:
    nb = nbf.v4.new_notebook()
    cells = [
        nbf.v4.new_markdown_cell(
            "# Regex → NFA (Thompson) → Minimized DFA\n"
            "**CMPS403 Languages and Compilers — Programming Assignment**\n\n"
            "Pipeline:\n"
            "1. **Part 1**: validate the regex, then build the NFA with Thompson's construction → `nfa.json` + `nfa.png`\n"
            "2. **Part 2**: read `nfa.json`, then run subset construction followed by partition-refinement minimization → `min_dfa.json` + `min_dfa.png`\n\n"
            "All algorithms are written by hand (standard library only). `graphviz` is used **only** to draw the graphs.\n\n"
            "Supported syntax: alphanumeric literals, `|`, `( )`, `[ ]` (chars and ranges), `.`, `?`, `*`, `+`.\n\n"
            "**How to run:** *Runtime → Run all*, then type a regex into the input box of the last cell."),
        nbf.v4.new_code_cell(
            "# Graphviz is preinstalled on Colab; these lines just make sure.\n"
            "!apt-get -qq install -y graphviz > /dev/null\n"
            "!pip -q install graphviz"),
        nbf.v4.new_markdown_cell("## Part 1: Regex validation and Thompson's construction"),
        nbf.v4.new_code_cell(module_cell("part1_thompson")),
        nbf.v4.new_markdown_cell("## Part 2: NFA → DFA (subset construction) → minimized DFA"),
        nbf.v4.new_code_cell(module_cell("part2_dfa")),
        nbf.v4.new_markdown_cell("## Drawing the state graphs (Graphviz)"),
        nbf.v4.new_code_cell(module_cell("visualize")),
        nbf.v4.new_markdown_cell("## Pipeline: produces the 4 outputs"),
        nbf.v4.new_code_cell(module_cell("pipeline")),
        nbf.v4.new_markdown_cell("## ▶ Run a test case\n"
                                 "Enter a regex. The cell writes and displays: the Part 1 JSON, the Part 1 graph, the Part 2 JSON and the Part 2 graph."),
        nbf.v4.new_code_cell(
            "import json\n"
            "from IPython.display import Image, display\n\n"
            "regex = input('Enter a regular expression: ').strip()\n"
            "try:\n"
            "    result = run(regex, out_dir='outputs')\n"
            "except RegexError as e:\n"
            "    print(f'Invalid regular expression: {e}')\n"
            "else:\n"
            "    print('===== Part 1: NFA JSON  (' + result['nfa_json'] + ') =====')\n"
            "    print(json.dumps(result['nfa'], indent=2, ensure_ascii=False))\n"
            "    print('===== Part 1: NFA graph (' + result['nfa_png'] + ') =====')\n"
            "    display(Image(filename=result['nfa_png']))\n"
            "    print('===== Part 2: Minimized DFA JSON  (' + result['dfa_json'] + ') =====')\n"
            "    print(json.dumps(result['dfa'], indent=2, ensure_ascii=False))\n"
            "    print('===== Part 2: Minimized DFA graph (' + result['dfa_png'] + ') =====')\n"
            "    display(Image(filename=result['dfa_png']))\n"),
    ]
    nb["cells"] = cells
    nb["metadata"] = {"colab": {"provenance": []},
                      "kernelspec": {"name": "python3", "display_name": "Python 3"},
                      "language_info": {"name": "python"}}
    out = os.path.join(ROOT, "Regex_to_DFA.ipynb")
    nbf.write(nb, out)
    print("wrote", out)


if __name__ == "__main__":
    main()
