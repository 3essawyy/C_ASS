"""Make the tests run against the notebook instead of the deleted src/ folder.

pytest imports this file before the test modules. It runs the notebook's code cells
(Part 1, Part 2, drawing, glue) in one shared namespace, exactly like Colab does, and
registers the modules the tests import (part1_thompson, part2_dfa, visualize, pipeline).
The test files themselves are unchanged.

Run from the project root:  python -m pytest tests -q
"""
import json
import os
import sys
import types

# set NOTEBOOK_PATH to test another copy, e.g. Regex_to_DFA_submission.ipynb
NOTEBOOK = os.environ.get("NOTEBOOK_PATH") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "Regex_to_DFA.ipynb")

# the first line of each code cell we need (the setup and input cells are skipped)
CELL_MARKERS = ["Part 1: regex", "Part 2: NFA", "Draw an FSM", "Glue code"]


def _load_notebook_namespace():
    with open(NOTEBOOK, encoding="utf-8") as f:
        cells = json.load(f)["cells"]
    sources = [
        "".join(c["source"]) for c in cells if c["cell_type"] == "code"
    ]
    namespace = {"__name__": "notebook"}
    for marker in CELL_MARKERS:
        matches = [s for s in sources if marker in s.splitlines()[0]]
        assert len(matches) == 1, f"expected exactly one notebook cell starting with {marker!r}"
        exec(compile(matches[0], f"<notebook cell: {marker}>", "exec"), namespace)
    return namespace


_namespace = _load_notebook_namespace()
for _name in ("part1_thompson", "part2_dfa", "visualize", "pipeline"):
    _module = types.ModuleType(_name)
    _module.__dict__.update(_namespace)         # one shared namespace, like the notebook
    sys.modules[_name] = _module
