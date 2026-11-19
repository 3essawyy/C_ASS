# Overview & Architecture

This is the entry point of the study documentation. It explains **what problem the repo solves**, **how the pieces fit together**, and **where to find each idea in the code**. Every other document goes deeper into one piece.

All line numbers are `src/file.py:LINE` and were checked against the files in this repo.

---

## 1. The problem and where it sits in a compiler

The first phase of a compiler is **lexical analysis** (the *scanner* or *lexer*). It turns a stream of characters into a stream of tokens (identifiers, numbers, keywords, ...). Each token class is described by a **regular expression**, for example an identifier such as `[A-Za-z]+[0-9]*`.

A scanner generator (lex/flex) does not interpret the regex directly. The lecture's pipeline is:

```
 regular expression
        |  Thompson's construction            (Part 1, this repo)
        v
      NFA  (with epsilon edges)
        |  subset construction                (Part 2)
        v
      DFA
        |  partition-refinement minimization  (Part 2)
        v
  minimized DFA
        |  encode the transition function as a table
        v
  table-driven scanner  (a tiny loop: state = table[state][char])
```

**Why this order?**

* A regex is easy for a human to write, but hard to execute.
* An NFA is easy to build *mechanically* from a regex (Thompson), but hard to run fast because it may be in many states at once.
* A DFA is trivial to run (one table lookup per character) but can be big.
* Minimization makes the DFA as small as possible, so the table is small.

**What this repo does:** it implements the first four boxes (regex to minimized DFA). It stops at the DFA, writes it as JSON, and draws PNG pictures. The last box (the scanner loop) is not part of the assignment.

| Part | Input | Output | Document |
|---|---|---|---|
| Part 1 | regex string | NFA JSON + `nfa.png` | [02_part1_regex_parsing_and_thompson.md](02_part1_regex_parsing_and_thompson.md) |
| Part 2 | NFA JSON | minimized DFA JSON + `min_dfa.png` | [03_part2_subset_construction_and_minimization.md](03_part2_subset_construction_and_minimization.md) |

---

## 2. Data flow

The Mermaid chart below names the function that performs every arrow. (GitHub renders it automatically.)

```mermaid
flowchart TD
    A["input string<br/>e.g. [A-Za-z]+[0-9]*"] -->|"parse()<br/>part1_thompson.py:135<br/>validates while parsing"| B["AST<br/>nested tuples"]
    B -->|"build_nfa()<br/>part1_thompson.py:164"| C["NFA object<br/>start, accept, transitions list"]
    C -->|"nfa_to_json()<br/>part1_thompson.py:208<br/>BFS rename S0..Sn"| D["NFA dict"]
    D -->|"json.dump()<br/>pipeline.py:20"| E[("nfa.json")]
    D -->|"render_fsm()<br/>visualize.py:29"| P1[("nfa.png")]
    E -->|"json.load()<br/>pipeline.py:25<br/>read back from the file"| F["NFA dict (from file)"]
    F -->|"nfa_json_to_dfa()<br/>part2_dfa.py:193<br/>subset construction"| G["DFA dict"]
    G -->|"minimize_dfa()<br/>part2_dfa.py:241<br/>partition refinement"| H["minimized DFA dict"]
    H -->|"json.dump()<br/>pipeline.py:30"| I[("min_dfa.json")]
    H -->|"render_fsm()<br/>visualize.py:29"| P2[("min_dfa.png")]
```

Notes:

* `regex_to_nfa_json()` (`src/part1_thompson.py:240`) is a one-line convenience wrapper for the first three arrows. `nfa_json_to_min_dfa()` (`src/part2_dfa.py:292`) wraps the two Part 2 arrows. `run()` (`src/pipeline.py:10`) chains everything.
* The NFA is **written to a file and read back** (`src/pipeline.py:24-27`), even though we already have the dict in memory. This is deliberate: the assignment says Part 2 takes the NFA *file* as input, so the code proves that Part 2 only depends on the file format.
* Validation is **not a separate pass**. `parse()` is a recursive-descent parser that raises `RegexError` the moment something is wrong; if it returns, the regex was valid. Because `parse` runs first, an invalid regex produces **no files at all** (`src/pipeline.py:14` docstring, line 16 is the call).

---

## 3. File-by-file map

```
C_ASS/
  convert.py              CLI entry point
  src/
    part1_thompson.py     regex -> AST -> Thompson NFA -> NFA JSON
    part2_dfa.py          NFA JSON -> DFA -> minimized DFA JSON
    visualize.py          any FSM JSON -> PNG (Graphviz)
    pipeline.py           run(regex, out_dir): glue, writes the 4 outputs
  tools/build_notebook.py generates Regex_to_DFA.ipynb from src/
  Regex_to_DFA.ipynb      the Colab deliverable (generated, do not edit by hand)
  tests/                  24 unittest tests (part1, part2, end-to-end)
  examples/               sample outputs for five regexes
  docs/                   this documentation
  DESIGN.md  README.md    decisions / quick start
```

| File | Purpose | Key public functions (line) | Called by |
|---|---|---|---|
| `src/part1_thompson.py` | Validate and parse the regex; build the Thompson NFA; produce NFA JSON. | `parse` (135), `build_nfa` (164), `nfa_to_json` (208), `regex_to_nfa_json` (240); class `RegexError` (21), class `NFA` (147) | `pipeline.run`; tests |
| `src/part2_dfa.py` | Read an NFA JSON; epsilon-closure and move; subset construction; minimization; compact labels. | `nfa_json_to_dfa` (193), `minimize_dfa` (241), `nfa_json_to_min_dfa` (292), `label_to_chars` (34), `chars_to_label` (62) | `pipeline.run`; tests |
| `src/visualize.py` | Draw an FSM JSON (NFA or DFA, same format) as a left-to-right PNG. Accepting state = double circle. | `render_fsm` (29); helper `_edges` (10) | `pipeline.run` |
| `src/pipeline.py` | Glue: Part 1, write `nfa.json`/`nfa.png`, read it back, Part 2, write `min_dfa.json`/`min_dfa.png`. Re-exports `RegexError`. | `run` (10) | `convert.py`; notebook last cell |
| `convert.py` | Command-line wrapper: `python convert.py "<regex>" [-o dir]`. Prints the 4 paths, or `Invalid regular expression: ...` and exit code 1 (`convert.py:22-26`). | `main` (17) | the user |
| `tools/build_notebook.py` | Concatenates the four `src/` modules into one notebook (one code cell each), strips cross-module `from part1_thompson import ...` lines, adds the input cell. | `module_cell` (20), `main` (32) | the developer, after any `src/` change |

Dependencies between modules (arrows mean "imports"):

```
convert.py --> pipeline --> part1_thompson
                       |--> part2_dfa
                       '--> visualize
```

`part1_thompson` and `part2_dfa` import nothing from each other. They share only the JSON format, which is the whole point of the design. Only `visualize.py` uses a third-party package (`graphviz`); the algorithms use only the standard library (`DESIGN.md`, first paragraph).

The notebook generator removes lines matching `LOCAL_IMPORT` (`tools/build_notebook.py:16-17`) because in a notebook every function lives in one global namespace. Details are in [04_visualization_notebook_and_cli.md](04_visualization_notebook_and_cli.md).

---

## 4. The JSON format

Both the NFA and the DFA use the **same** format, which is why one `render_fsm` draws both.

```json
{
  "startingState": "S0",
  "S0": { "isTerminatingState": false, "a": "S1" },
  "S1": { "isTerminatingState": true }
}
```

* `"startingState"`: name of the start state (always `"S0"` in our output).
* One key per state (`"S0"`, `"S1"`, ...). Each value is an object with
  * `"isTerminatingState"`: `true` for the accepting state(s);
  * every other key is a **transition label**, whose value is the target state.

That is the assignment's format. We needed to document a few **extensions** because the assignment's format alone cannot express everything a Thompson NFA contains:

| Extension | Example | Why it is needed |
|---|---|---|
| **List value for several targets** | `"ε": ["S1", "S3"]` | A JSON object cannot repeat a key. A Thompson union/star state has *two* ε edges, so the targets must be collected into a list. A single target stays a plain string (`"ε": "S5"`). Done at `src/part1_thompson.py:233-235`. The reader accepts both forms (`_targets`, `src/part2_dfa.py:89`). |
| **The `"ε"` key** | `"ε": "S2"` | Epsilon moves have to be written somehow. We use the Greek letter itself as the label. The files are written with `ensure_ascii=False` (`src/pipeline.py:21`) so it appears as `ε`, not `ε`. |
| **Class labels** | `"A-Za-z"`, `"0-9"`, `"a-cA-C5"` | A bracket `[A-Za-z]` is *one* edge, labeled with the text between the brackets. Writing 52 separate edges would make the picture unreadable. Part 2 expands a label into a character set with `label_to_chars` (`src/part2_dfa.py:34`). |
| **`.` label** | `"."` | The wildcard is one edge as well; Part 2 treats it as "any of the 62 alphanumerics". |
| **Compact DFA labels** | `"0-9"`, `"."` | After minimization, all symbols from one state to the same target are merged into one label (`chars_to_label`, `src/part2_dfa.py:62`). DFA values are always plain strings. |

Key order inside a state: `isTerminatingState` first, then labels in insertion order (`src/part1_thompson.py:230-235`).

A real example (the NFA for `a|b`, produced by the code):

```json
{"startingState": "S0",
 "S0": {"isTerminatingState": false, "ε": ["S1", "S2"]},
 "S1": {"isTerminatingState": false, "a": "S3"},
 "S2": {"isTerminatingState": false, "b": "S4"},
 "S3": {"isTerminatingState": false, "ε": "S5"},
 "S4": {"isTerminatingState": false, "ε": "S5"},
 "S5": {"isTerminatingState": true}}
```

---

## 5. Design decisions

The authoritative list is in [`DESIGN.md`](../DESIGN.md) ("Agreed decisions", numbered 1-9). Each decision with the reason for it:

| # | Decision (DESIGN.md item) | Rationale |
|---|---|---|
| 1 | **Supported syntax** is only alphanumerics, `\|`, `( )`, `[ ]`, `.`, `?`, `*`, `+`. Anything else is invalid. | Matches the assignment; keeps the grammar tiny so that every character has exactly one meaning. No escapes, no `^`, no `{m,n}`. |
| 2 | **Precedence** postfix > concatenation > `\|`; binary operators are **left-associative**. | Standard regex convention (`ab\|c` means `(ab)\|c`). Left-associativity gives a deterministic AST and therefore deterministic state numbering. See [02](02_part1_regex_parsing_and_thompson.md). |
| 3 | **Thompson rules exactly as in the lecture slides**, each rule creating its states in a fixed order. | The TA can compare our picture with the slides. Fixed creation order makes the output reproducible. |
| 3a | **Concatenation uses an ε edge** (no state merging). | That is how the slides draw it; also the simplest way to guarantee a fragment never shares states with another. |
| 3b | `A+` = `A*` without the skip edge; `A?` = `A*` without the loop edge. | Reuses one skeleton, easy to explain and verify. |
| 4 | **Edge labels**: char, `.`, or bracket text as written; ε is `"ε"`. | One edge per symbol/class keeps NFA small and readable. |
| 5 | **NFA JSON**: list for several targets, string for one; states renamed `S0..Sn` in **BFS** order from the start. | Deterministic, human-friendly names; S0 is always the start. |
| 6 | **DFA has no dead state.** Overlapping sets are split into disjoint classes; labels are merged and written compactly. | A missing transition means reject, which keeps the picture clean. Splitting overlaps (e.g. `[a-c]` vs `b`) is required for correctness. |
| 7 | **Minimization** is partition refinement as in the slides; a missing transition counts as its own "nowhere" group. | Same algorithm the TA knows; "nowhere" handling is needed because there is no dead state. |
| 8 | **Graphs**: Graphviz, left-to-right, double circle for accepting, invisible start node with arrow, parallel edges merged with comma-joined labels. | Standard textbook look. |
| 9 | **Invalid regex list** (`""`, `[A-Za-z`, `a)`, `(a`, `()`, `[]`, `a\|\|b`, ...) must be rejected with a clear message including the position. | Required by the assignment; also tested. |

Other choices that are in the code but not numbered in DESIGN.md:

* ASCII-only alphanumerics: `ALNUM` is built from `string.ascii_letters + string.digits` (`src/part1_thompson.py:18`) because Python's `str.isalnum()` also accepts accented/unicode letters.
* Range ends must be in the same category (digit/lower/upper) and ordered (`_category`, `src/part1_thompson.py:31`).
* The NFA is read back from its file (`src/pipeline.py:24-27`), see section 2.

Discrepancy between code and docs: none found that changes behavior. One small wording difference: DESIGN.md lists `a|` among the "must be rejected" examples; it **is** rejected, but the message says "unexpected end of regex ..." rather than "empty alternative" (see the error table in [02](02_part1_regex_parsing_and_thompson.md)).

---

## 6. How to run

### Google Colab (the required deliverable)

1. Upload `Regex_to_DFA.ipynb` to Colab (*File, Upload notebook*).
2. *Runtime, Run all*.
3. The last cell asks for a regex (`input(...)`), then writes and displays the four outputs in `outputs/`: `nfa.json`, `nfa.png`, `min_dfa.json`, `min_dfa.png`. An invalid regex prints `Invalid regular expression: ...` and writes nothing.

The notebook is **generated**: after editing anything in `src/`, run `python tools/build_notebook.py` (needs `nbformat`).

### Command line

Needs Python 3, the Graphviz `dot` binary and `pip install graphviz`.

```bash
python convert.py "[A-Za-z]+[0-9]*"           # writes to ./outputs
python convert.py "(a|b)*abb" -o some_folder
```

### Tests

```bash
python -m unittest discover -s tests          # 24 tests: part1 (10), part2 (10), end-to-end (4)
```

(Running them in this repo printed `Ran 24 tests ... OK`.) Pure-algorithm tests need no Graphviz.

### Examples

`examples/` holds precomputed outputs for `(a|b)*abb`, `a.c?`, `((ABC)|(abc))`, `(1|0)*1` (the lecture example) and `[A-Za-z]+[0-9]*`. Each folder has `regex.txt`, `nfa.json`, `nfa.png`, `min_dfa.json`, `min_dfa.png`.

### Architecture diagram

`docs/architecture.drawio` is an editable diagram of the system. It is a draw.io file: open it by going to **app.diagrams.net**, choosing *Open Existing Diagram*, and picking the file (or drag the file onto the page).

---

## 7. Reading order

1. **`01_overview.md`** (this file): the big picture, file map, JSON format, decisions.
2. [`02_part1_regex_parsing_and_thompson.md`](02_part1_regex_parsing_and_thompson.md): grammar, recursive-descent parser, validation errors, AST, Thompson rules, BFS naming.
3. [`03_part2_subset_construction_and_minimization.md`](03_part2_subset_construction_and_minimization.md): epsilon-closure, `move`, subset construction, class splitting, partition refinement.
4. [`04_visualization_notebook_and_cli.md`](04_visualization_notebook_and_cli.md): Graphviz drawing, `pipeline.run`, CLI, how the notebook is generated.
5. [`05_worked_example.md`](05_worked_example.md): one regex followed end to end, with all intermediate tables.
6. [`06_open_issue_stacked_quantifiers.md`](06_open_issue_stacked_quantifiers.md): **decision log**. Every ambiguous requirement (brackets, stacked quantifiers like `a**`, spaces, JSON shapes, ...) with our choice and its defense.
7. [`architecture.drawio`](architecture.drawio): the system diagrams (open at app.diagrams.net).

Suggested path before meeting the TA: read 01, then 02, then trace a tiny regex such as `a|b` by hand through 05 while keeping the code open.
