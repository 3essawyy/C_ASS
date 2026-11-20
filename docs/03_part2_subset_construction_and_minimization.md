# Part 2 — NFA → DFA → minimized DFA

Reference: the submission notebook `Regex_to_DFA.ipynb`. Everything in this document lives in **cell 5** (headed "Part 2: NFA → DFA (subset construction) → minimized DFA"). It uses only the standard library, and no `re`. Code snippets are copied from that cell, so you can find every function by name with Ctrl+F.

Companion documents: [overview](01_overview.md), [Part 1: parsing and Thompson](02_part1_regex_parsing_and_thompson.md), [visualization / notebook / CLI](04_visualization_and_tests.md), [worked example `(1|0)*1`](05_worked_example.md), [notebook walkthrough](07_notebook_walkthrough.md).

Every output quoted below was produced by running cells 3 and 5 of the notebook (the cells' code executed in order). To reproduce one, run the last cell and type the regex.

## 0. The big picture

```mermaid
flowchart LR
    J[nfa.json] -->|_read_fsm| R[trans, accepting, start]
    R -->|_split_classes| C[disjoint classes]
    R --> S[subset construction<br/>nfa_json_to_dfa]
    C --> S
    S -->|_build_json| D[DFA JSON<br/>not minimal]
    D -->|minimize_dfa<br/>partition refinement| M[min_dfa.json]
```

| Stage | Function in cell 5 |
|---|---|
| constants and the 62-character alphabet | `EPSILON`, `DIGITS`, `UPPER`, `LOWER`, `ORDER`, `UNIVERSE`, `_RANK` |
| labels ↔ char sets | `label_to_chars`, `_category`, `_same_category`, `chars_to_label` |
| read JSON | `_targets`, `_start_of`, `_read_fsm` |
| split overlapping labels | `_split_classes` |
| rename + emit JSON | `_build_json` |
| ε-closure | `_eps_closure` |
| move + subset construction | `nfa_json_to_dfa` |
| minimization | `minimize_dfa` |
| one-call wrapper | `nfa_json_to_min_dfa` |

The call order is set by the glue function `run()` in cell 9 (the "Pipeline" cell): it writes `nfa.json`, **reads it back from disk**, and calls `nfa_json_to_min_dfa` on what it read, as the assignment says.

## 1. Reading the NFA JSON

Format (written by `nfa_to_json` in cell 3):

```json
{ "startingState": "S0",
  "S0": { "isTerminatingState": false, "ε": ["S1", "S2"] },
  "S3": { "isTerminatingState": false, "1": "S6" } }
```

Three irregularities the reader has to cope with:

1. A transition value is a **string** when there is one target and a **list** when there are several. `_targets` normalizes both to a list:
   ```python
   return [value] if isinstance(value, str) else list(value)
   ```
2. The ε edge is the key `"ε"` (the constant `EPSILON` at the top of cell 5). It is just another label until we split it off.
3. Not every top-level key is a state: `"startingState"` is a plain string. `_read_fsm` skips entries that are not dicts, and skips the `"isTerminatingState"` key inside a state.

`_read_fsm` returns `(start, accepting_set, trans)` where `trans[state]` is a flat list of `(label, target)` pairs. A state with `"ε": ["S1","S2"]` therefore contributes two pairs `("ε","S1")`, `("ε","S2")`.

The start state is `startingState` if present, else `"S0"` (`_start_of`). The `S0` default exists so the cell also accepts hand-written NFAs without a `startingState` key, as the assignment's format names the start `S0`. The output copies `startingState` only if the input had it (the last argument of `_build_json`).

## 2. What a label means: `label_to_chars`

Part 1 labels an edge with the text of the regex atom, so Part 2 must turn that text into a **set of characters**.

| Label | Meaning | Resulting set |
|---|---|---|
| `"ε"` | epsilon (never passed to `label_to_chars`) | — |
| `"a"` | one literal | `{a}` |
| `"."` | any alphanumeric | `UNIVERSE`, the 62 chars `0-9A-Za-z` |
| `"0-9"` | a range | `{0..9}` |
| `"a-cA-C5"` | class: ranges and single chars | `{a,b,c,A,B,C,5}` |

The core of `label_to_chars`:

```python
if label == ".":
    return UNIVERSE
...
if i + 2 < len(label) and label[i + 1] == "-":     # x-y is a range
    lo, hi = label[i], label[i + 2]
    for c in ORDER:
        if lo <= c <= hi and _same_category(lo, c) and _same_category(c, hi):
            chars.add(c)
    i += 3
else:
    chars.add(label[i]); i += 1
```

* The universe is fixed to the 62 alphanumerics in the canonical order digits, upper, lower (`DIGITS + UPPER + LOWER = ORDER`). `_RANK` maps each character to its position in `ORDER` and is the sort key, so output is deterministic:
  ```python
  _RANK = {}                       # char -> its position in ORDER: '0' -> 0, '9' -> 9, 'A' -> 10, ... 'z' -> 61
  for i, c in enumerate(ORDER):
      _RANK[c] = i
  ```
* A `-` is a range operator only when it sits between two chars. Otherwise it is just a char. (Part 1 rejects `a-b` outside brackets and `[a-]`, so in practice only real ranges reach here.)
* `_same_category` forbids ranges that cross digit/upper/lower. `0-z` is meaningless, and it silently yields the empty set (`frozenset()`) rather than raising an error (see the notes at the end).

## 3. Why the alphabet must be split into disjoint classes

### 3.1 The theory gap

In the lecture the NFA alphabet is a set of **atomic symbols** `Σ`; each edge carries exactly one symbol, and subset construction does `move(T, a)` for each `a ∈ Σ`.
Our NFA edges carry **sets** of characters (`a-z`, `.`). If we simply treated each *label string* as a symbol, two labels that overlap would be treated as unrelated symbols. That gives a wrong DFA.

> [!NOTE]
> The disjoint-classes idea is our own design, not from the lectures.

### 3.2 Worked example: `[a-z]+a`

The real NFA (type `[a-z]+a` into the last cell):

```json
{"startingState":"S0",
 "S0":{"isTerminatingState":false,"ε":"S1"},
 "S1":{"isTerminatingState":false,"a-z":"S2"},
 "S2":{"isTerminatingState":false,"ε":["S1","S3"]},
 "S3":{"isTerminatingState":false,"ε":"S4"},
 "S4":{"isTerminatingState":false,"a":"S5"},
 "S5":{"isTerminatingState":true}}
```

Labels in use: `a-z` and `a`. The letter `a` belongs to both.

**What would go wrong without the split** (treat `"a-z"` and `"a"` as two symbols):

| DFA state | NFA set | on `"a-z"` | on `"a"` |
|---|---|---|---|
| D0 | {S0,S1} | D1 | none |
| D1 | {S1,S2,S3,S4} | D1 | D2 = {S5} (accepting) |
| D2 | {S5} | none | none |

D1 now has two outgoing edges that both match the input `a`. That is not a DFA. If a simulator takes the first matching edge, then `ba` ends in D1 (not accepting) and is wrongly rejected; if it takes the other edge for `a`, it can never leave D2 and `baa` is wrongly rejected.

**With the split.** Two characters go in the same class iff exactly the same set of labels contains them (their *membership signature*):

| char | contained in labels | signature |
|---|---|---|
| `a` | `a-z`, `a` | {a-z, a} |
| `b`..`z` | `a-z` | {a-z} |

So the classes are `{a}` and `{b..z}` (printed `a` and `b-z`). Now every class is entirely inside or entirely outside every label, so "does label L contain class C?" is answered by testing **one** representative char. The result (real output of `nfa_json_to_min_dfa`, identical to the unminimized one here):

```json
{"startingState":"S0",
 "S0":{"isTerminatingState":false,"a-z":"S1"},
 "S1":{"isTerminatingState":false,"a":"S2","b-z":"S1"},
 "S2":{"isTerminatingState":true,"a":"S2","b-z":"S1"}}
```

`ba`: S0 -b→ S1 -a→ S2, accepted. `a`: S0 -a→ S1, rejected. Correct.

### 3.3 The code: `_split_classes`

```python
label_chars = {}
for lab in labels:
    label_chars[lab] = label_to_chars(lab)      # "a-c" -> {a, b, c}

all_chars = set()
for chars in label_chars.values():
    all_chars.update(chars)

by_signature = {}                               # signature -> chars with that signature
for c in all_chars:
    signature = set()
    for lab in label_chars:
        if c in label_chars[lab]:
            signature.add(lab)                  # this label contains c
    key = frozenset(signature)
    if key not in by_signature:
        by_signature[key] = set()
    by_signature[key].add(c)

classes = []
for chars in by_signature.values():
    classes.append(frozenset(chars))
classes.sort(key=smallest_rank)                 # smallest_rank(cls) = lowest _RANK in the class
```

* The dictionary key is the **signature** `frozenset(labels containing c)`; the value is the class. Chars not used by any label never appear (no class for them).
* Classes are sorted by smallest char so class indices are deterministic.
* Cost is about `|chars used| × |labels|`, at most 62 × (number of distinct labels): trivial.

For `(1|0)*1` there are two labels `1` and `0`, giving classes `{0}` and `{1}` (that is just the lecture's alphabet). For `.` alone the single class is the full 62-char set.

### 3.4 Labels, classes and edges

Three words that are easy to mix up:

| Thing | What it is | Example |
|---|---|---|
| **label** | the text on an edge, a key inside a state's JSON object (the written form) | `a-c` |
| **class** | a set of characters the automaton cannot tell apart, used as one input symbol (the real meaning) | `{b, c}` |
| **edge / transition** | (from-state, input, to-state) | `S0 --a-c--> S1` |

* The DFA's alphabet is the list of classes. `delta[state][class] = target` is "where do I go on this input".
* An edge uses a class (or, once written out, a label). Many edges can use the same class.
* The `labels` given to `_split_classes` are the distinct keys of the NFA's edges, **excluding ε**.
* At the end, `outgoing` (section 8) joins the classes of one state that share a target back into one label, so one drawn arrow can cover several classes.

A label does not fix its own classes: the classes depend on which other labels are present. Real runs of `_split_classes` for one label alone, and together with a second label `b`:

| Label | Stands for | Classes (label alone) | Classes (together with label `b`) |
|---|---|---|---|
| a single char, `a` | just that character | `{a}` | `{a}`, `{b}` |
| a range, `a-c` | a, b, c | `{a,b,c}` | `{a,c}`, `{b}` |
| a bracket's contents, `a-cA-C5` | the ranges plus single chars written together | `{5,A,B,C,a,b,c}` | `{5,A,B,C,a,c}`, `{b}` |
| `.` | any of the 62 alphanumerics | `{all 62}` | `{the other 61}`, `{b}` |
| `ε` | no input at all (an NFA-only move) | none | none |

* **Alone:** one label gives exactly one class, the whole set it stands for. Nothing can separate its characters yet.
* **With `b`:** a label that contains `b` is cut into "the part with `b`" and "the part without". `a` does not contain `b`, so it stays its own class beside `{b}`.
* **ε** has no characters, so it never forms a class.

Example with only single-character labels: for `((0|1)+|(a|b)+)*(iloveyou)?` the 11 distinct labels `0 1 a b i l o v e y u` give 11 one-character classes, so splitting does nothing. The minimized DFA then has a loop labelled `01ab` (four classes, one arrow) and a chain `i l o v e y o u`.

## 4. ε-closure and move

### 4.1 Definitions (lecture table)

| Operation | Definition |
|---|---|
| ε-closure(s) | `s` plus every NFA state reachable from `s` using only ε-edges |
| ε-closure(T) | union of ε-closure(s) for s in T |
| move(T, a) | set of states reachable from some s in T by one edge labeled `a` |
| Subset-construction step | `U = ε-closure(move(T, a))` |

### 4.2 `_eps_closure`

A depth-first search that only follows ε-edges:

```python
closure = set(states)
stack = list(states)
while stack:
    s = stack.pop()
    for t in eps.get(s, ()):
        if t not in closure:
            closure.add(t)
            stack.append(t)
return frozenset(closure)
```

* `eps` is built at the top of `nfa_json_to_dfa`: `eps[s]` = targets of the `"ε"` edges of `s`.
* The result is a `frozenset` so it can be a dictionary key (a DFA state *is* a set of NFA states).
* The `if t not in closure` test handles ε-cycles (the star loop) so the search terminates.

### 4.3 `move`

`move` is a function defined inside `nfa_json_to_dfa`:

```python
def move(T, ci):
    rep = next(iter(classes[ci]))          # a class is wholly in or out of each label
    out = set()
    for s in T:
        for lab, t in labelled.get(s, ()):
            if lab not in class_label_chars:
                class_label_chars[lab] = label_to_chars(lab)
            if rep in class_label_chars[lab]:
                out.add(t)
    return out
```

The parameter is a **class index** `ci`, not a string. The representative `rep` is any char of the class. Thanks to the split in section 3, testing `rep` is equivalent to testing the whole class. `labelled` holds only the non-ε edges. `class_label_chars` is only a cache so each label is parsed once.

Note that `move` returns the raw target set; the closure is applied afterwards.

## 5. Subset construction

### 5.1 Algorithm (pseudocode, as in the lecture)

```
D0       = ε-closure({nfa_start})
Dstates  = { D0 }          (unmarked)
while there is an unmarked state T in Dstates:
    mark T
    for each input symbol a:
        U = ε-closure( move(T, a) )
        if U is empty:  no transition          # <- our deviation: no dead state
        else:
            if U not in Dstates: add U (unmarked)
            Dtran[T, a] = U
accepting DFA states = those T that contain an NFA accepting state
```

### 5.2 Code, statement by statement (`nfa_json_to_dfa`)

| Statement | What | Note |
|---|---|---|
| `start, nfa_accepting, trans = _read_fsm(nfa)` | read the NFA | section 1 |
| `eps = {...}` and `labelled = {...}` | split `trans` into ε edges and symbol edges | ε edges versus symbol edges |
| `classes = _split_classes({...all non-ε labels...})` | the alphabet Σ is the list of classes | section 3 |
| `start_set = _eps_closure([start], eps)` | D0 | |
| `ids = {start_set: 0}` | DFA state number of each frozenset | frozenset as a dict key |
| `worklist = deque([start_set])` | the unmarked states; FIFO queue, so BFS discovery order | |
| `T = worklist.popleft(); i = ids[T]` | "mark T" | |
| `if T & nfa_accepting: accepting.add(i)` | set intersection = "T contains an accepting NFA state" | |
| `delta[i] = {}` | the transition row of the new state | |
| `for ci in range(len(classes)): target = move(T, ci)` | for each symbol | |
| `if not target: continue` | no dead state | |
| `U = _eps_closure(target, eps)` | | |
| `if U not in ids: ids[U] = len(ids); worklist.append(U)` | register and enqueue a new `U` | |
| `delta[i][ci] = ids[U]` | record the transition | |
| `return _build_json(0, accepting, delta, classes, "startingState" in nfa)` | rename and emit | |

The loop terminates because there are at most `2^n − 1` distinct non-empty subsets, and `ids` remembers each one.

### 5.3 No dead state: a partial DFA

The textbook DFA is **total**: if `move(T,a)` is empty, the transition goes to `∅`, a trap state that loops on every symbol. We do not create it. A missing transition means "reject immediately" (the `if not target: continue` line; design decision 6 in `DESIGN.md`).

Consequences:

* The result is a *partial* DFA. It accepts exactly the same language, and the assignment's JSON format has no requirement for totality.
* Fewer states and a more readable graph, especially with 62-char alphabets (a total DFA would need an edge from every state for every un-matched char).
* The minimal-state counts we report are the minimal **partial** DFA. A textbook total minimal DFA has one more state when a dead state is reachable, e.g. `a+b*` has 3 states for us and 4 in the total version (dead state added).
* In the minimizer this is handled by treating "missing" as its own pseudo-group (section 6.3), so the two views stay consistent.

## 6. Minimization (partition refinement)

### 6.1 Theory (as in the lecture)

Two DFA states are **equivalent** if, for every input string, both accept or both reject. Algorithm:

1. Start with two groups: accepting and non-accepting.
2. Split a group if two of its members go to **different groups** on some symbol.
3. Repeat until no group splits.
4. Each final group becomes one state of the minimal DFA.

This is Moore's algorithm (the naive form: every round recomputes every state's signature). Hopcroft's algorithm reaches the same partition faster, `O(n k log n)` instead of Moore's `O(n² k)` worst case, by only refining with respect to the smaller half of each split and by using a worklist. We use the simple Moore-style loop because the slides do and the graphs are small. The output is the same: the unique minimal DFA, up to renaming.

### 6.2 Code: preparing the DFA (first half of `minimize_dfa`)

* `_read_fsm(dfa_json)` reads the DFA exactly like an NFA. Values are plain strings, so `_targets` returns one-element lists.
* `classes = _split_classes(...)` is recomputed from the DFA's *labels*. After subset construction and label merging, a label like `b-z` is a union of classes, and splitting again gives the same classes back, so the symbol alphabet is stable.
* Build `delta[state][class_index] = target`: for each edge, mark every class that is a subset of the label (`cls <= cs`).
* Keep only states reachable from the start, a simple DFS. (Subset construction only generates reachable states already; this makes `minimize_dfa` safe on any input JSON.)

### 6.3 Code: the refinement loop

```python
group = {s: (1 if s in accepting else 0) for s in states}
count = len(set(group.values()))
while True:
    signature = {
        s: (group[s],) + tuple(group[delta[s][ci]] if ci in delta[s] else -1
                               for ci in range(len(classes)))
        for s in states}
    numbering = {}
    new_group = {s: numbering.setdefault(signature[s], len(numbering)) for s in states}
    if len(numbering) == count:   # stable: no group was split
        group = new_group
        break
    group, count = new_group, len(numbering)
```

How it maps to the lecture:

| Lecture | Code |
|---|---|
| initial partition {accepting, non-accepting} | the first line. If one side is empty it is just dropped (`count` counts only non-empty groups) |
| "state s goes to group g on symbol a" | `group[delta[s][ci]]` |
| split a group when members disagree | two states get different **signatures** → different numbers in `numbering` |
| repeat until stable | stop when the number of groups did not grow |

The signature starts with the state's **own current group** `group[s]`. That makes every round a *refinement* (groups can only split, never merge), so comparing the group *count* is a correct stability test: the same count means the same partition.

**Missing transition = its own group (`-1`).** If `ci not in delta[s]` the entry is `-1`, a pseudo-group that no real group ever uses. Two states agree on that symbol only if both lack the transition. This is exactly what a dead state would do: a state that rejects on `b` and a state that goes on `b` to a live group must be separated, while two states that both reject on `b` can stay together. It is why dropping the dead state does not change the result.

### 6.4 Code: building the minimal DFA (end of `minimize_dfa`)

```python
rep = {}
for s in states:
    rep.setdefault(group[s], s)                 # any member of each group
min_delta = {g: {ci: group[t] for ci, t in delta[r].items()}
             for g, r in rep.items()}
min_accepting = {group[s] for s in states if s in accepting}
return _build_json(group[start], min_accepting, min_delta, classes, ...)
```

All members of a group have the same transitions (up to group) by construction, so using the first member `r` as the group's representative is valid. A group is accepting iff its members are (accepting and non-accepting states were separated in round 0, so groups are pure).

### 6.5 Tiny example: `(a|b)*abb`

Unminimized DFA, 5 states (S4 accepting). Rounds (real run):

| Round | Group of S0,S1,S2,S3,S4 | Why |
|---|---|---|
| 0 | 0,0,0,0,1 | accepting / not |
| 1 | 0,0,0,1,2 | S3 goes on `b` to the accepting group; others do not |
| 2 | 0,1,0,2,3 | S1 goes on `b` to group 1 (S3); S0 and S2 go to group 0 |
| 3 | unchanged (4 groups) | stable. S0 and S2 merge → 4-state minimal DFA |

The full trace with sets is in [05_worked_example.md](05_worked_example.md).

### 6.6 Is the result really minimal?

Yes, for the partial DFA. Subset construction yields only reachable states, we drop unreachable ones anyway, and partition refinement ends with groups that are distinguishable (any two different groups were separated by some symbol path) and states inside a group that are indistinguishable. This is the Myhill-Nerode argument. You can check it in the notebook: the minimized DFA of `(a|b)*abb` has 4 states, the known textbook answer.

## 7. Merging classes back into readable labels

After subset construction a state may have, for the same target, several classes (e.g. both `a` and `b-z` go to S1). Printing one edge per class would be noisy, so `_build_json` merges them per `(state, target)`, inside its inner function `outgoing`:

```python
merged = {}
for ci, tgt in delta.get(state, {}).items():
    merged.setdefault(tgt, set()).update(classes[ci])
return sorted(merged.items(), key=lambda kv: min(_RANK[c] for c in kv[1]))
```

Then `chars_to_label` writes the char set compactly:

| Rule | Example |
|---|---|
| all 62 chars → `.` | `.` |
| sort in canonical order digits, upper, lower | `5Za` |
| a run of consecutive chars **in the same category** of length ≥ 3 becomes `x-y` | `abcd` → `a-d` |
| shorter runs are listed | `ab` → `ab` |
| a run never crosses digit/upper/lower (`_same_category`) | `{8,9,A,B}` → `89AB` |

Examples checked by running the cell: `{a,b,c,d,5,Z}` → `5Za-d`; `{a,b,5}` → `5ab`; all alphanumerics except `a` → `0-9A-Zb-z`.

Notice that the label order is digits first, so `a-cA-C5` round-trips to `5A-Ca-c`. Same set, different text.

Labels on edges of one state are sorted by their smallest char, so output is deterministic and diff-friendly. DFA values are always plain strings (a DFA has one target per symbol).

## 8. BFS renaming and output

The renaming part of `_build_json`:

```python
names = {start: "S0"}
queue = deque([start]); order = []
while queue:
    s = queue.popleft(); order.append(s)
    for tgt, _ in outgoing(s):
        if tgt not in names:
            names[tgt] = "S%d" % len(names)
            queue.append(tgt)
```

* Internal state ids (numbers from `ids` or group numbers) are renamed `S0, S1, …` in breadth-first order from the start, following edges in the sorted-label order of `outgoing`. This is the same naming convention as Part 1's `nfa_to_json` (`DESIGN.md` decision 5).
* Because `outgoing` is sorted, the numbering is canonical: the same minimal DFA always gets the same names.
* The output starts with `"startingState": "S0"` (if the input had it), then each state with `isTerminatingState` first, then its labeled edges.
* `run()` (cell 9) dumps the dictionary with `json.dump(..., indent=2, ensure_ascii=False)`; `ensure_ascii=False` keeps the `ε` readable in the NFA file.

### 8.1 In words: what `outgoing` and `_build_json` do

The machine's *behavior* is already decided before `_build_json` runs. `_build_json` only decides how to **write it down**:

* **`outgoing(state)`** answers "from this state, which characters lead to which target?". Classes that go to the same target are pooled into one arrow, and the pooled characters become its label (`chars_to_label`). The arrows come out sorted by their smallest character, so the answer is always the same.
* **`_build_json`** gives the states friendly names (`S0` = start, then in the order a reader meets them), asks `outgoing` for each state's arrows, marks accepting states with `isTerminatingState`, and writes the assignment's format.

Splitting into classes (section 3) makes the algorithm correct; `outgoing` glues the classes back together so the output stays readable. Nothing is lost: `a-c` is just `a`, `b`, `c` written compactly.

### 8.2 Two samples (real runs of `_build_json`)

The state ids below (`P`, `Q`, `5`, `8`) are made up on purpose: `_build_json` accepts any ids. The first diagram of each sample is the **internal** machine before renaming, the second is the JSON it produces.

**Sample 1: merging classes, renaming, accepting state**

Input:

```python
classes   = [ {0..9}, {a,b,c}, {x} ]            # class 0, 1, 2
start     = "P"
accepting = {"Q"}
delta     = {"P": {0: "Q", 1: "Q", 2: "R"},     # P: digits -> Q, a-c -> Q, x -> R
             "Q": {0: "Q"},                     # Q: digits -> Q
             "R": {}}
with_start_key = True
```

Internal machine (one arrow per class):

```mermaid
flowchart LR
    start(( )) --> P
    P -->|"class 0: 0-9"| Q((("Q")))
    P -->|"class 1: a-c"| Q
    P -->|"class 2: x"| R
    Q -->|"class 0: 0-9"| Q
```

Output:

```json
{"startingState": "S0",
 "S0": {"isTerminatingState": false, "0-9a-c": "S1", "x": "S2"},
 "S1": {"isTerminatingState": true,  "0-9": "S1"},
 "S2": {"isTerminatingState": false}}
```

```mermaid
flowchart LR
    start(( )) --> S0
    S0 -->|"0-9a-c"| S1((("S1")))
    S0 -->|"x"| S2
    S1 -->|"0-9"| S1
```

* P's two arrows to Q (digits and `a-c`) are pooled into one label, `0-9a-c`. Each run of three or more characters becomes a range.
* Naming order: P is `S0`, Q is `S1`, R is `S2`. Only Q is accepting.

**Sample 2: accepting start state, self-loop, short run, no start key**

Input:

```python
classes   = [ {a}, {b}, {c} ]
start     = 5
accepting = {5}
delta     = {5: {0: 5, 1: 8, 2: 8},             # 5: a -> 5, b -> 8, c -> 8
             8: {0: 5}}                         # 8: a -> 5
with_start_key = False
```

Internal machine:

```mermaid
flowchart LR
    start(( )) --> n5
    n5((("5"))) -->|"class 0: a"| n5
    n5 -->|"class 1: b"| n8(("8"))
    n5 -->|"class 2: c"| n8
    n8 -->|"class 0: a"| n5
```

Output:

```json
{"S0": {"isTerminatingState": true,  "a": "S0", "bc": "S1"},
 "S1": {"isTerminatingState": false, "a": "S0"}}
```

```mermaid
flowchart LR
    start(( )) --> S0((("S0")))
    S0 -->|"a"| S0
    S0 -->|"bc"| S1
    S1 -->|"a"| S0
```

* State 5 becomes `S0`; it is accepting and `a` loops back to it.
* `b` and `c` both go to 8, so they merge into one arrow. `bc` is only two characters (under the 3 needed for a range), so it is written `bc`, not `b-c`. The label `bc` means "b or c": one edge.
* `with_start_key` is false, so there is no `"startingState"` entry. The start is `S0` by convention.

## 9. Complexity

From the lecture's table:

| Step | Cost |
|---|---|
| Thompson construction | `O(r)` states for a regex of length `r` (at most about 2 states per symbol/operator) |
| ε-closure of one set | `O(n + e)` |
| Subset construction | up to `2^n` DFA states, each needing `O(k·(n+e))` work (`k` = number of classes) |
| Minimization (Moore) | `O(m² k)` worst case on `m` states; Hopcroft `O(m k log m)` |

**The DFA can be exponentially larger than the NFA.** Classic family: "the k-th symbol from the end is `a`", i.e. `(a|b)*a(a|b)^k`. The DFA has to remember the last `k+1` symbols. Real numbers from the notebook:

| k | NFA states | DFA states | minimized |
|---|---|---|---|
| 1 | 16 | 5 | 4 |
| 2 | 22 | 9 | 8 |
| 3 | 28 | 17 | 16 |
| 4 | 34 | 33 | 32 |
| 5 | 40 | 65 | 64 |
| 6 | 46 | 129 | 128 |

The NFA grows linearly (+6 per step); the minimal DFA doubles (`2^(k+1)` states). The unminimized DFA has exactly one more (`2^(k+1)+1`): the start subset D0 is a separate state that minimization merges with an equivalent one. Minimization cannot remove the exponential blow-up: this language genuinely needs `2^(k+1)` states.

## 10. Likely TA questions

**Q: Is the result really minimal?**
Yes, as a partial DFA. Round 0 separates accepting from non-accepting, each round only splits groups whose members disagree on some symbol's target group, and the loop stops at a fixed point; states in the same final group are indistinguishable (Myhill-Nerode). Evidence: the known size of 4 for `(a|b)*abb`. See 6.6.

**Q: Why no dead state?**
A missing transition already means "reject". A dead state adds states and 62-symbol edges but no information. The minimizer treats "missing" as its own group (`-1`), which gives the same answer a dead state would. If you want the textbook total DFA, add one state and make every missing class go to it; that increases every state count in this document by exactly one when a dead state is reachable.

**Q: How do you handle `.`?**
`label_to_chars(".")` returns the 62-char `UNIVERSE`. It is split against the other labels like any set (e.g. `a.b` has labels `a`, `.`, `b`; class `a` has signature {a,.}, class `b` {.,b}, and the other 60 chars {.}). On output, a set equal to the whole universe prints as `.` again. Note: "any char" means any *alphanumeric* in this assignment.

**Q: What if two NFA labels overlap?**
That is exactly what `_split_classes` is for (section 3): chars with the same membership signature form one class, so every class is wholly inside or outside every label and the DFA is deterministic.

**Q: Why is the `a+b*` minimal DFA 3 states?**
NFA language: one or more `a`, then any number of `b`. Distinguishable situations: (1) nothing read yet: not accepting, `a` allowed, `b` fails. (2) in the `a`-part: accepting, both `a` and `b` allowed. (3) in the `b`-part: accepting, only `b` allowed (`a` fails). States 2 and 3 differ because `a` leads somewhere from 2 but nowhere from 3; state 1 differs from both by being non-accepting. A fourth, the dead state, would be reached by e.g. `b` first, but we omit it. Real output:
```json
"S0":{"isTerminatingState":false,"a":"S1"},
"S1":{"isTerminatingState":true,"a":"S1","b":"S2"},
"S2":{"isTerminatingState":true,"b":"S2"}
```
(In the unminimized DFA the same three states appear, so the minimizer had nothing to merge.)

**Q: Why do you rerun `_split_classes` inside `minimize_dfa`?**
So `minimize_dfa` can accept any DFA JSON, not only ours. The DFA's labels may themselves overlap if hand-written.

**Q: What stops the worklist loop from running forever?**
There are only finitely many subsets of NFA states, and `ids` remembers each one, so a subset is queued at most once.

**Q: Why use a representative character in `move`?**
Because after the split, a class is entirely inside or outside each label; one member decides for all.

**Q: What is the DFA state identity?**
A `frozenset` of NFA state names (hashable, order-free). Two closures with the same members are the same DFA state.

**Q: How do you know the DFA is equivalent to the NFA?**
By construction (the subset construction is the lecture's algorithm), and by trying words: in the notebook you can compare what the NFA and the minimized DFA accept on a few strings. A systematic check over all words up to length 5 lives in the repo's tests, which are not part of the notebook.

**Q: Where does the Thompson NFA's ε-structure matter?**
The only ε-specific code in Part 2 is the split of `trans` into `eps` and `labelled` at the top of `nfa_json_to_dfa` and `_eps_closure`; everything else sees symbol edges only. See [02](02_part1_regex_parsing_and_thompson.md) for how the ε edges are generated.

## 11. Things to be aware of (honest notes)

* `label_to_chars("0-z")` returns an empty set instead of an error (cross-category range). Part 1 rejects such brackets, so it cannot occur from the regex path (`[0-z]` fails with "range 0-z mixes categories"), only from hand-written JSON.
* `_read_fsm` would let a transition target that has no entry in the JSON through, and `minimize_dfa` would then raise `KeyError` when it follows that edge during the reachability DFS. The inputs we produce never do this.
* The `.` universe is only 62 alphanumerics; characters outside it are never matched.
* `_category` is defined twice in the notebook, once in cell 3 (returns `"digit"`, `"lower"`, `"upper"`) and once in cell 5 (returns 0, 1, 2). Cell 5's version overwrites the first in the shared namespace. This is harmless, because both are only compared for equality.
