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

## Running it locally from the command line
You need Python 3, the Graphviz `dot` binary, and the `graphviz` Python package (`pip install graphviz`).

```bash
python convert.py "[A-Za-z]+[0-9]*"           # writes to ./outputs
python convert.py "(a|b)*abb" -o some_folder
python -m unittest discover -s tests          # 24 tests
```

## Documentation (concepts + code)
Start at [`docs/01_overview.md`](docs/01_overview.md). Each doc explains the theory, then points at the exact lines that implement it.

| Doc | Topic |
|---|---|
| [01 Overview](docs/01_overview.md) | pipeline, file map, JSON format, design decisions |
| [02 Part 1](docs/02_part1_regex_parsing_and_thompson.md) | grammar, validation, AST, every Thompson rule |
| [03 Part 2](docs/03_part2_subset_construction_and_minimization.md) | ε-closure, subset construction, minimization |
| [04 Viz / notebook / CLI](docs/04_visualization_notebook_and_cli.md) | Graphviz, pipeline, notebook generation, tests |
| [05 Worked example](docs/05_worked_example.md) | `(1\|0)*1` and `(a\|b)*abb` traced step by step against the lecture |
| [06 Open issue](docs/06_open_issue_stacked_quantifiers.md) | decision log: every ambiguous requirement, our choice and defense (stacked quantifiers `a**`, `a+?` are rejected) |
| [architecture.drawio](docs/architecture.drawio) | 4-page system diagram (open at [app.diagrams.net](https://app.diagrams.net) → *File → Open from device*) |

## Layout
| Path | What |
|---|---|
| `src/part1_thompson.py` | regex validation (recursive descent) and Thompson's construction |
| `src/part2_dfa.py` | ε-closure / move, subset construction, partition-refinement minimization |
| `src/visualize.py` | Graphviz drawing (accepting states use a double circle) |
| `src/pipeline.py` | `run(regex, out_dir)` produces the 4 outputs |
| `convert.py` | command-line tool |
| `Regex_to_DFA.ipynb` | Colab notebook, generated from `src/` by `python tools/build_notebook.py` |
| `examples/` | sample outputs for a few regexes |
| `DESIGN.md` | every design decision (the Thompson rules, JSON conventions and so on) |

If you edit anything in `src/`, rebuild the notebook with `python tools/build_notebook.py`.

## Key conventions (details in DESIGN.md)
- **Thompson rules follow the lecture slides.** Concatenation adds an ε edge. `A+` is `A*` without the skip edge, and `A?` is `A*` without the loop-back edge.
- **Bracket edge labels.** A bracket becomes one edge labeled with its contents (`[0-9]` → `0-9`), and `.` becomes one edge labeled `.`.
- **NFA JSON.** Multiple targets are written as a list, e.g. `"ε": ["S1", "S3"]`. The epsilon key is `"ε"`.
- **DFA.** There is no dead state. Overlapping character sets are split into non-overlapping ranges, so the DFA stays correct.
