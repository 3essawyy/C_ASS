# Visualization, Colab notebook & CLI

This chapter covers everything that happens *around* the two algorithms: how a
JSON automaton becomes a PNG, how `pipeline.run` strings Part 1 and Part 2
together, how the user reaches the code (command line or Colab), how the Colab
notebook is generated from `src/`, how the tests are organised, and how to open
and edit the architecture diagram `docs/architecture.drawio`.

Line references have the form `file:LINE` and were checked against the current
sources. If you edit a file, they will drift.

The assignment asks for four outputs per regex:

| File | Produced by | Contents |
|---|---|---|
| `nfa.json` | Part 1 (`nfa_to_json`) | the Thompson NFA |
| `nfa.png` | `render_fsm` | picture of that NFA |
| `min_dfa.json` | Part 2 (`nfa_json_to_min_dfa`) | the minimized DFA |
| `min_dfa.png` | `render_fsm` | picture of that DFA |

---

## 1. Drawing an automaton: `render_fsm`

`src/visualize.py` is deliberately tiny (54 lines) and knows nothing about
regexes, Thompson, or subset construction. It draws **any** JSON of the form

```json
{"startingState": "S0",
 "S0": {"isTerminatingState": false, "a": "S1", "ε": ["S1", "S2"]},
 "S1": {"isTerminatingState": true}}
```

so the same function draws the NFA and the DFA. This is the "shared component"
box in the system-pipeline page of the diagram. It is the only module that
needs Graphviz (`src/visualize.py:5`); the algorithms themselves use only the
standard library.

### 1.1 From JSON to a list of edges: `_edges`

`_edges(fsm)` (`src/visualize.py:10`) walks the dictionary once and returns
`(start, accepting, states, merged)`:

- Any top-level value that is not a dict, such as `"startingState": "S0"`, is
  skipped (`src/visualize.py:14-15`). Everything else is a state, and its
  insertion order is kept in `states`.
- A state is *accepting* when `isTerminatingState` is true
  (`src/visualize.py:17-18`). That key is not a transition label, so it is
  skipped when collecting edges (`src/visualize.py:20-21`).
- A transition value is either one target (a string) or several (a list, used
  by the NFA for `"ε": ["S1", "S3"]`). Line 22 normalizes both to a list.
- The start state is `startingState` if present, else `S0`, else the first
  state (`src/visualize.py:25`). DFA JSON written without that key still works.

### 1.2 Merging parallel edges

Line 24, `merged.setdefault((name, t), []).append(label)`, groups labels by the
pair `(source, target)`. If a state has two different labels leading to the
same target, they become **one** Graphviz edge whose label is the
comma-joined list (`src/visualize.py:48-49`, e.g. `0, 1`). Without this, dot
would draw two arrows between the same two nodes and their labels could sit on
top of each other. It also keeps the picture small for NFAs that use a bracket
such as `0-9` (that is already a single label, see DESIGN.md decision 4).

Edges with different targets stay separate, so an NFA state with
`"ε": ["S1", "S3"]` yields two ε arrows, as in the lecture.

### 1.3 Nodes, the invisible start node, and layout attributes

`render_fsm(fsm, out_path, title=None)` is at `src/visualize.py:29`.

| What | Where | Effect |
|---|---|---|
| `graphviz.Digraph(format="png")` | line 33 | directed graph rendered to PNG by the `dot` binary |
| `rankdir="LR"` | line 34 | rank direction left-to-right, like the lecture figures |
| `nodesep="0.5"`, `ranksep="0.8"` | line 34 | gap between nodes in the same rank / between ranks |
| `dpi="150"`, `pad="0.3"` | lines 34-35 | sharp image, margin around the drawing |
| `label=title`, `labelloc="t"` | lines 36-37 | title on top, e.g. `NFA for (1\|0)*1` |
| default node `shape="circle"` | line 38 | states are circles |
| accepting: `shape="doublecircle"`, light-blue fill | line 44 | accept state is a double circle |
| start marker `__start__` | line 41 | a node with `shape="point"`, `width="0.1"`, empty label |
| `g.edge("__start__", start)` | line 47 | the "arrow from nowhere" into the start state |
| edge per `(src, dst)` | lines 48-49 | label is the joined label list |

The invisible start node is an ordinary node whose shape is a tiny point. Its
single outgoing edge is what you see as the incoming arrow of the start state.
It has no label and no outline, so it is visible only as an arrow. The name
`__start__` cannot clash with a state, because states are always `S0..Sn`.

The final `g.render(...)` (`src/visualize.py:52-53`) runs `dot -Tpng` through
the `graphviz` package, writes `<out_path>.png`, and removes the intermediate
`.gv` source (`cleanup=True`). Lines 51 and 54 make the function accept the
path with or without `.png` and always return the real file name.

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

## 2. `pipeline.run`, step by step

`run(regex, out_dir="outputs")` is at `src/pipeline.py:10`. It is the only
place that knows the order of the whole flow.

| Step | Line | What happens |
|---|---|---|
| imports | `src/pipeline.py:5-7` | `regex_to_nfa_json` and `RegexError` from Part 1, `nfa_json_to_min_dfa` from Part 2, `render_fsm` from visualize |
| 1. build the NFA | line 16 | `regex_to_nfa_json(regex)` = `parse` then `build_nfa` then `nfa_to_json` (`src/part1_thompson.py:240`). **Validation happens first**: an invalid regex raises `RegexError` here |
| 2. create the folder | line 18 | `os.makedirs(out_dir, exist_ok=True)`, reached only after step 1 succeeded |
| 3. write `nfa.json` | lines 19-21 | `json.dump(..., indent=2, ensure_ascii=False)`; `ensure_ascii=False` keeps the `ε` key readable |
| 4. draw `nfa.png` | line 22 | `render_fsm(nfa, out_dir/nfa, title="NFA for <regex>")` |
| 5. read the file back | lines 24-26 | `json.load` of the file written in step 3 |
| 6. Part 2 | line 27 | `nfa_json_to_min_dfa(nfa_from_file)` = subset construction then `minimize_dfa` (`src/part2_dfa.py:292`) |
| 7. write `min_dfa.json` | lines 29-31 | same `json.dump` options |
| 8. draw `min_dfa.png` | line 32 | `render_fsm(dfa, ..., title="Minimized DFA for <regex>")` |
| 9. return | lines 34-36 | dict with the four paths **and** the in-memory `nfa` / `dfa` (the notebook prints them) |

### Part 2 reads the NFA back from the file

The assignment states that Part 2 takes the NFA *file* as its input. The
pipeline obeys that literally: step 5 reloads `nfa.json` from disk instead of
reusing the `nfa` dictionary that is already in memory. The comment at
`src/pipeline.py:24` says so. The practical consequences:

- Part 2 is really independent of Part 1. It only relies on the JSON format
  (`_read_fsm`, `src/part2_dfa.py:102`), so you could feed it an NFA produced by
  another tool.
- A JSON round trip is exercised on every run: a list that became a string, or
  a lost `ε` key, would break Part 2 immediately.
- `json.load` returns plain `dict`/`list`/`str`, so Part 2 sees exactly what a
  reader of the file would see.

### The error path

If the regex is invalid, `RegexError` propagates out of line 16 and `run`
stops. Nothing has been written yet: the output folder is not even created
(line 18 comes after). That is the "no files" behaviour the assignment wants,
and `pipeline.py:39` re-exports `RegexError` so callers need only one import:

```python
from pipeline import run, RegexError
```

The *caller* decides how to show the error: `convert.py` prints it to stderr
(section 3), the notebook prints it to the cell output (section 4).

---

## 3. The command line: `convert.py`

`convert.py` is a thin wrapper. It puts `src/` on `sys.path`
(`convert.py:12`), so no installation step is needed, imports `run` and
`RegexError` (`convert.py:14`), and defines `main()` (`convert.py:17`).

```bash
pip install graphviz            # Python package (apt/brew install the 'dot' binary too)
python convert.py "[A-Za-z]+[0-9]*"            # writes to ./outputs
python convert.py "(a|b)*abb" -o my_folder     # or choose the folder
```

Arguments (`convert.py:18-21`): one positional `regex`, and
`-o/--out-dir` (default `outputs`). Quote the regex, because `|`, `*`, `(`,
`[` and `+` are shell metacharacters.

Output on success (`convert.py:27-28`), one line per file:

```
nfa_json  -> outputs/nfa.json
nfa_png   -> outputs/nfa.png
dfa_json  -> outputs/min_dfa.json
dfa_png   -> outputs/min_dfa.png
```

Exit codes:

| Code | When | Where |
|---|---|---|
| `0` | all four files written | `convert.py:29` |
| `1` | invalid regex: `Invalid regular expression: <message with position>` on **stderr**, no files | `convert.py:24-26` |
| `2` | wrong command line (for example the regex argument is missing); this comes from `argparse`, not from our code | `convert.py:21` |
| non-zero traceback | an unexpected failure such as a missing `dot` binary (`graphviz.ExecutableNotFound`); not caught on purpose, so the real cause is visible | none |

`sys.exit(main())` at `convert.py:33` turns the return value into the process
exit status, so scripts can test `$?`.

---

## 4. The Colab notebook and how it is generated

### 4.1 Why it is generated

The deliverable is a *single* notebook `Regex_to_DFA.ipynb`, but the code is
developed as separate, testable modules in `src/` that import each other. To
avoid two diverging copies of the code, the notebook is **built** from `src/`
by `tools/build_notebook.py`. Never edit the notebook by hand; edit `src/` and
rebuild:

```bash
pip install nbformat
python tools/build_notebook.py        # rewrites Regex_to_DFA.ipynb
```

This is the "build_notebook inlines the src modules" arrow in the
module-dependency page of the diagram.

### 4.2 What the builder does

- `LOCAL_MODULES` (`tools/build_notebook.py:15`) lists the four project
  modules: `part1_thompson`, `part2_dfa`, `visualize`, `pipeline`.
- `LOCAL_IMPORT` (`tools/build_notebook.py:16-17`) is a regular expression
  matching `from part1_thompson import ...`, `from .visualize import ...` and
  `import pipeline`. In a notebook all code shares one global namespace, so
  these lines would fail or be pointless.
- `module_cell(name)` (`tools/build_notebook.py:20-29`) reads
  `src/<name>.py`, **drops every line matching `LOCAL_IMPORT`** (line 23), and
  cuts the file at a top-level `if __name__ ...` block (lines 24-28). It
  returns the remaining source as the text of a code cell. Standard-library and
  `graphviz` imports are kept.
- `main()` (`tools/build_notebook.py:32`) assembles the notebook with
  `nbformat` and writes it (`tools/build_notebook.py:80-82`). Colab metadata,
  the Python 3 kernelspec, is set at lines 77-79.

Because the modules are concatenated in dependency order (Part 1, Part 2,
visualize, pipeline), every name a later cell needs already exists. For
example, the pipeline cell uses `regex_to_nfa_json` and `render_fsm` with no
import.

### 4.3 Cell structure (12 cells)

| # | Type | Content | Built at |
|---|---|---|---|
| 0 | markdown | title, pipeline overview, supported syntax, "Runtime, Run all" hint | `tools/build_notebook.py:35-43` |
| 1 | code | `!apt-get -qq install -y graphviz` and `!pip -q install graphviz` (Graphviz is usually preinstalled on Colab; this makes sure) | lines 44-47 |
| 2 | markdown | "Part 1: Regex validation and Thompson's construction" | line 48 |
| 3 | code | inlined `src/part1_thompson.py` | line 49 |
| 4 | markdown | "Part 2: NFA to DFA (subset construction) to minimized DFA" | line 50 |
| 5 | code | inlined `src/part2_dfa.py` | line 51 |
| 6 | markdown | "Drawing the state graphs (Graphviz)" | line 52 |
| 7 | code | inlined `src/visualize.py` | line 53 |
| 8 | markdown | "Pipeline: produces the 4 outputs" | line 54 |
| 9 | code | inlined `src/pipeline.py` | line 55 |
| 10 | markdown | "Run a test case" | lines 56-57 |
| 11 | code | the input cell (below) | lines 58-74 |

The last cell (`tools/build_notebook.py:58-74`) is the only notebook-specific
code:

1. `regex = input('Enter a regular expression: ').strip()` asks for the regex.
2. `run(regex, out_dir='outputs')` is called inside `try`.
3. `except RegexError` prints `Invalid regular expression: <message>` and
   nothing else. No files exist, exactly like the CLI.
4. On success it prints the NFA JSON, displays `nfa.png`, prints the DFA JSON,
   and displays `min_dfa.png`, using the in-memory `nfa`/`dfa` and the paths
   that `run` returns (`src/pipeline.py:34-36`). The four artifacts therefore
   appear in the order of the assignment.

### 4.4 Opening and running it on Colab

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
   `min_dfa.json`, `min_dfa.png` (right-click or the three-dot menu, Download).
   Colab storage is temporary and is deleted when the runtime ends, so download
   before closing.
6. To try another regex, run the last cell again (no need to rerun the others).
   It overwrites the files in `outputs/`.

An invalid input such as `[A-Za-z` prints the error and leaves `outputs/`
unchanged or empty.

---

## 5. The test suite

All tests use only `unittest` and live in `tests/`. Each file adds `src/` to
`sys.path` itself, so run them from the repository root:

```bash
python -m unittest discover -s tests          # all 24 tests, about 2 seconds
python -m unittest tests.test_part1 -v        # one file, verbose
python tests/test_part2.py                    # also works (each file has a __main__)
```

The Graphviz `dot` binary must be installed for the render tests.

| File | Tests | What they check |
|---|---|---|
| `tests/test_part1.py` | 10 | `test_invalid` / `test_valid`: syntax accepted and rejected (`tests/test_part1.py:65,71`). `test_a`, `test_ab`, `test_union`, `test_star`, `test_plus`, `test_opt` compare the exact JSON of each Thompson fragment (`:77-113`), including state numbering. `test_labels` (`:119`) checks bracket and dot labels. `test_against_python_re` (`:125`) simulates the NFA JSON on every string up to length 5 and compares with Python's `re.fullmatch` |
| `tests/test_part2.py` | 10 | `LabelTests` (`:116`): `label_to_chars` / `chars_to_label` round trip and no ranges across digit/upper/lower. `DfaTests` (`:132`): the lecture example gives 3 then 2 states with the expected transitions, overlapping labels (`a-z` vs `a`) are split correctly, known minimal sizes, `minimize_dfa` is idempotent, values are strings, names are BFS `S0..`, and language equivalence of NFA, DFA and min-DFA on short words. `RenderTests` (`:183`): `render_fsm` creates exactly the expected PNGs |
| `tests/test_end_to_end.py` | 4 | regex to NFA to DFA to min-DFA compared with `re.fullmatch` for all strings up to length 4 (`check`, `:56`). `test_assignment_examples` (`:68`) uses the regexes from the assignment text, `test_random_regexes` (`:74`) generates 300 random regexes with a fixed seed, `test_known_minimal_sizes` (`:81`) pins sizes such as `(a|b)*abb` = 4 and `(1|0)*1` = 2, `test_pipeline_writes_four_files` (`:87`) runs `pipeline.run` in a temporary directory and checks that exactly the four files appear |

Notes:

- The strategy is *oracle testing*: Python's `re` module is the oracle for the
  language, so the tests do not depend on our own construction being right.
  They also check structure (state counts, exact JSON) where the lecture
  fixes the answer.
- `test_render_scratch` (`tests/test_part2.py:193`) writes two extra PNGs
  into `SCRATCH` (`tests/test_part2.py:13`: a `regex_dfa_test_renders` folder in
  the system temp directory) for manual inspection. It never touches the repository.
- `test_pipeline_writes_four_files` is the regression test for the output
  contract of section 2.

---

## 6. The architecture diagram: `docs/architecture.drawio`

The file is plain, uncompressed draw.io XML (an `<mxfile>` with four
`<diagram>` pages), so it is diff-friendly in git.

**Viewing and editing**

- Browser: open <https://app.diagrams.net>, choose *File, Open from device*,
  and pick `docs/architecture.drawio`. Use *File, Save as* (or Export as, PNG
  or SVG or PDF) to get a copy. The page tabs are at the bottom.
- VS Code: install the **Draw.io Integration** extension (by hediet), then
  open the `.drawio` file; it opens in the editor and saves back to the same
  file. Changes show up in `git diff` as XML.
- Colour code used on every page: blue = Part 1, green = Part 2, orange =
  drawing (Graphviz), gray = entry points / glue / tests, yellow = files,
  purple = external dependencies, red = error path. Each page has a legend.

**Pages**

1. **System pipeline.** The whole flow. The user input (Colab cell or CLI)
   enters `pipeline.run`. The Part 1 container holds `parse` (validate, raise
   `RegexError`), the AST, `build_nfa` (Thompson), and `nfa_to_json`, and
   produces `nfa.json` (document shape) and `nfa.png`. The Part 2 container
   holds `_read_fsm`, `_split_classes`, `nfa_json_to_dfa`, `minimize_dfa`,
   and the label merge with BFS rename, and produces `min_dfa.json` and
   `min_dfa.png`. A dashed arrow shows that Part 2 re-reads `nfa.json` from
   disk. `visualize.render_fsm` is drawn once as a shared component feeding
   both PNGs. The red path shows `RegexError`, which yields only an error
   message and no files.
2. **Module dependencies.** `convert.py` and the tests import
   `src/pipeline.py`, which imports `part1_thompson`, `part2_dfa`, and
   `visualize`. `visualize` imports the `graphviz` package, which runs the
   `dot` binary. The dashed arrows show `tools/build_notebook.py` reading
   `src/*.py` (it uses `nbformat`) and writing `Regex_to_DFA.ipynb`, with the
   module sources inlined and local imports removed, and that the notebook
   installs Graphviz itself.
3. **Thompson rules.** Six small NFAs drawn with circles for states and a
   double circle for the accept state, as in the lecture: symbol, concatenation
   (single ε edge), union, star, plus (star without the skip edge `s` to `f`),
   and optional (star without the loop edge). The edge names match
   `build_nfa` (`src/part1_thompson.py:164`).
4. **NFA to DFA to min-DFA.** The lecture example `(1|0)*1`. The 10-state
   NFA (letters A to J, with the mapping to the JSON names `S0..S9` in a note),
   the 3-state DFA from subset construction (sets `ABCDHI`, `BCDFGHI`,
   `BCDEGHIJ`), and the 2-state minimized DFA in which the first two states
   merge. The sets and transitions were computed by running the real
   `regex_to_nfa_json`, `nfa_json_to_dfa` and `minimize_dfa`, and the
   generator script asserted that they match the drawn data.

If you change the algorithms, pages 1 and 2 need an update only when function
names or imports change; pages 3 and 4 are fixed by the lecture rules.
