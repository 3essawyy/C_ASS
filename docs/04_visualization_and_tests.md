# Visualization, glue code & tests

This chapter covers everything *around* the two algorithms: how a JSON automaton
becomes a PNG (notebook cell 7), how `run()` strings Part 1 and Part 2 together
(cell 9), how the notebook is laid out and run on Colab, how the tests load the
notebook, and how to open the architecture diagram `docs/architecture.drawio`.

The code exists only in `Regex_to_DFA.ipynb`. This doc points at cells and
function names, not line numbers, so it stays valid when you edit.

The assignment asks for four outputs per regex:

| File | Produced by | Contents |
|---|---|---|
| `nfa.json` | Part 1 (`nfa_to_json`) | the Thompson NFA |
| `nfa.png` | `render_fsm` | picture of that NFA |
| `min_dfa.json` | Part 2 (`nfa_json_to_min_dfa`) | the minimized DFA |
| `min_dfa.png` | `render_fsm` | picture of that DFA |

---

## 1. Drawing an automaton: `render_fsm` (cell 7)

The drawing cell is deliberately tiny and knows nothing about regexes,
Thompson, or subset construction. It draws **any** JSON of the form

```json
{"startingState": "S0",
 "S0": {"isTerminatingState": false, "a": "S1", "ε": ["S1", "S2"]},
 "S1": {"isTerminatingState": true}}
```

so the same function draws the NFA and the DFA. It is the only cell that needs
Graphviz (`import graphviz`); the algorithms use only the standard library.

### 1.1 From JSON to a list of edges: `_edges`

`_edges(fsm)` walks the dictionary once and returns
`(start, accepting, states, merged)`:

- Any top-level value that is not a dict, such as `"startingState": "S0"`, is
  skipped. Everything else is a state, and its insertion order is kept in
  `states`.
- A state is *accepting* when `isTerminatingState` is true. That key is not a
  transition label, so it is skipped when collecting edges.
- A transition value is either one target (a string) or several (a list, used
  by the NFA for `"ε": ["S1", "S3"]`). An `if isinstance(value, str)` turns
  both into a list.
- The start state is `startingState` if present, else `S0`, else the first
  state in the file. DFA JSON written without that key still works.

### 1.2 Merging parallel edges

The line `merged.setdefault((name, t), []).append(label)` in `_edges` groups
labels by the pair `(source, target)`. If a state has two different labels
leading to the same target, they become **one** Graphviz edge whose label is
the comma-joined list (e.g. `0, 1`). Without this, dot would draw two arrows
between the same two nodes and their labels could sit on top of each other. It
also keeps the picture small for NFAs that use a bracket such as `0-9` (that is
already a single label, see DESIGN.md decision 4).

Edges with different targets stay separate, so an NFA state with
`"ε": ["S1", "S3"]` yields two ε arrows, as in the lecture.

### 1.3 Nodes, the invisible start node, and layout attributes

`render_fsm(fsm, out_path, title=None)` builds a `graphviz.Digraph`:

| What | Effect |
|---|---|
| `graphviz.Digraph(format="png")` | directed graph rendered to PNG by the `dot` binary |
| `rankdir="LR"` | rank direction left-to-right, like the lecture figures |
| `nodesep="0.5"`, `ranksep="0.8"` | gap between nodes in the same rank / between ranks |
| `dpi="150"`, `pad="0.3"` | sharp image, margin around the drawing |
| `label=title`, `labelloc="t"` | title on top, e.g. `NFA for (1\|0)*1` |
| default node `shape="circle"` | states are circles |
| accepting: `shape="doublecircle"`, light-blue fill | accept state is a double circle |
| start marker `__start__` | a node with `shape="point"`, `width="0.1"`, empty label |
| `g.edge("__start__", start)` | the "arrow from nowhere" into the start state |
| one edge per `(src, dst)` | label is the joined label list |

The invisible start node is an ordinary node whose shape is a tiny point. Its
single outgoing edge is what you see as the incoming arrow of the start state.
The name `__start__` cannot clash with a state, because states are always
`S0..Sn`.

The final `g.render(...)` runs `dot -Tpng` through the `graphviz` package,
writes `<out_path>.png`, and removes the intermediate `.gv` source
(`cleanup=True`). The `if out_path.endswith(".png")` strip before it makes the
function accept the path with or without `.png`; it always returns the real
file name.

### 1.4 Why the layout does not overlap

Overlap is avoided by choosing the right *engine*, not by hand placement:

1. **We never specify coordinates.** The default Graphviz layout engine,
   `dot`, assigns every node to a *rank* (a column here, because of
   `rankdir=LR`) using the edge directions, orders nodes inside a rank to
   reduce edge crossings, and then assigns positions with enough room
   (`nodesep`, `ranksep`) so no two nodes touch.
2. **Edge labels are part of the layout.** `dot` reserves space for each label
   as if it were a small node on the edge, so a label never lands on top of a
   state. This is why the labels are given through `label=` on the edge, not
   drawn separately.
3. **One edge per node pair** (section 1.2) removes the usual source of label
   collisions.
4. **Left-to-right ranking suits automata**: the start is on the left, the
   accept state tends to be on the right, and loops and back-edges are routed
   around the nodes as splines.

Because Thompson NFAs are acyclic apart from the star/plus loops, dot's layered
approach gives a readable pipeline-like picture even for the 10-state NFA of
`(1|0)*1`. You can compare with `examples/lecture_1or0star1/nfa.png`.

---

## 2. `run()` step by step (cell 9)

`run(regex, out_dir="outputs")` is the only place that knows the order of the
whole flow. There are no imports between cells: `regex_to_nfa_json`,
`nfa_json_to_min_dfa`, `render_fsm` and `RegexError` already exist in the
shared namespace.

| Step | What happens |
|---|---|
| 1. build the NFA | `regex_to_nfa_json(regex)` = `parse` then `build_nfa` then `nfa_to_json`. **Validation happens first**: an invalid regex raises `RegexError` here |
| 2. create the folder | `os.makedirs(out_dir, exist_ok=True)`, reached only after step 1 succeeded |
| 3. write `nfa.json` | `json.dump(..., indent=2, ensure_ascii=False)`; `ensure_ascii=False` keeps the `ε` key readable |
| 4. draw `nfa.png` | `render_fsm(nfa, out_dir/nfa, title="NFA for <regex>")` |
| 5. read the file back | `json.load` of the file written in step 3 |
| 6. Part 2 | `nfa_json_to_min_dfa(nfa_from_file)` = subset construction then `minimize_dfa` |
| 7. write `min_dfa.json` | same `json.dump` options |
| 8. draw `min_dfa.png` | `render_fsm(dfa, ..., title="Minimized DFA for <regex>")` |
| 9. return | dict with the four paths **and** the in-memory `nfa` / `dfa` (the input cell prints them) |

### Part 2 reads the NFA back from the file

The assignment states that Part 2 takes the NFA *file* as its input. `run()`
obeys that literally: step 5 reloads `nfa.json` from disk instead of reusing the
`nfa` dictionary that is already in memory (the comment in `run()` says so). The
practical consequences:

- Part 2 is really independent of Part 1. It only relies on the JSON format
  (`_read_fsm`, cell 5), so you could feed it an NFA produced by another tool.
- A JSON round trip is exercised on every run: a list that became a string, or
  a lost `ε` key, would break Part 2 immediately.
- `json.load` returns plain `dict`/`list`/`str`, so Part 2 sees exactly what a
  reader of the file would see.

### The error path

If the regex is invalid, `RegexError` propagates out of step 1 and `run` stops.
Nothing has been written yet: the output folder is not even created (step 2
comes after). That is the "no files" behaviour the assignment wants. The
*caller* decides how to show the error: the input cell (cell 11) prints it.

---

## 3. The Colab notebook

### 3.1 Cell structure (12 cells)

| # | Type | Content |
|---|---|---|
| 0 | markdown | title, pipeline overview, supported syntax, "Runtime, Run all" hint |
| 1 | code | `!apt-get -qq install -y graphviz` and `!pip -q install graphviz` (Graphviz is usually preinstalled on Colab; this makes sure) |
| 2 | markdown | "Part 1: Regex validation and Thompson's construction" |
| 3 | code | Part 1: `parse`, `build_nfa`, `nfa_to_json`, `regex_to_nfa_json` |
| 4 | markdown | "Part 2: NFA to DFA (subset construction) to minimized DFA" |
| 5 | code | Part 2: `nfa_json_to_dfa`, `minimize_dfa`, `nfa_json_to_min_dfa` |
| 6 | markdown | "Drawing the state graphs (Graphviz)" |
| 7 | code | drawing: `render_fsm` |
| 8 | markdown | "Pipeline: produces the 4 outputs" |
| 9 | code | glue: `run` |
| 10 | markdown | "Run a test case" |
| 11 | code | the input cell (below) |

Cells run top to bottom in one namespace, so every name a later cell needs
already exists. Edit the cells directly; there is no generator any more.

The input cell (11):

1. `regex = input('Enter a regular expression: ').strip()` asks for the regex.
2. `run(regex, out_dir='outputs')` is called inside `try`.
3. `except RegexError` prints `Invalid regular expression: <message>` and
   nothing else. No files exist.
4. On success it prints the NFA JSON, displays `nfa.png`, prints the DFA JSON,
   and displays `min_dfa.png`, using the in-memory `nfa`/`dfa` and the paths
   that `run` returns. The four artifacts appear in the order of the assignment.

### 3.2 Opening and running it on Colab

1. Go to <https://colab.research.google.com>.
2. Open the notebook in one of two ways:
   - **Upload**: *File, Upload notebook*, then pick `Regex_to_DFA.ipynb`
     (the route the README describes), or
   - **From GitHub**: *File, Open notebook, GitHub tab*, paste the repository
     URL (or `user/repo`), and choose `Regex_to_DFA.ipynb`. The repository must
     be public for this tab.
3. *Runtime, Run all*. Cells 0 to 10 define the code and finish in seconds. The
   last cell then stops and shows an input box.
4. Type the regex into the box and press Enter, for example
   `[A-Za-z]+[0-9]*` or `(1|0)*1`. The cell prints both JSON files and shows
   both graphs.
5. To keep the results: open the **Files** panel (folder icon in the left
   sidebar), expand **outputs/**, and download `nfa.json`, `nfa.png`,
   `min_dfa.json`, `min_dfa.png`. Colab storage is temporary and is deleted
   when the runtime ends, so download before closing.
6. To try another regex, run the last cell again (no need to rerun the others).
   It overwrites the files in `outputs/`.

An invalid input such as `[A-Za-z` prints the error and leaves `outputs/`
unchanged or empty.

---

## 4. The test suite

The tests use `unittest`-style classes and run with `pytest`. They live in
`tests/` and still import `part1_thompson`, `part2_dfa`, `visualize` and
`pipeline`, which no longer exist as files. `tests/conftest.py` makes those
imports work: it reads `Regex_to_DFA.ipynb`, runs code cells 3, 5, 7 and 9 in
one shared namespace (like Colab), and registers that namespace under the four
module names. So **the tests exercise the notebook's own code**.

```bash
python -m pytest tests -q                     # all 24 tests, about 2 seconds
python -m pytest tests/test_part1.py -v       # one file, verbose
```

`conftest.py` finds each cell by the first line of its source (`Part 1: regex`,
`Part 2: NFA`, `Draw an FSM`, `Glue code`). If you reword the docstring on the
first line of one of those cells, the tests stop with an assertion error until
you update `CELL_MARKERS` in `conftest.py`.

The Graphviz `dot` binary must be installed for 3 tests (`test_render_smoke`,
`test_render_scratch`, `test_pipeline_writes_four_files`). Without it, 21 pass
and those 3 fail with `ExecutableNotFound`.

| File | Tests | What they check |
|---|---|---|
| `tests/test_part1.py` | 10 | `test_invalid` / `test_valid`: syntax accepted and rejected. `test_a`, `test_ab`, `test_union`, `test_star`, `test_plus`, `test_opt` compare the exact JSON of each Thompson fragment, including state numbering. `test_labels` checks bracket and dot labels. `test_against_python_re` simulates the NFA JSON on every string up to length 5 and compares with Python's `re.fullmatch` |
| `tests/test_part2.py` | 10 | `LabelTests`: `label_to_chars` / `chars_to_label` round trip and no ranges across digit/upper/lower. `DfaTests`: the lecture example gives 3 then 2 states with the expected transitions, overlapping labels (`a-z` vs `a`) are split correctly, known minimal sizes, `minimize_dfa` is idempotent, values are strings, names are BFS `S0..`, and language equivalence of NFA, DFA and min-DFA on short words. `RenderTests`: `render_fsm` creates exactly the expected PNGs |
| `tests/test_end_to_end.py` | 4 | regex to NFA to DFA to min-DFA compared with `re.fullmatch` for all strings up to length 4. `test_assignment_examples` uses the regexes from the assignment text, `test_random_regexes` generates 300 random regexes with a fixed seed, `test_known_minimal_sizes` pins sizes such as `(a|b)*abb` = 4 and `(1|0)*1` = 2, `test_pipeline_writes_four_files` runs `run()` in a temporary directory and checks that exactly the four files appear |

Notes:

- The strategy is *oracle testing*: Python's `re` module is the oracle for the
  language, so the tests do not depend on our own construction being right.
  They also check structure (state counts, exact JSON) where the lecture
  fixes the answer.
- `test_render_scratch` writes two extra PNGs into `SCRATCH` (a
  `regex_dfa_test_renders` folder in the system temp directory) for manual
  inspection. It never touches the repository.
- `test_pipeline_writes_four_files` is the regression test for the output
  contract of section 2.

---

## 5. The architecture diagram: `docs/architecture.drawio`

The file is plain, uncompressed draw.io XML (an `<mxfile>` with four
`<diagram>` pages), so it is diff-friendly in git.

> [!NOTE]
> The diagram was drawn when the code was still a `src/` folder with a CLI and a
> notebook generator. Pages 1 and 2 may still show `src/*.py`, `convert.py` and
> `tools/build_notebook.py`. Read those as "the notebook cells" (see section 3.1);
> the algorithms and data flow are unchanged. Pages 3 and 4 are fixed by the
> lecture rules.

**Viewing and editing**

- Browser: open <https://app.diagrams.net>, choose *File, Open from device*,
  and pick `docs/architecture.drawio`. Use *File, Save as* (or Export as, PNG
  or SVG or PDF) to get a copy. The page tabs are at the bottom.
- VS Code: install the **Draw.io Integration** extension (by hediet), then
  open the `.drawio` file; it opens in the editor and saves back to the same
  file.
- Colour code used on every page: blue = Part 1, green = Part 2, orange =
  drawing (Graphviz), gray = entry points / glue / tests, yellow = files,
  purple = external dependencies, red = error path. Each page has a legend.

**Pages**

1. **System pipeline.** The whole flow. The user input enters `run`. The Part 1
   container holds `parse` (validate, raise `RegexError`), the AST,
   `build_nfa` (Thompson), and `nfa_to_json`, and produces `nfa.json` and
   `nfa.png`. The Part 2 container holds `_read_fsm`, `_split_classes`,
   `nfa_json_to_dfa`, `minimize_dfa`, and the label merge with BFS rename, and
   produces `min_dfa.json` and `min_dfa.png`. A dashed arrow shows that Part 2
   re-reads `nfa.json` from disk. `render_fsm` is drawn once as a shared
   component feeding both PNGs. The red path shows `RegexError`, which yields
   only an error message and no files.
2. **Module dependencies.** How the pieces call each other (now: notebook cells
   in one namespace) and that the drawing cell imports the `graphviz` package,
   which runs the `dot` binary.
3. **Thompson rules.** Six small NFAs drawn with circles for states and a
   double circle for the accept state, as in the lecture: symbol, concatenation
   (single ε edge), union, star, plus (star without the skip edge `s` to `f`),
   and optional (star without the loop edge). The edge names match the
   `build` function in cell 3.
4. **NFA to DFA to min-DFA.** The lecture example `(1|0)*1`. The 10-state
   NFA (letters A to J, with the mapping to the JSON names `S0..S9` in a note),
   the 3-state DFA from subset construction (sets `ABCDHI`, `BCDFGHI`,
   `BCDEGHIJ`), and the 2-state minimized DFA in which the first two states
   merge.
