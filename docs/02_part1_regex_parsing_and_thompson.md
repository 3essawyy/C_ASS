# Part 1 — Regex validation, parsing and Thompson's construction

Everything in this document lives in one file: `src/part1_thompson.py` (242 lines). Its own header sums up the pipeline (`src/part1_thompson.py:3`):

```
regex string --parse()--> AST --build_nfa()--> NFA --nfa_to_json()--> dict
```

Read [01_overview.md](01_overview.md) first for the big picture. Part 2 continues in [03_part2_subset_construction_and_minimization.md](03_part2_subset_construction_and_minimization.md). A full trace on a concrete regex is in [05_worked_example.md](05_worked_example.md).

All outputs quoted below were produced by running the real code (`cd src && python3 -c ...`).

---

## 1. Supported syntax

| Syntax | Meaning | Becomes (AST) |
|---|---|---|
| `a`, `Z`, `7` | one ASCII letter or digit | `('sym', 'a')` |
| `.` | any one alphanumeric | `('sym', '.')` |
| `[abc]`, `[a-z]`, `[A-Za-z0-9]` | one char out of a set; items are single chars or ranges `x-y` | `('sym', 'abc')`, `('sym', 'a-z')` |
| `(R)` | grouping | the AST of `R`; **no node for the parentheses** |
| `R*` | zero or more | `('star', R)` |
| `R+` | one or more | `('plus', R)` |
| `R?` | zero or one | `('opt', R)` |
| `R S` | concatenation | `('concat', R, S)` |
| `R\|S` | alternation (union) | `('union', R, S)` |

Only ASCII letters and digits are allowed anywhere (`_` is rejected too); see `ALNUM`, `src/part1_thompson.py:18`.

Everything else is an error: spaces, `$`, `\`, `-` outside brackets, non-ASCII letters (`é`), `^`, `{}`...

Rules for ranges inside `[...]`: both ends must be in the same category (digit / lower / upper), and the first must not be larger than the second. So `[a-z]`, `[A-Z]`, `[0-9]` are fine; `[a-Z]`, `[a-9]`, `[z-a]` are errors.

The **label** of a bracket symbol is the text between the brackets, exactly as written: `[A-Za-z]` gives `'A-Za-z'` (`src/part1_thompson.py:130`).

---

## 2. Precedence and associativity

From tightest to loosest binding:

| Level | Operator | Associativity |
|---|---|---|
| 1 (tightest) | postfix `*` `+` `?` | stackable: `a*?` = `(a*)?`; applied left to right |
| 2 | concatenation (juxtaposition) | left: `abc` = `(ab)c` |
| 3 (loosest) | `\|` | left: `a\|b\|c` = `(a\|b)\|c` |

**Why it matters.** Without a precedence rule the string `ab*` is ambiguous: is it `(ab)*` or `a(b*)`? These denote different languages (`abab` matches only the first). The same for `a|bc`: `(a|b)c` versus `a|(bc)`. The parser must pick *one* tree, and Thompson's construction is applied to that tree, so the precedence decides the shape of the NFA. Parentheses override precedence.

Real ASTs (from `parse`):

```
parse("a|bc*")  = ('union', ('sym','a'), ('concat', ('sym','b'), ('star', ('sym','c'))))
parse("a|b|c")  = ('union', ('union', ('sym','a'), ('sym','b')), ('sym','c'))
parse("abc")    = ('concat', ('concat', ('sym','a'), ('sym','b')), ('sym','c'))
```

`a|bc*` is `a | (b (c*))`: the `*` grabbed only `c`, then concat grouped `b` with `c*`, and `|` was applied last. The other two lines show **left associativity**: the left child is the bigger subtree.

Associativity does not change the *language* (both union and concatenation are associative) but it does change the *tree*, and hence state numbering. We fixed it (left) so that the output is deterministic and matches the expected state numbers.

---

## 3. The grammar and the recursive-descent parser

### EBNF

From the docstring (`src/part1_thompson.py:8-13`):

```
alt     := concat ( '|' concat )*
concat  := postfix+
postfix := atom ( '*' | '+' | '?' )?          # at most one quantifier
atom    := alnum | '.' | '[' items ']' | '(' alt ')'
items   := ( alnum | alnum '-' alnum )+     # range ends in same category, x <= y
```

The grammar has **one non-terminal per precedence level**: `alt` (lowest), `concat`, `postfix`, `atom` (highest). That is the standard trick for encoding precedence in a grammar: lower-precedence operators are higher up in the derivation. The `( ... )*` loops (instead of left-recursion `alt := alt '|' concat`) are the usual way to write a left-associative rule in a recursive-descent parser, because a recursive-descent parser cannot call itself on the left (infinite loop).

### Recursive descent: one method per rule

The class `_Parser` (`src/part1_thompson.py:40`) holds `text` and a cursor `pos`. `peek()` (line 45) returns the current char or `None` at the end; `fail()` (line 48) raises `RegexError` with the position.

| Grammar rule | Method | Lines |
|---|---|---|
| `alt` | `_Parser.alt` | 52-57 |
| `concat` | `_Parser.concat` | 60-64 |
| `postfix` | `_Parser.postfix` | 67-72 |
| `atom` | `_Parser.atom` | 75-100 |
| `items` (inside `atom`) | `_Parser.bracket` | 102-132 |
| entry point | `parse` | 135-143 |

**`alt`**: parse one `concat`, then, as long as the next char is `|`, consume it and parse another one. Each iteration wraps the tree built so far as the left child, which is what makes it left-associative.

```python
def alt(self):
    node = self.concat()
    while self.peek() == "|":
        self.pos += 1
        node = ("union", node, self.concat())      # left-associative
    return node
```
(`src/part1_thompson.py:52-57`)

**`concat`**: parse one `postfix` (at least one is required), then keep going until something that cannot start a factor appears: `|`, `)` or the end.

```python
def concat(self):
    node = self.postfix()                           # at least one factor required
    while self.peek() is not None and self.peek() not in "|)":
        node = ("concat", node, self.postfix())     # left-associative
    return node
```
(`src/part1_thompson.py:60-64`)

Concatenation has no operator symbol, so the loop's stopping condition is "the next char is not one that ends a concatenation". Note that `alt` stops at `)` too, via `concat` returning and `peek()` not being `|`.

**`postfix`**: parse an `atom`, then wrap it once per `*`, `+`, `?` that follows.

```python
def postfix(self):
    node = self.atom()
    while self.peek() in ("*", "+", "?"):           # None is never in this tuple
        node = ({"*": "star", "+": "plus", "?": "opt"}[self.peek()], node)
        self.pos += 1
    return node
```
(`src/part1_thompson.py:67-72`)

`postfix()` takes at most one quantifier and then raises `RegexError` if another follows, so `a**` and `a+?` are rejected. Nesting needs parentheses: `(a*)*`, `(a+)?` (see Q&A and [06](06_open_issue_stacked_quantifiers.md)).

**`atom`**: the dispatch on the first character (`src/part1_thompson.py:75-100`):

* alphanumeric or `.` -> a `sym` leaf (lines 79-81);
* `[` -> `bracket()` (lines 82-83);
* `(` -> remember the position, advance, call `alt()` **recursively**, then require `)` (lines 84-93). This is where the recursion of "recursive descent" happens; it returns the inner node unchanged, so groups leave no trace in the AST;
* anything else -> an error message specific to the character (lines 94-100).

**`bracket`** (lines 102-132) is a small loop over the items between `[` and `]`: it checks each char, and when a `-` follows, validates the range. It builds the label from `self.text[start:self.pos]` (line 130).

**`parse`** (lines 135-143): rejects the empty string, runs `alt()`, then insists that the whole input was consumed. If `alt()` returns while a char is left, it can only be a stray `)` (the other terminators were handled by deeper rules), hence the "no matching '('" hint at line 142.

### How a parse proceeds (call tree for `a|bc*`)

```
parse
 `-- alt
      |-- concat -> postfix -> atom        'a'
      |-- sees '|', consumes it
      `-- concat
           |-- postfix -> atom             'b'
           `-- postfix                     'c' then sees '*'  -> ('star', c)
```

---

## 4. Validation: error cases

There is no separate validator. The parser **is** the validator: each error case is a place where the grammar cannot continue, so `fail()` is called. The messages below are the real output of `parse()` for each input.

| Input | Error case | Detected at | Message |
|---|---|---|---|
| `""` | empty regex | `parse`, line 137 | `empty regular expression` |
| `[A-Za-z` | unclosed bracket | `bracket`, line 109-110 | `missing ']' to close the '[' at position 0` |
| `(a` | unclosed paren | `atom`, line 88-90 | `missing ')' to close the '(' at position 0` |
| `a)` | extra `)` | `parse`, line 141-142 | `unexpected ')' (no matching '(') at position 1` |
| `()` | empty group | `atom`, line 98-99 | `unexpected ')' (no matching '(' or empty group) at position 1` |
| `[]` | empty bracket | `bracket`, line 128-129 | `empty bracket expression [] at position 0` |
| `a\|\|b`, `\|a`, `(\|a)` | empty alternative on the left | `atom`, line 96-97 | `empty alternative before/after '|' at position 2` (for `a\|\|b`) |
| `a\|` | empty alternative on the right | `atom`, line 77-78 (end of input) | `unexpected end of regex, expected a character, '(' or '[' at position 2` |
| `a(` | dangling open paren | `atom`, line 77-78 | `unexpected end of regex, expected a character, '(' or '[' at position 2` |
| `*a`, `(*a)` | operator with nothing to repeat | `atom`, line 94-95 | `'*' has nothing to repeat at position 0` |
| `a-b` | `-` outside a bracket | `atom`, line 100 | `invalid character '-' at position 1` |
| `a b`, `a$`, `\d`, `é`, `a]` | any other illegal char | `atom`, line 100 | `invalid character '$' at position 1` |
| `[-a]` | `-` at start of bracket | `bracket`, line 113-115 | `invalid character '-' inside [...] (only letters, digits and ranges like a-z are allowed) at position 1` |
| `[a$]`, `[[a]` | illegal char in bracket | `bracket`, line 113-115 | `invalid character '$' inside [...] ... at position 2` |
| `[a-]` | range with no upper end | `bracket`, line 119-121 | `range starting with 'a' needs a letter or digit after '-' at position 3` |
| `[a-Z]`, `[a-9]` | range ends in different categories | `bracket`, line 122-123 | `range a-Z mixes categories (digit/lower/upper) at position 3` |
| `[z-a]` | reversed range | `bracket`, line 124-125 | `range z-a is reversed at position 3` |

The position is a 0-based index into the input. For "missing close" errors it points at the **opening** bracket/paren (`pos=open_pos`, lines 90 and 110), which is the helpful place to look.

Design note: the checks are ordered so that the *most specific* message wins. In `atom`, the characters `*+?`, `|`, `)` get their own explanations before the generic "invalid character" fallback.

Because `pipeline.run` calls the parser before opening any file (`src/pipeline.py:16-18`), an invalid regex leaves no half-written output. `convert.py` prints `Invalid regular expression: <message>` and exits with status 1 (`convert.py:24-26`); the notebook does the same in its last cell.

---

## 5. The AST

AST nodes are plain tuples (comment block at `src/part1_thompson.py:26-29`):

| Node | Shape | Children |
|---|---|---|
| leaf | `('sym', label)` | `label` is the char, `'.'`, or the text inside a bracket |
| concatenation | `('concat', A, B)` | binary |
| union | `('union', A, B)` | binary |
| Kleene star | `('star', A)` | unary |
| plus | `('plus', A)` | unary |
| optional | `('opt', A)` | unary |

Tuples are immutable and trivially pattern-matched by `node[0]`, which is exactly how `build_nfa` dispatches (`kind = node[0]`, line 170).

`parse("[A-Za-z]+[0-9]*")` returns:

```
('concat', ('plus', ('sym', 'A-Za-z')), ('star', ('sym', '0-9')))
```

As a tree:

```
            concat
           /      \
        plus      star
         |         |
   sym 'A-Za-z'  sym '0-9'
```

Reading it: "one or more letters, followed by zero or more digits". Note there are only **two symbol leaves**, because each bracket is one leaf, not 52 or 10 alternatives.

For comparison, `(a|b)*abb` (note the group `( )` disappeared; `star` has the `union` as its child):

```
('concat', ('concat', ('concat', ('star', ('union', ('sym','a'), ('sym','b'))), ('sym','a')), ('sym','b')), ('sym','b'))
```

```
                       concat
                      /      \
                  concat    sym b
                 /      \
             concat    sym b
            /      \
         star     sym a
          |
        union
        /   \
    sym a  sym b
```

---

## 6. Thompson's construction

### The idea

For every regex piece we build a **fragment**: an NFA with exactly one start state and exactly one accept state, and no edges *into* the start or *out of* the accept that belong to anything outside. Fragments are composed bottom-up following the AST. Because every fragment has this "one in, one out" shape, composing them is purely local: a rule only touches the start/accept of its children.

The code (`build_nfa`, `src/part1_thompson.py:164-204`) is one recursive function `build(node)` returning the pair `(start, accept)`. State ids are plain integers handed out by `NFA.new_state()` (lines 156-158); edges are appended to `nfa.transitions` as `(src, label, dst)` triples via `NFA.add()` (lines 160-161). The order of creation is part of the specification (DESIGN.md section 3) and determines the final numbering.

In the diagrams below, `( )` is a state, `-x->` is an edge labeled `x`, and `[A]` is the already-built fragment for a sub-expression, with its own start (left) and accept (right).

### Cost summary

| Rule | New states | New edges | Total in fragment |
|---|---|---|---|
| symbol | 2 | 1 | 2 states, 1 edge |
| concat `AB` | 0 | 1 | `A` + `B` + 1 edge |
| union `A\|B` | 2 | 4 | `A` + `B` + 2 states + 4 edges |
| star `A*` | 2 | 4 | `A` + 2 states + 4 edges |
| plus `A+` | 2 | 3 | `A` + 2 states + 3 edges |
| optional `A?` | 2 | 3 | `A` + 2 states + 3 edges |

(Checked against the real output: for `a*` the NFA has 4 states and 5 edges = 1 symbol edge + 4; `a+` and `a?` have 4 states and 4 edges = 1 + 3.)

### 6.1 Symbol (literal, `.`, or bracket)

```
        x
  (s) ------> (f)
```

```python
if kind == "sym":
    s = nfa.new_state()
    f = nfa.new_state()
    nfa.add(s, node[1], f)
    return s, f
```
(`src/part1_thompson.py:171-175`)

Adds **2 states, 1 edge**. A bracket class or `.` is also one edge; the label is `node[1]`, so `[A-Za-z]` yields `(s) -A-Za-z-> (f)`. That is why the NFA stays small: no expansion into many alternatives at this stage. (Part 2 expands labels later.)

For `a`: states 0,1; transitions `[(0,'a',1)]`; start 0, accept 1.

### 6.2 Concatenation `AB`

```
  (A.s) ~~A~~ (A.f) --ε--> (B.s) ~~B~~ (B.f)
   start                                accept
```

```python
if kind == "concat":
    a_s, a_f = build(node[1])
    b_s, b_f = build(node[2])
    nfa.add(a_f, EPSILON, b_s)                  # no state merging
    return a_s, b_f
```
(`src/part1_thompson.py:176-180`)

Adds **0 states, 1 edge**. The fragment's start is `A`'s start and its accept is `B`'s accept; `A`'s old accept and `B`'s old start become ordinary inner states joined by ε.

**Why an ε edge and not merging `A.accept` with `B.start`?** Because that is how the lecture slides draw it. Merging would save one state per concatenation (3 states instead of 4 for `ab`) and is used in some textbook variants, but it is only safe when no other edge enters `B.start` or leaves `A.accept`; if one did (e.g. a loop that returns to `B.start`), the merged state would let those edges fire from `A`'s accept and change the language. Keeping the states separate sidesteps that whole class of bug, and the ε edge costs nothing semantically. Check: `ab` produces 4 states `0 -a-> 1 -ε-> 2 -b-> 3` (real output: `[(0,'a',1),(2,'b',3),(1,'ε',2)]`).

### 6.3 Union `A|B`

```
              ε --> (A.s) ~~A~~ (A.f) --ε
            /                             \
        (s)                                 (f)
            \                             /
              ε --> (B.s) ~~B~~ (B.f) --ε
```

```python
if kind == "union":
    a_s, a_f = build(node[1])
    b_s, b_f = build(node[2])
    s = nfa.new_state()
    nfa.add(s, EPSILON, a_s)
    nfa.add(s, EPSILON, b_s)
    f = nfa.new_state()
    nfa.add(a_f, EPSILON, f)
    nfa.add(b_f, EPSILON, f)
    return s, f
```
(`src/part1_thompson.py:181-190`)

Adds **2 states, 4 edges**. The new start `s` has two ε edges (the only place where a choice is made); both branches rejoin at the new accept `f`. Note that the new states are created **after** the children, so `s` and `f` have the highest numbers *before* BFS renaming (for `a|b`, internal ids are start 4, accept 5; transitions `[(0,'a',1),(2,'b',3),(4,'ε',0),(4,'ε',2),(1,'ε',5),(3,'ε',5)]`).

### 6.4 Kleene star `A*`

```
                 ┌───────────────── ε (skip) ─────────────────┐
                 |                                             v
       (s) --ε--> (A.s) ~~A~~ (A.f) --ε--> (f)
                    ^             |
                    └──── ε ──────┘   (loop back)
```

The three rules star, plus and opt share one block (`src/part1_thompson.py:191-201`):

```python
# star / plus / opt share the same skeleton: new s, new f
a_s, a_f = build(node[1])
s = nfa.new_state()
f = nfa.new_state()
nfa.add(s, EPSILON, a_s)
if kind in ("star", "plus"):
    nfa.add(a_f, EPSILON, a_s)                  # loop back
nfa.add(a_f, EPSILON, f)
if kind in ("star", "opt"):
    nfa.add(s, EPSILON, f)                      # skip
return s, f
```

For `star` all four edges are present: `s->A.s`, `A.f->A.s` (loop), `A.f->f`, `s->f` (skip). Adds **2 states, 4 edges**. The *skip* edge is what lets the empty string through; the *loop* edge is what allows repetition.

Real transitions for `a*`: `[(0,'a',1),(2,'ε',0),(1,'ε',0),(1,'ε',3),(2,'ε',3)]` (start 2, accept 3).

### 6.5 Plus `A+` (our variant: star without the skip)

```
       (s) --ε--> (A.s) ~~A~~ (A.f) --ε--> (f)
                    ^             |
                    └──── ε ──────┘   (loop back)
```

The skip edge is omitted (`kind in ("star", "opt")` is false). Adds **2 states, 3 edges**. Without the skip, at least one pass through `A` is forced, which is exactly "one or more". Real: `a+` gives `[(0,'a',1),(2,'ε',0),(1,'ε',0),(1,'ε',3)]`.

*Alternative we did not use:* the identity `A+ = AA*` would copy the fragment `A` twice (twice the states, and an exponential blow-up for nested pluses). The skeleton above keeps the NFA linear in the regex size.

### 6.6 Optional `A?` (our variant: star without the loop)

```
                 ┌───────────────── ε (skip) ─────────────────┐
                 |                                             v
       (s) --ε--> (A.s) ~~A~~ (A.f) --ε--> (f)
```

The loop edge is omitted. Adds **2 states, 3 edges**. At most one pass through `A`. Real: `a?` gives `[(0,'a',1),(2,'ε',0),(1,'ε',3),(2,'ε',3)]`.

The lecture only presents `|`, concatenation and `*` as primitives; `+` and `?` are the standard shortcuts `AA*` and `A|ε`. We chose the "remove one edge from star" form because (a) it is one skeleton for three operators, (b) it is smaller than the expansions, (c) it still obeys the one-start/one-accept property.

### 6.7 What the fragment-level start/accept guarantee gives us

Each rule returns `(start, accept)`; the caller never needs to know what is inside. At the end, `nfa.start, nfa.accept = build(ast)` (line 203) records the whole NFA's endpoints. Only that final accept state is marked `isTerminatingState` in the JSON (line 230).

---

## 7. Properties of a Thompson NFA

Let us check each against the rules above, and against the code's real output.

1. **Exactly one start state and one accept state.** Every rule returns a single `(start, accept)` pair. Verified for all tested regexes (e.g. one `isTerminatingState: true` in `a|b`, `src` test `test_union`).
2. **The accept state has no outgoing edges** (while it is still the fragment's accept). New edges leave `A.f` only in the rule that wraps `A`, after which `A.f` is no longer the accept. The final accept has out-degree 0, which is why its JSON entry is just `{"isTerminatingState": true}`.
3. **At most 2 outgoing edges per state.** A symbol state has 1 (the labeled edge). A concat adds one ε out of an accept that had none. Union's `s` has 2; star's `s` has 2; `A.f` in a star has 2 (loop and exit). Never more, because each state gets edges from at most one rule. Checked on several regexes: max out-degree was 1 or 2 in every case.
4. **A non-ε edge always leaves a state with exactly one outgoing edge.** (Follows from 3 and the symbol rule: the `s` of a symbol has only the labeled edge.) This is why the JSON never contains a state with both `"a"` and `"ε"` keys.
5. **Size bound.** Only symbols, union and star/plus/opt create states, 2 each; concatenation creates none. So

   `states = 2 * (#symbols + #union + #star/plus/opt)` <= `2 * (#symbols + #operators)`.

   Measured: `a|b` 6 states (bound 6), `(a|b)*abb` 14 (bound 14), `[A-Za-z]+[0-9]*` 8 (bound 8), `(a*)*` 6 (bound 6), `(a*b)*` 8. The bound is tight if concatenations are not counted as operators; counting them it is merely an upper bound.
6. **Edge count** is at most about 2x the states, since out-degree <= 2.

These properties are exactly what makes the later steps easy: the epsilon-closure in Part 2 never fans out by more than 2 per state.

---

## 8. From NFA object to JSON: BFS renaming

The construction hands out integer ids in creation order, which would put the start state in a surprising place (e.g. the start of `a|b` has id 4). The assignment wants names `S0..Sn` with `S0` the start, so `nfa_to_json` renames them. (`src/part1_thompson.py:208-237`.)

**Step 1: group outgoing edges by source** (lines 214-216), keeping insertion order:

```python
out_edges = {}
for src, label, dst in nfa.transitions:
    out_edges.setdefault(src, []).append((label, dst))
```

**Step 2: breadth-first search from the start state** (lines 218-226). The first time a state is reached it gets the next free name:

```python
names = {nfa.start: "S0"}
queue = [nfa.start]
i = 0
while i < len(queue):
    for _label, dst in out_edges.get(queue[i], []):
        if dst not in names:
            names[dst] = f"S{len(names)}"
            queue.append(dst)
    i += 1
```

The list `queue` doubles as the BFS queue and the final order of states. Because BFS follows edges in **insertion order**, the numbering is fully determined by the order in which rules call `nfa.add`. This is why the code comments insist on the creation order.

**Step 3: emit the dict** (lines 228-237): for each state in `queue` order, put `isTerminatingState` first, then group edges with the same label and write a string if there is one target, a list if there are several:

```python
entry = {"isTerminatingState": state == nfa.accept}
grouped = {}
for label, dst in out_edges.get(state, []):
    grouped.setdefault(label, []).append(names[dst])
for label, targets in grouped.items():
    entry[label] = targets[0] if len(targets) == 1 else targets
```

Only states reachable from the start get a name; in a Thompson NFA all are reachable, so none are lost.

**Result for `[A-Za-z]+[0-9]*`** (real output; ε shown as ε):

```
S0 --ε--> S1
S1 --A-Za-z--> S2
S2 --ε--> S1, S3
S3 --ε--> S4
S4 --ε--> S5, S6
S5 --0-9--> S7
S6 (accepting)
S7 --ε--> S5, S6
```

As JSON: `{"startingState": "S0", "S0": {"isTerminatingState": false, "ε": "S1"}, "S1": {"isTerminatingState": false, "A-Za-z": "S2"}, "S2": {"isTerminatingState": false, "ε": ["S1", "S3"]}, ...}`.

Count check: 2 symbols (4 states, 2 edges) + a plus (2 states, 3 edges) + a star (2 states, 4 edges) + 1 concat edge = 8 states and 10 edges, which matches the real output.

Finally, `regex_to_nfa_json` (line 240) is `nfa_to_json(build_nfa(parse(regex)))`.

---

## 9. Likely TA questions

**Q: Why is the NFA not optimized (no merged states, no removed ε)?**
Because the assignment asks for Thompson's construction as in the lecture, and Part 2 will handle any redundant states anyway: subset construction removes the ε edges and minimization removes equivalent states. A bigger-but-regular NFA also makes the construction easy to check against the slides, and the fixed size bound (section 7) shows it is still linear in the regex.

**Q: How do you detect `[A-Za-z`?**
`bracket()` loops until it sees `]`. At the end of the input `peek()` returns `None`, and line 109-110 calls `fail("missing ']' to close the '['", pos=open_pos)`. The message is `missing ']' to close the '[' at position 0`. No files are written (`run` calls `parse` first).

**Q: Why left-associative?**
It is the usual convention, it matches how the `while` loops in `alt` and `concat` naturally build the tree (`node = (op, node, next)`), and it makes the AST, and therefore the state numbering, unique. It does not change the accepted language, since union and concatenation are associative.

**Q: What happens with `a**`?**
It is rejected: `postfix()` allows one quantifier per atom and fails on the second, with the message `repeated quantifier '*' ... at position 2`. The PDF's syntax table lists `? * +` one at a time, and Python's `re` also rejects `a**` ("multiple repeat"). The same language is still writable as `(a*)*`, where the group is an atom and the outer `*` applies once (6 states, 9 edges). Reasoning for every such choice: [06](06_open_issue_stacked_quantifiers.md).

**Q: Why does concatenation add an ε edge instead of merging two states?**
See 6.2. It is how the slides do it, and it can never create unwanted edges by merging.

**Q: Why are `+` and `?` not expanded as `AA*` and `A|ε`?**
Copying `A` would double the size per nested operator, and `ε` is not a symbol in our grammar. Dropping one edge of the star skeleton gives the same language with 2 extra states only.

**Q: Where do you reject `a|`? and `|a`?**
Both reach `atom()` with no valid first character: `|a` sees `|` (line 96-97, "empty alternative"), `a|` sees the end of input (line 77-78, "unexpected end of regex ..."). The messages differ because the position is different, but both are errors, as required.

**Q: Why not use Python's `re` module?**
The assignment wants the algorithms by hand. The test-suite compares our NFA's behavior against `re` on many strings (`test_against_python_re` in `tests/test_part1.py`) but the implementation itself uses only the standard library, and not `re`.

**Q: Is `_` allowed? Spaces? Unicode?**
No. `ALNUM` is explicit ASCII letters and digits (line 18). We could not use `str.isalnum()`, which also accepts letters like `é`.

**Q: What does `.` match?**
Any of the 62 alphanumerics (decision 4 in DESIGN.md). In Part 1 it is just a label `"."`; Part 2 interprets it.

**Q: Can the NFA have a state with both a letter edge and an ε edge?**
No (property 4). That is why a state in the JSON has either one ordinary label or only `ε`.

**Q: How are parentheses represented?**
They are not. `atom` returns the inner node from `alt()` unchanged (`src/part1_thompson.py:93`), so grouping only influences the shape of the tree.
