# Regex → NFA (Thompson) → Minimized DFA

CMPS403 Languages and Compilers programming assignment.

## Running it on Google Colab (the required deliverable)
1. Upload `Regex_to_DFA.ipynb` to Colab (*File → Upload notebook*).
2. Choose *Runtime → Run all*.
3. The last cell asks for a regex. Type one, for example `[A-Za-z]+[0-9]*`.
   The cell writes and displays the 4 outputs, all in `outputs/`:
   - `nfa.json`: Part 1 JSON
   - `nfa.png`: Part 1 graph
   - `min_dfa.json`: Part 2 JSON
   - `min_dfa.png`: Part 2 graph

   An invalid regex such as `[A-Za-z` prints an error message and produces no files.

## Running the tests locally
You need Python 3 and `pytest`. The 3 PNG tests also need the Graphviz `dot` binary and `pip install graphviz`.

```bash
python -m pytest tests -q                     # 24 tests, run against the notebook's code cells
```

## Documentation (concepts + code)
Start at [`docs/01_overview.md`](docs/01_overview.md). Each doc explains the theory, then points at the exact lines that implement it.

| Doc | Topic |
|---|---|
| [01 Overview](docs/01_overview.md) | pipeline, file map, JSON format, design decisions |
| [02 Part 1](docs/02_part1_regex_parsing_and_thompson.md) | grammar, validation, AST, every Thompson rule |
| [03 Part 2](docs/03_part2_subset_construction_and_minimization.md) | ε-closure, subset construction, minimization |
| [04 Viz / notebook](docs/04_visualization_and_tests.md) | Graphviz, pipeline, notebook, tests |
| [05 Worked example](docs/05_worked_example.md) | `(1\|0)*1` and `(a\|b)*abb` traced step by step against the lecture |
| [06 Open issue](docs/06_open_issue_stacked_quantifiers.md) | decision log: every ambiguous requirement, our choice and defense (stacked quantifiers `a**`, `a+?` are rejected) |
| [08 Architecture](docs/08_architecture_v2.md) + [architecture_v2.drawio](docs/architecture_v2.drawio) | the notebook cells as modules, and a 4-page system diagram (open at [app.diagrams.net](https://app.diagrams.net) → *File → Open from device*) |

## Layout
| Path | What |
|---|---|
| `Regex_to_DFA.ipynb` | the deliverable: Part 1 (parse + Thompson), Part 2 (subset construction + minimization), drawing, glue, input cell |
| `tests/` | 24 tests; `conftest.py` loads the notebook's code cells, so the tests check the notebook itself |
| `examples/` | sample outputs for a few regexes |
| `DESIGN.md` | every design decision (the Thompson rules, JSON conventions and so on) |

The notebook is the only copy of the code. Edit its cells directly and rerun the tests.

## Key conventions (details in DESIGN.md)
- **Thompson rules follow the lecture slides.** Concatenation adds an ε edge. `A+` is `A*` without the skip edge, and `A?` is `A*` without the loop-back edge.
- **Bracket edge labels.** A bracket becomes one edge labeled with its contents (`[0-9]` → `0-9`), and `.` becomes one edge labeled `.`.
- **NFA JSON.** Multiple targets are written as a list, e.g. `"ε": ["S1", "S3"]`. The epsilon key is `"ε"`.
- **DFA.** There is no dead state. Overlapping character sets are split into non-overlapping ranges, so the DFA stays correct.
