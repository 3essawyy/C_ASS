# Study Questions and Plan

---

## Table of Contents

1. [PART 1 — Foundations](#part-1)
   - [1.1 What is an AST?](#part-1-1)
   - [1.2 Is recursive descent in the lectures?](#part-1-2)
   - [1.3 What does "sym" mean?](#part-1-3)
   - [1.4 Is a sym a leaf or a terminal?](#part-1-4)
2. [PART 2 — Grammar](#part-2)
   - [2.1 Why is the dot inside atom?](#part-2-1)
   - [2.2 What does [az] mean?](#part-2-2)
   - [2.3 What does a-cA-C5 mean?](#part-2-3)
   - [2.4 Where is the items grammar handled?](#part-2-4)
   - [2.5 Does only alt accept (a)|(b)?](#part-2-5)
3. [PART 3 — Parser Basics](#part-3)
   - [3.1 What does peek() do?](#part-3-1)
   - [3.2 What does RegexError do?](#part-3-2)
   - [3.3 What do atom's last error lines catch?](#part-3-3)
   - [3.4 Why does parse() check for leftovers?](#part-3-4)
   - [3.5 Why test for ) right after alt()?](#part-3-5)
4. [PART 4 — Inside alt and bracket](#part-4)
   - [4.1 What do node and concat() hold in alt?](#part-4-1)
   - [4.2 What does bracket() do and return?](#part-4-2)
   - [4.3 What does the _category check do?](#part-4-3)
   - [4.4 Why does count add 1, not 2?](#part-4-4)
   - [4.5 Does reaching the label line mean all checks passed?](#part-4-5)
5. [PART 5 — Study Time Left](#part-5)
   - [5.1 How much study time is left?](#part-5-1)

Full explanations live in `07_notebook_walkthrough.md`; section numbers below point there.

---

<a id="part-1"></a>
## PART 1 — Foundations

<a id="part-1-1"></a>
### 1.1 What is an AST?

**Definition:** a simplified parse tree: operators are interior nodes, operands are their children (Lec04, slides 64–65).

**Parts:** `tree = root + interior nodes + leaves`
- **Interior node** — an operator: `concat`, `union`, `star`, `plus`, `opt`
- **Leaf** — a symbol with no children

**Implications:**
- Nesting shows the grouping → parentheses leave no node
- Concatenation has no character → the AST adds a `concat` node
- `star` above `union` → `*` covers the whole group
- More: walkthrough 2.2, 2.3

<a id="part-1-2"></a>
### 1.2 Is recursive descent in the lectures?

**Definition:** yes, briefly: Lec05 slides 64–66 (recursive), slide 67 (predictive), Lec06 (LL(1)).

**Parts:** the lecture gives pseudocode only.
- **Recursive** — one procedure per non-terminal, calling each other
- **Predictive** — one lookahead character, no backtracking

**Implications:**
- No worked example in the slides → ours is the first full trace
- "Descent" is not defined there → that wording is ours
- Ours is predictive → a TA question "is it backtracking?" answers no
- More: walkthrough 4.1, 4.9

<a id="part-1-3"></a>
### 1.3 What does "sym" mean?

**Definition:** "symbol", the tag of an AST leaf that becomes one NFA edge.

**Parts:** `("sym", label)`
- **Letters and digits** — label is the character
- **Dot** — label is `.`
- **Brackets** — label is the inside text, e.g. `a-c5`

**Implications:**
- Only node kind with no child nodes → recursion in `build_nfa` ends here
- `build_nfa` makes 2 states and 1 edge → the lecture's symbol rule

<a id="part-1-4"></a>
### 1.4 Is a sym a leaf or a terminal?

**Definition:** always a leaf; built from terminals, but not always a single one.

**Parts:** three vocabularies, three meanings.
- **Leaf** — position in the tree: no children
- **Terminal** — origin in the grammar: a literal input token
- **Symbol** — role in the NFA: what an edge consumes

**Implications:**
- Letter or dot → one terminal, one leaf
- Bracket → many terminals collapsed into one leaf
- `|`, `*`, `(` are terminals but never become a sym

---

<a id="part-2"></a>
## PART 2 — Grammar

<a id="part-2-1"></a>
### 2.1 Why is the dot inside atom?

**Definition:** `.` is one wildcard operand, any one of the 62 alphanumerics.

| Regex | Matches | Does not match |
|-------|---------|----------------|
| `a.b` | `axb`, `a5b` | `ab`, `axxb`, the text `a.b` |
| `.*` | `""`, `abc`, `A1z` | the text `a.b` |
| `.+` | `a`, `xyz` | `""` |
| `[.]` | invalid | brackets hold letters, digits, ranges only |
| `.**` | invalid | one quantifier at most |

**Implications:**
- Same leaf shape as a letter → quantifiers and concatenation need no special case
- Part 2 gives `.` its meaning → `label_to_chars` returns all 62
- No escapes exist → a literal dot cannot be written
- More: walkthrough 3.1

<a id="part-2-2"></a>
### 2.2 What does [az] mean?

**Definition:** one character, either `a` or `z`; without a dash it is not a range.

| Regex | Items | Matches one of |
|-------|-------|----------------|
| `[az]` | `a`, `z` | `a`, `z` |
| `[a-z]` | range `a-z` | the 26 lowercase letters |
| `[a-cz]` | range `a-c`, `z` | `a`, `b`, `c`, `z` |

**Implications:**
- One leaf `('sym', 'az')` → 2 NFA states, not the 6 of `(a|z)`
- Same reason as lecture 3, slide 32: a bracket stays one edge

<a id="part-2-3"></a>
### 2.3 What does a-cA-C5 mean?

**Definition:** the inside of `[a-cA-C5]`, not a regex on its own.

**Parts:** `items = a-c + A-C + 5`
- **`a-c`** — range: `a`, `b`, `c`
- **`A-C`** — range: `A`, `B`, `C`
- **`5`** — single character

**Implications:**
- `[a-cA-C5]` matches exactly one of those seven characters
- Part 1 keeps it as one edge labelled `a-cA-C5` → Part 2 expands it to `5ABCabc`

<a id="part-2-4"></a>
### 2.4 Where is the items grammar handled?

**Definition:** inside `bracket()`; there is no `items()` function.

**Parts:** `items := (alnum | alnum '-' alnum)+` maps onto one function.
- **`+` (one or more)** — the `while True` loop, plus `count == 0` check
- **`alnum`** — `c not in ALNUM` check, then `pos += 1`
- **`alnum '-' alnum`** — the `if self.peek() == "-"` branch
- **`'['` and `']'`** — skipped at the start and end of `bracket()`

**Implications:**
- The one place that is not one-function-per-rule → items is only used between `[` and `]`
- More: walkthrough 3.2, 4.7

<a id="part-2-5"></a>
### 2.5 Does only alt accept (a)|(b)?

**Definition:** yes for the whole string; a top-level `|` belongs only to `alt`.

**Parts:** what each piece is.
- **`(a)|(b)`** — only `alt`
- **`(a)`, `(b)`** — each a concat, a postfix and an atom
- **`((a)|(b))`** — an atom, because the group hides the `|`

**Implications:**
- Rules nest → everything a tighter rule accepts, `alt` accepts too
- Parentheses leave no node → both forms give `union(a, b)`

---

<a id="part-3"></a>
## PART 3 — Parser Basics

<a id="part-3-1"></a>
### 3.1 What does peek() do?

**Definition:** returns the character at `pos` without consuming it; `None` at the end.

**Parts:** linearized form, same behavior.

```python
def peek(self):
    if self.pos < len(self.text):
        return self.text[self.pos]
    else:
        return None                                 # end of input
```

**Implications:**
- Never moves `pos` → the parser can look, then decide
- `None` marks the end → it cannot be mistaken for a character
- `None in "|)"` raises `TypeError` → `concat` tests `is not None` first

<a id="part-3-2"></a>
### 3.2 What does RegexError do?

**Definition:** our own "invalid regex" error type; all its behavior is inherited from `Exception`.

**Parts:** the class body is only a docstring.
- **`raise`** — stops the current function, unwinds to a matching `except`
- **`except RegexError`** — catches only invalid-regex errors

**Implications:**
- Real bugs (`KeyError`) are not caught → they still crash loudly
- Raised before `os.makedirs` → an invalid regex writes no files
- More: walkthrough 2.1

<a id="part-3-3"></a>
### 3.3 What do atom's last error lines catch?

**Definition:** a character where an operand must start, but that cannot start one.

| Line | Catches | Examples |
|------|---------|----------|
| `c in "*+?"` | quantifier with nothing before it | `*a`, `(*a)`, `a\|*b`, `(+` |
| `c == "\|"` | empty side of a `\|` | `\|a`, `a\|\|b`, `(\|a)` |
| `c == ")"` | `)` where an operand belongs | `()`, `(a\|)` |
| last `fail` | character outside the alphabet | `a b`, `a$`, `a-b` |

**Implications:**
- `postfix()` calls `atom()` first → a quantifier is only seen after an atom
- `(+` reaches this line through group → `alt` → ... → `atom`
- `[+` never gets here → `bracket()` rejects it
- `a)` never gets here → `parse()`'s leftover check reports it

<a id="part-3-4"></a>
### 3.4 Why does parse() check for leftovers?

**Definition:** it verifies that `alt()` consumed the whole regex.

| Regex | `pos` after `alt()` | `peek()` | Outcome |
|-------|---------------------|----------|---------|
| `abc` | 3 | `None` | valid |
| `a)bc` | 1 | `)` | `unexpected ')'` at position 1 |

**Implications:**
- Empty check runs before parsing → a different moment than this check
- Only the first leftover character is reported, plus its position
- Leftover can only be `)` in practice → the other message is defensive
- More: walkthrough 4.8

<a id="part-3-5"></a>
### 3.5 Why test for ) right after alt()?

**Definition:** `alt()` already consumed the whole group inside; only `)` or the end can remain.

**Parts:** after `node = self.alt()` inside a group.
- **`)`** — group closed: consume it, return the node
- **`None`** — text ended: "missing ')'", reported at the `(`

**Implications:**
- `concat()` stops at `|`, `)`, end; `alt()` consumes `|` → nothing else can stop it
- Third branch `unexpected X, expected ')'` is unreachable → 0 hits in 300,000 random regexes

---

<a id="part-4"></a>
## PART 4 — Inside alt and bracket

<a id="part-4-1"></a>
### 4.1 What do node and concat() hold in alt?

**Definition:** both hold AST tuples; each loop pass makes the old `node` the left child.

| Moment | `concat()` returns | `node` becomes |
|--------|--------------------|----------------|
| before the loop | `('sym','a')` | `('sym','a')` |
| pass 1 (`\|b`) | `('sym','b')` | `('union', a, b)` |
| pass 2 (`\|c`) | `('sym','c')` | `('union', ('union', a, b), c)` |

**Implications:**
- Right side evaluates first → `concat()` consumes input, then the tuple is built
- Tree leans left → `a|b|c` means `(a|b)|c`
- `alt()` never looks inside what `concat()` returns

<a id="part-4-2"></a>
### 4.2 What does bracket() do and return?

**Definition:** reads one `[...]` class and returns `("sym", inner text)`.

| Regex | Returns |
|-------|---------|
| `[a]` | `('sym', 'a')` |
| `[az]` | `('sym', 'az')` |
| `[0-9]` | `('sym', '0-9')` |
| `[a-cA-C5]` | `('sym', 'a-cA-C5')` |

**Implications:**
- Same shape as a letter → nothing above `bracket()` treats it differently
- Label is raw text → Part 2 expands it later
- `pos` ends just after `]` → the caller continues from the next character
- More: walkthrough 4.7

<a id="part-4-3"></a>
### 4.3 What does the _category check do?

**Definition:** rejects a range whose two ends are different kinds: digit, lower or upper.

| Range | Result |
|-------|--------|
| `[a-z]`, `[A-Z]`, `[0-9]` | accepted |
| `[a-Z]`, `[a-5]`, `[5-Z]` | rejected, mixes categories |
| `[z-a]` | passes this check, rejected as reversed |

**Implications:**
- ASCII has 6 non-alphanumerics between `Z` and `a` → `a-Z` would be meaningless
- Order check `c > hi` runs second → comparing characters needs one category

<a id="part-4-4"></a>
### 4.4 Why does count add 1, not 2?

**Definition:** `count` counts items; `pos` counts characters.

| Loop | Reads | `pos` moves | `count` after |
|------|-------|-------------|---------------|
| 1 | `a-c`, a range | 3 | 1 |
| 2 | `5` | 1 | 2 |

**Implications:**
- `pos += 2` skips the `-` and the end character, not an item
- `count` only detects the empty `[]` → any positive value works
- A boolean would work the same → no code reads the number

<a id="part-4-5"></a>
### 4.5 Does reaching the label line mean all checks passed?

**Definition:** yes; the only way out of the loop is `break` at `]`, and every error raises.

**Parts:** verified at that line.
- **Closed** — a real `]` ended the loop
- **Valid items** — letters, digits, or ranges with same category and low-to-high order
- **Not empty** — `count` is above zero

**Implications:**
- `pos` still sits on `]` → the slice stops before it, then `pos += 1` skips it
- `[aa]` and `[a-cb-d]` pass on purpose → Part 2 builds the character set, so repeats vanish

---

<a id="part-5"></a>
## PART 5 — Study Time Left

<a id="part-5-1"></a>
### 5.1 How much study time is left?

**Definition:** about 5 hours in four sittings, counted in study time, not lines of code.

**Done so far:** notebook layout, `run()`, Part 1 foundations, grammar, and the parser up to `parse()`.

| Sitting | Chunk | What to study | Est. time |
|---------|-------|---------------|-----------|
| **A** | 1 | `NFA` class and `build_nfa`: Thompson rules as code, recursion | 40 min |
| **A** | 2 | `nfa_to_json`, `regex_to_nfa_json`: BFS naming, string versus list | 30 min |
| **B** | 3 | Part 2 labels: `label_to_chars`, `chars_to_label`, `_category` | 25 min |
| **B** | 4 | `_targets`, `_start_of`, `_read_fsm` | 15 min |
| **B** | 5 | `_split_classes`: disjoint classes, our own design | 30 min |
| **B** | 6 | `_build_json` | 20 min |
| **C** | 7 | `_eps_closure`, `nfa_json_to_dfa`: subset construction | 40 min |
| **C** | 8 | `minimize_dfa`: partition refinement | 45 min |
| **D** | 9 | Drawing cell: `render_fsm`, `_edges`, graphviz calls | 20 min |
| **D** | 10 | Run 3 regexes end to end, then TA-question drill | 45 min |
| | | **Total** | **about 5 h 10 min** |

**Implications:**
- Part 2 is most of the time → the ideas are lecture material, the time goes into dense code
- `_split_classes` is the one idea not from the lectures → give it the full slot
- Estimates are my judgment, not measured from your pace → rescale after sitting A
- Sitting A is the best start → it finishes Part 1 while the parser is still fresh
