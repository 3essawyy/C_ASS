# 10. One JSON, end to end

This file follows **one NFA JSON** through Part 2 and shows what each function does to it. Every value below comes from a real run of the notebook code (`regex_to_nfa_json`, `_read_fsm`, `_split_classes`, `_eps_closure`, `nfa_json_to_dfa`, `minimize_dfa`).

Regex used: `[a-c]x|[b-d]x`

It is small, but it shows every step: ε-edges, two overlapping labels that must be split into classes, a subset construction that creates three look-alike states, and a minimization that merges them.

```text
JSON (NFA) --_read_fsm--> (start, accepting, trans)
           --split--> classes
           --subset construction--> DFA (ids 0..n, classes)
           --_build_json--> DFA JSON
           --minimize_dfa--> min DFA JSON
```

---

## 0. The input: the NFA JSON

Produced by Part 1 (`regex_to_nfa_json("[a-c]x|[b-d]x")`) and saved to `nfa.json`:

```json
{
 "startingState": "S0",
 "S0": {"isTerminatingState": false, "ε": ["S1", "S2"]},
 "S1": {"isTerminatingState": false, "a-c": "S3"},
 "S2": {"isTerminatingState": false, "b-d": "S4"},
 "S3": {"isTerminatingState": false, "ε": "S5"},
 "S4": {"isTerminatingState": false, "ε": "S6"},
 "S5": {"isTerminatingState": false, "x": "S7"},
 "S6": {"isTerminatingState": false, "x": "S8"},
 "S7": {"isTerminatingState": false, "ε": "S9"},
 "S8": {"isTerminatingState": false, "ε": "S9"},
 "S9": {"isTerminatingState": true}
}
```

```mermaid
flowchart LR
    start(( )) --> S0
    S0 -->|ε| S1
    S0 -->|ε| S2
    S1 -->|"a-c"| S3
    S2 -->|"b-d"| S4
    S3 -->|ε| S5
    S4 -->|ε| S6
    S5 -->|x| S7
    S6 -->|x| S8
    S7 -->|ε| S9
    S8 -->|ε| S9
    S9((("S9")))
```

Three things to notice: a target is a string or a list, `ε` is an ordinary key, and `isTerminatingState` is a flag stored inside each state.

---

## 1. `_read_fsm`: JSON becomes plain Python

The JSON is flattened into three things, so the rest of the code never touches raw JSON again.

| Result | Value |
|---|---|
| `start` | `"S0"` (from `startingState`) |
| `accepting` | `{"S9"}` (states whose flag is true) |
| `trans` | `{state: [(label, target), ...]}` |

```python
trans = {
  "S0": [("ε","S1"), ("ε","S2")],
  "S1": [("a-c","S3")],   "S2": [("b-d","S4")],
  "S3": [("ε","S5")],     "S4": [("ε","S6")],
  "S5": [("x","S7")],     "S6": [("x","S8")],
  "S7": [("ε","S9")],     "S8": [("ε","S9")],
  "S9": [],
}
```

`_targets` is what turns `"ε": ["S1","S2"]` into two separate pairs. `startingState` and `isTerminatingState` are skipped as edges.

What changed: a list target became several `(label, target)` pairs; nothing else.

---

## 2. Splitting the edges: ε-edges and the rest

`nfa_json_to_dfa` separates the pairs into two views:

```python
eps      = {"S0": ["S1","S2"], "S3": ["S5"], "S4": ["S6"], "S7": ["S9"], "S8": ["S9"], ...}
labelled = {"S1": [("a-c","S3")], "S2": [("b-d","S4")], "S5": [("x","S7")], "S6": [("x","S8")], ...}
```

`eps` is only used by `_eps_closure`. `labelled` is used by `move`.

---

## 3. `_split_classes`: labels become the DFA alphabet

The labels are the distinct non-ε keys: `a-c`, `b-d`, `x`.

| char | in `a-c`? | in `b-d`? | in `x`? | signature |
|---|---|---|---|---|
| a | yes | | | {a-c} |
| b | yes | yes | | {a-c, b-d} |
| c | yes | yes | | {a-c, b-d} |
| d | | yes | | {b-d} |
| x | | | yes | {x} |

`b` and `c` share a signature, so no label can tell them apart.

```python
classes = [ {a}, {b,c}, {d}, {x} ]      # class 0, 1, 2, 3
```

What changed: three overlapping labels became four disjoint classes. From here on the DFA reads *classes*, not labels.

---

## 4. `_eps_closure` and `move`: the two building blocks

* `_eps_closure(S)`: everything reachable from `S` by ε-edges only, including `S` itself.
* `move(T, class)`: the NFA states reached from the set `T` by one edge whose label contains that class.

Start of the run: `_eps_closure(["S0"])` follows `S0 -ε-> S1, S2`, so the start DFA state is `{S0, S1, S2}`.

---

## 5. Subset construction: sets of NFA states become DFA states

Each DFA state is a *set* of NFA states. A worklist visits new sets, and for each one tries every class: `move`, then `_eps_closure`. An empty move is skipped (no dead state).

| DFA id | NFA set | accepting? | class | move | closure | goes to |
|---|---|---|---|---|---|---|
| D0 | {S0, S1, S2} | no | `{a}` | {S3} | {S3, S5} | D1 |
| | | | `{b,c}` | {S3, S4} | {S3, S4, S5, S6} | D2 |
| | | | `{d}` | {S4} | {S4, S6} | D3 |
| D1 | {S3, S5} | no | `{x}` | {S7} | {S7, S9} | D4 |
| D2 | {S3, S4, S5, S6} | no | `{x}` | {S7, S8} | {S7, S8, S9} | D5 |
| D3 | {S4, S6} | no | `{x}` | {S8} | {S8, S9} | D6 |
| D4 | {S7, S9} | **yes** (has S9) | | | | |
| D5 | {S7, S8, S9} | **yes** | | | | |
| D6 | {S8, S9} | **yes** | | | | |

Abstract DFA at this point (before any JSON):

```python
delta = {0: {0: 1, 1: 2, 2: 3},      # D0: {a}->D1, {b,c}->D2, {d}->D3
         1: {3: 4}, 2: {3: 5}, 3: {3: 6},
         4: {}, 5: {}, 6: {}}
accepting = {4, 5, 6}
```

What changed: ε-edges and the nondeterministic `S0` are gone. Every state now has at most one target per class.

---

## 6. `_build_json`: the abstract DFA is written as JSON

`_build_json(start=0, accepting, delta, classes, with_start_key=True)` does three things:

1. `outgoing(state)` pools the classes that share a target into one label (here nothing is pooled, so `{b,c}` is written `bc`: only two chars, under the 3 needed for a range).
2. A BFS from the start renames the states `S0, S1, ...`.
3. It writes `isTerminatingState` first, then the arrows.

```json
{
 "startingState": "S0",
 "S0": {"isTerminatingState": false, "a": "S1", "bc": "S2", "d": "S3"},
 "S1": {"isTerminatingState": false, "x": "S4"},
 "S2": {"isTerminatingState": false, "x": "S5"},
 "S3": {"isTerminatingState": false, "x": "S6"},
 "S4": {"isTerminatingState": true},
 "S5": {"isTerminatingState": true},
 "S6": {"isTerminatingState": true}
}
```

```mermaid
flowchart LR
    start(( )) --> S0
    S0 -->|a| S1
    S0 -->|bc| S2
    S0 -->|d| S3
    S1 -->|x| S4
    S2 -->|x| S5
    S3 -->|x| S6
    S4((("S4")))
    S5((("S5")))
    S6((("S6")))
```

This is a correct DFA, but it is not minimal: S1, S2, S3 behave the same, and so do S4, S5, S6.

---

## 7. `minimize_dfa`: the JSON is read back and shrunk

`minimize_dfa` takes this JSON as its input. It runs `_read_fsm` again, rebuilds the classes from the labels (`a`, `bc`, `d`, `x` give `{a}`, `{b,c}`, `{d}`, `{x}` again) and builds `delta[state][class]`.

**Partition refinement.** Two states stay together only while their rows look alike.

| Round | Groups |
|---|---|
| start (accepting / not) | **0** = {S0, S1, S2, S3}, **1** = {S4, S5, S6} |
| round 1 | S0 has arrows to group 0 on `a`, `bc`, `d`; S1, S2, S3 only have `x` to group 1. S0 splits off: **0** = {S0}, **1** = {S1, S2, S3}, **2** = {S4, S5, S6} |
| round 2 | no group splits, stop |

The signature of S1, S2 and S3 is the same row: `(group, -1, -1, -1, group-of-target-on-x)`. A `-1` means "no transition on this class".

One state per group is kept (any member's arrows). Rebuilt with `_build_json`, the three classes that now all go from group 0 to group 1 are pooled back into one label, `a-d` (a run of four):

```json
{
 "startingState": "S0",
 "S0": {"isTerminatingState": false, "a-d": "S1"},
 "S1": {"isTerminatingState": false, "x": "S2"},
 "S2": {"isTerminatingState": true}
}
```

```mermaid
flowchart LR
    start(( )) --> S0
    S0 -->|"a-d"| S1
    S1 -->|x| S2
    S2((("S2")))
```

That is the final output, saved as `min_dfa.json`.

---

## Summary: what each step did to the JSON

| Step | Function | Input | Output | What changed |
|---|---|---|---|---|
| 1 | `_read_fsm` | NFA JSON | `(start, accepting, trans)` | JSON flattened; list targets split |
| 2 | `nfa_json_to_dfa` | `trans` | `eps`, `labelled` | ε-edges set apart |
| 3 | `_split_classes` | 3 labels | 4 classes | overlaps cut; the alphabet is fixed |
| 4 | `_eps_closure`, `move` | state sets | state sets | nondeterminism resolved |
| 5 | subset loop | NFA states | `delta` over ids 0..6 | 10 NFA states became 7 DFA states |
| 6 | `_build_json` | `delta`, classes | DFA JSON | classes pooled into labels; renamed S0..S6 |
| 7 | `minimize_dfa` | DFA JSON | min DFA JSON | 7 states merged into 3; classes pooled again into `a-d` |

State count over the whole run: **10 NFA states, then 7 DFA states, then 3 minimized states.** The label `a-c` / `b-d` pair became `a`, `bc`, `d` while the DFA was being built, and `a-d` once minimization showed those three arrows go to the same place.

> `_build_json` runs twice (steps 6 and 7). Both times it renames states and pools labels, which is why the JSON can be read straight back in as the input to the next stage.
