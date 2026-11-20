# Overview & Architecture

This is the entry point of the study documentation. It explains **what problem the repo solves**, **how the pieces fit together**, and **where to find each idea in the code**. Every other document goes deeper into one piece.

The code lives only in `Regex_to_DFA.ipynb`. Docs point at **cells** (numbered by position: 1 setup, 3 Part 1, 5 Part 2, 7 drawing, 9 glue `run()`, 11 input) and at function names, not line numbers, so they don't go stale when you edit.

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
    A["input string<br/>e.g. [A-Za-z]+[0-9]*"] -->|"parse()<br/>cell 3<br/>validates while parsing"| B["AST<br/>nested tuples"]
    B -->|"build_nfa()<br/>cell 3"| C["NFA object<br/>start, accept, transitions list"]
    C -->|"nfa_to_json()<br/>cell 3<br/>BFS rename S0..Sn"| D["NFA dict"]
    D -->|"json.dump()<br/>run(), cell 9"| E[("nfa.json")]
    D -->|"render_fsm()<br/>cell 7"| P1[("nfa.png")]
    E -->|"json.load()<br/>run(), cell 9<br/>read back from the file"| F["NFA dict (from file)"]
    F -->|"nfa_json_to_dfa()<br/>cell 5<br/>subset construction"| G["DFA dict"]
    G -->|"minimize_dfa()<br/>cell 5<br/>partition refinement"| H["minimized DFA dict"]
    H -->|"json.dump()<br/>run(), cell 9"| I[("min_dfa.json")]
    H -->|"render_fsm()<br/>cell 7"| P2[("min_dfa.png")]
```

Notes:

* `regex_to_nfa_json()` (cell 3) is a one-line convenience wrapper for the first three arrows. `nfa_json_to_min_dfa()` (cell 5) wraps the two Part 2 arrows. `run()` (cell 9) chains everything.
* The NFA is **written to a file and read back** (in `run()`), even though we already have the dict in memory. This is deliberate: the assignment says Part 2 takes the NFA *file* as input, so the code proves that Part 2 only depends on the file format.
* Validation is **not a separate pass**. `parse()` is a recursive-descent parser that raises `RegexError` the moment something is wrong; if it returns, the regex was valid. Because `parse` runs first, an invalid regex produces **no files at all** (`run()` calls `regex_to_nfa_json` before it creates the output folder).

---

## 3. File-by-file map

```
C_ASS/
  Regex_to_DFA.ipynb      the Colab deliverable and the only copy of the code
  tests/                  24 tests (part1, part2, end-to-end); conftest.py loads the notebook cells
  examples/               sample outputs for five regexes
  docs/                   this documentation
  DESIGN.md  README.md    decisions / quick start
```

| Notebook cell | Purpose | Key functions | Called by |
|---|---|---|---|
| 1 (setup) | Install the Graphviz `dot` binary and Python package on Colab. | none | the notebook |
| 3 (Part 1) | Validate and parse the regex; build the Thompson NFA; produce NFA JSON. | `parse`, `build_nfa`, `nfa_to_json`, `regex_to_nfa_json`; classes `RegexError`, `NFA` | `run`; tests |
| 5 (Part 2) | Read an NFA JSON; epsilon-closure and move; subset construction; minimization; compact labels. | `nfa_json_to_dfa`, `minimize_dfa`, `nfa_json_to_min_dfa`, `label_to_chars`, `chars_to_label` | `run`; tests |
| 7 (drawing) | Draw an FSM JSON (NFA or DFA, same format) as a left-to-right PNG. Accepting state = double circle. | `render_fsm`; helper `_edges` | `run` |
| 9 (glue) | Part 1, write `nfa.json`/`nfa.png`, read it back, Part 2, write `min_dfa.json`/`min_dfa.png`. | `run` | cell 11; tests |
| 11 (input) | Asks for a regex, calls `run`, prints and displays the 4 outputs. Prints `Invalid regular expression: ...` for a bad regex. | none | the user |

All cells share one namespace, so there are no imports between them. `parse`/`build_nfa` (Part 1) and `nfa_json_to_dfa` (Part 2) never call each other. They share only the JSON format, which is the whole point of the design. Only the drawing cell uses a third-party package (`graphviz`); the algorithms use only the standard library (`DESIGN.md`, first paragraph).

The tests load cells 3, 5, 7 and 9 through `tests/conftest.py`; details in [04_visualization_and_tests.md](04_visualization_and_tests.md).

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
| **List value for several targets** | `"ε": ["S1", "S3"]` | A JSON object cannot repeat a key. A Thompson union/star state has *two* ε edges, so the targets must be collected into a list. A single target stays a plain string (`"ε": "S5"`). Done in step 3 of `nfa_to_json`. The reader accepts both forms (`_targets`, cell 5). |
| **The `"ε"` key** | `"ε": "S2"` | Epsilon moves have to be written somehow. We use the Greek letter itself as the label. The files are written with `ensure_ascii=False` (in `run()`) so it appears as `ε`, not `ε`. |
| **Class labels** | `"A-Za-z"`, `"0-9"`, `"a-cA-C5"` | A bracket `[A-Za-z]` is *one* edge, labeled with the text between the brackets. Writing 52 separate edges would make the picture unreadable. Part 2 expands a label into a character set with `label_to_chars` (cell 5). |
| **`.` label** | `"."` | The wildcard is one edge as well; Part 2 treats it as "any of the 62 alphanumerics". |
| **Compact DFA labels** | `"0-9"`, `"."` | After minimization, all symbols from one state to the same target are merged into one label (`chars_to_label`, cell 5). DFA values are always plain strings. |

Key order inside a state: `isTerminatingState` first, then labels in insertion order (step 3 of `nfa_to_json`).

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
| 3b | `A+` = `A*` without the skip edge; `A?` = `A*` without the loop edge. | Same pieces as the star rule, so it is easy to explain and verify. In the code `star`, `plus` and `opt` are three separate cases of `build`. |
| 4 | **Edge labels**: char, `.`, or bracket text as written; ε is `"ε"`. | One edge per symbol/class keeps NFA small and readable. |
| 5 | **NFA JSON**: list for several targets, string for one; states renamed `S0..Sn` in **BFS** order from the start. | Deterministic, human-friendly names; S0 is always the start. |
| 6 | **DFA has no dead state.** Overlapping sets are split into disjoint classes; labels are merged and written compactly. | A missing transition means reject, which keeps the picture clean. Splitting overlaps (e.g. `[a-c]` vs `b`) is required for correctness. |
| 7 | **Minimization** is partition refinement as in the slides; a missing transition counts as its own "nowhere" group. | Same algorithm the TA knows; "nowhere" handling is needed because there is no dead state. |
| 8 | **Graphs**: Graphviz, left-to-right, double circle for accepting, invisible start node with arrow, parallel edges merged with comma-joined labels. | Standard textbook look. |
| 9 | **Invalid regex list** (`""`, `[A-Za-z`, `a)`, `(a`, `()`, `[]`, `a\|\|b`, ...) must be rejected with a clear message including the position. | Required by the assignment; also tested. |

Other choices that are in the code but not numbered in DESIGN.md:

* ASCII-only alphanumerics: `ALNUM` is built from `string.ascii_letters + string.digits` (top of cell 3) because Python's `str.isalnum()` also accepts accented/unicode letters.
* Range ends must be in the same category (digit/lower/upper) and ordered (`_category`, cell 3).
* The NFA is read back from its file (`run()`), see section 2.

Discrepancy between code and docs: none found that changes behavior. One small wording difference: DESIGN.md lists `a|` among the "must be rejected" examples; it **is** rejected, but the message says "unexpected end of regex ..." rather than "empty alternative" (see the error table in [02](02_part1_regex_parsing_and_thompson.md)).

---

## 6. How to run

### Google Colab (the required deliverable)

1. Upload `Regex_to_DFA.ipynb` to Colab (*File, Upload notebook*).
2. *Runtime, Run all*.
3. The last cell asks for a regex (`input(...)`), then writes and displays the four outputs in `outputs/`: `nfa.json`, `nfa.png`, `min_dfa.json`, `min_dfa.png`. An invalid regex prints `Invalid regular expression: ...` and writes nothing.

The notebook is edited directly: there is no generator and no separate source folder.

### Tests

```bash
python -m pytest tests -q                     # 24 tests: part1 (10), part2 (10), end-to-end (4)
```

They run the notebook's code. 21 need nothing but Python; the 3 that write PNGs need the Graphviz `dot` binary. Needs `pytest`.

### Examples

`examples/` holds precomputed outputs for `(a|b)*abb`, `a.c?`, `((ABC)|(abc))`, `(1|0)*1` (the lecture example) and `[A-Za-z]+[0-9]*`. Each folder has `regex.txt`, `nfa.json`, `nfa.png`, `min_dfa.json`, `min_dfa.png`.

### Architecture diagram

`docs/architecture_v2.drawio` (explained in [08](08_architecture_v2.md)) is an editable diagram of the system. It is a draw.io file: open it by going to **app.diagrams.net**, choosing *Open Existing Diagram*, and picking the file (or drag the file onto the page).

---

## 7. Reading order

1. **`01_overview.md`** (this file): the big picture, file map, JSON format, decisions.
2. [`02_part1_regex_parsing_and_thompson.md`](02_part1_regex_parsing_and_thompson.md): grammar, recursive-descent parser, validation errors, AST, Thompson rules, BFS naming.
3. [`03_part2_subset_construction_and_minimization.md`](03_part2_subset_construction_and_minimization.md): epsilon-closure, `move`, subset construction, class splitting, partition refinement.
4. [`04_visualization_and_tests.md`](04_visualization_and_tests.md): Graphviz drawing, `run()`, how the tests load the notebook.
5. [`05_worked_example.md`](05_worked_example.md): one regex followed end to end, with all intermediate tables.
6. [`06_open_issue_stacked_quantifiers.md`](06_open_issue_stacked_quantifiers.md): **decision log**. Every ambiguous requirement (brackets, stacked quantifiers like `a**`, spaces, JSON shapes, ...) with our choice and its defense.
7. [`architecture_v2.drawio`](architecture_v2.drawio): the system diagrams (open at app.diagrams.net).

Suggested path before meeting the TA: read 01, then 02, then trace a tiny regex such as `a|b` by hand through 05 while keeping the code open.
