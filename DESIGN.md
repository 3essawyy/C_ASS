# Design spec — Regex → NFA (Thompson) → Minimized DFA

Python 3, standard library only for the algorithms. `graphviz` (Python package + `dot` binary) is used **only** for drawing.

## Files
| File | Contents |
|---|---|
| `src/part1_thompson.py` | regex validation/parsing + Thompson construction + NFA JSON |
| `src/part2_dfa.py` | NFA JSON → DFA (subset construction) → minimized DFA JSON |
| `src/visualize.py` | draw any FSM JSON (NFA or DFA) to PNG |
| `src/pipeline.py` | `run(regex, out_dir)` → writes the 4 outputs |
| `convert.py` | CLI: `python convert.py "[A-Za-z]+[0-9]*"` |
| `Regex_to_DFA.ipynb` | Colab notebook (all code inlined; last cell takes the input) |

## Agreed decisions
1. **Supported syntax**: alphanumeric literals, `|`, `(...)`, `[...]` (single chars and ranges), `.`, `?`, `*`, `+`. Anything else → invalid.
2. **Precedence**: postfix (`* + ?`) > concatenation > `|`. Binary, left‑associative: `a|b|c` = `(a|b)|c`, `abc` = `(ab)c`.
3. **Thompson rules** (from lecture slides; each rule creates its new states in the order listed):
   - symbol `x` (literal / class / dot): new `s`, new `f`; `s -x-> f`.
   - concat `AB`: `A.accept -ε-> B.start` (no merging). start=A.start, accept=B.accept.
   - union `A|B`: new `s`; `s -ε-> A.start`, `s -ε-> B.start`; new `f`; `A.accept -ε-> f`, `B.accept -ε-> f`.
   - star `A*`: new `s`, new `f`; `s -ε-> A.start`, `A.accept -ε-> A.start`, `A.accept -ε-> f`, `s -ε-> f`.
   - plus `A+`: same as star **without** `s -ε-> f`.
   - optional `A?`: same as star **without** the loop `A.accept -ε-> A.start`.
4. **Edge labels**: literal → the char (`"a"`); dot → `"."`; bracket → the bracket's inner text exactly as written (`[A-Za-z]` → `"A-Za-z"`, `[a-cA-C5]` → `"a-cA-C5"`, `[0-9]` → `"0-9"`). Epsilon → `"ε"`.
   Label interpretation (used by part 2): `"ε"` epsilon; `"."` any of the 62 alphanumerics; 1-char label = that char; longer label = class made of `x-y` ranges and single chars.
5. **NFA JSON**: exactly the given format; a transition value is a string when there is one target and a **list** of strings when there are several. Keys inside a state: `isTerminatingState` first, then labels in insertion order. States renamed `S0..Sn` in BFS order from the start state (S0 = start), following transitions in insertion order.
6. **DFA**: no dead/trap state (missing transition = reject). Overlapping character sets are split into disjoint classes so the DFA is correct; after minimization, all symbols that go from one state to the same target are merged into one label, written compactly (runs of ≥3 consecutive chars in the same category as `x-y`, else chars listed; all 62 alphanumerics → `"."`). DFA values are always plain strings. States renamed `S0..Sn` in BFS order (S0 = start).
7. **Minimization**: partition refinement exactly as in the slides: start with {accepting, non‑accepting}, split groups whose members go to different groups on some symbol (a missing transition counts as its own "nowhere" group), repeat until stable.
8. **Graphs**: Graphviz, left‑to‑right; accepting states = double circle, others = circle; invisible start node with an arrow into the start state; parallel edges between the same pair of states drawn as one edge with comma‑joined labels.
9. **Invalid regex examples** (must be rejected with a clear message): `""`, `[A-Za-z`, `a)`, `(a`, `()`, `[]`, `a||b`, `|a`, `a|`, `*a`, `(|a)`, `(*a)`, `a-b` (literal `-` outside bracket), `[z-a]`, `[a-]`, `[-a]`, `[a-Z]`, `a b`, `a$`.
