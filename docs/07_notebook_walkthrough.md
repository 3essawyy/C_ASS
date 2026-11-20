# Notebook Walkthrough

---

## Table of Contents

1. [PART 1 — Notebook Layout](#part-1)
   - [1.1 What does each notebook cell do?](#part-1-1)
   - [1.2 How does run() produce the four outputs?](#part-1-2)
   - [1.3 Why does Part 2 read nfa.json again?](#part-1-3)
2. [PART 2 — Part 1 Foundations](#part-2)
   - [2.1 What does Part 1 define before parsing?](#part-2-1)
   - [2.2 What is an AST?](#part-2-2)
   - [2.3 How is the AST stored in Python?](#part-2-3)
3. [PART 3 — The Regex Grammar](#part-3)
   - [3.1 Which characters may a regex contain?](#part-3-1)
   - [3.2 What are the grammar rules?](#part-3-2)
   - [3.3 Which strings does each rule accept?](#part-3-3)
   - [3.4 How do the rules encode precedence?](#part-3-4)
   - [3.5 How does it look in lecture-style BNF?](#part-3-5)
   - [3.6 What can the grammar not check?](#part-3-6)
   - [3.7 Which strings are rejected, and why?](#part-3-7)
4. [PART 4 — The Parser](#part-4)
   - [4.1 What is recursive-descent parsing?](#part-4-1)
   - [4.2 What state does the parser keep?](#part-4-2)
   - [4.3 How does alt() build unions?](#part-4-3)
   - [4.4 How does concat() build sequences?](#part-4-4)
   - [4.5 How does postfix() apply * + ?](#part-4-5)
   - [4.6 How does atom() choose what to read?](#part-4-6)
   - [4.7 How does bracket() read [ ... ]?](#part-4-7)
   - [4.8 What does parse() add around alt()?](#part-4-8)
   - [4.9 How does a(b|c)*d get parsed?](#part-4-9)
5. [PART 5 — The NFA Object](#part-5)
   - [5.1 What is the NFA class?](#part-5-1)
   - [5.2 How do new_state() and add() work?](#part-5-2)
   - [5.3 What does an NFA object hold for a|b?](#part-5-3)
   - [5.4 How does build() read a node?](#part-5-4)
   - [5.5 What does build() do for each node kind?](#part-5-5)
   - [5.6 How does build() turn ab into an NFA?](#part-5-6)
   - [5.7 How does build() turn a|b into an NFA?](#part-5-7)
   - [5.8 How does nfa_to_json() turn the NFA into JSON?](#part-5-8)

---

<a id="part-1"></a>
## PART 1 — Notebook Layout

<a id="part-1-1"></a>
### 1.1 What does each notebook cell do?

| Cell | Holds | Role |
|------|-------|------|
| **1** | `apt-get` and `pip` install of graphviz | Setup only |
| **3** | Part 1, 245 lines | regex → AST → NFA → NFA JSON |
| **5** | Part 2, 294 lines | NFA JSON → DFA → minimized DFA JSON |
| **7** | Drawing, 54 lines | FSM JSON → PNG via graphviz |
| **9** | `run()` glue, 36 lines | Chains Part 1, Part 2, drawing; writes 4 outputs |
| **11** | Input cell | `input()`, calls `run()`, prints and displays results |

- Cells 3, 5, 7, 9 only define → nothing executes until cell 11
- Colab shares one namespace → cell 9 calls Part 1 functions with no imports

<a id="part-1-2"></a>
### 1.2 How does run() produce the four outputs?

**Trigger:** cell 11 calls `run(regex, out_dir='outputs')`.

**Steps:**

```mermaid
%%{init: {'theme':'base'}}%%
graph TD
    r_a["regex_to_nfa_json<br/>validate, build NFA"] --> r_b["write nfa.json"]
    r_b --> r_c["render nfa.png"]
    r_c --> r_d["re-read nfa.json"]
    r_d --> r_e["nfa_json_to_min_dfa<br/>subset construction, minimize"]
    r_e --> r_f["write min_dfa.json"]
    r_f --> r_g["render min_dfa.png"]

    classDef core fill:#16213e,stroke:#0f3460,color:#fff
    classDef data fill:#0f3460,stroke:#533483,color:#fff
    classDef out fill:#2d3436,stroke:#00b894,color:#fff
    class r_a,r_e core
    class r_b,r_d,r_f data
    class r_c,r_g out
```

**Output:** a dict holding the four file paths plus the `nfa` and `dfa` dicts.

**Failure points:**
- invalid regex → `RegexError` raised before `os.makedirs`, nothing written
- graphviz missing → `nfa.json` already on disk, PNG and Part 2 never run

<a id="part-1-3"></a>
### 1.3 Why does Part 2 read nfa.json again?

**Context:** the assignment defines Part 2's input as the NFA file.

**Options:**

| | Pass the dict | Re-read the file |
|--|---------------|------------------|
| **Proves Part 2 works on a JSON file** | No | Yes |
| **Matches the assignment wording** | Loosely | Exactly |
| **Extra work** | None | One file read |

**Pick:** re-read the file — a TA's hand-made `nfa.json` then behaves like ours.

**Cost:** one extra disk read, negligible.

---

<a id="part-2"></a>
## PART 2 — Part 1 Foundations

<a id="part-2-1"></a>
### 2.1 What does Part 1 define before parsing?

**What:** three module-level definitions plus one helper, used by every Part 1 function.

**Responsibility:**
- `EPSILON = "ε"` — the JSON key for ε-edges
- `ALNUM` — explicit ASCII letters and digits, 62 characters
- `RegexError` — our own exception for invalid regexes
- `_category(c)` — digit, lower or upper; rejects mixed ranges like `[a-Z]`

**Implications:**
- `str.isalnum()` accepts Unicode like `é` → would break Part 2's 62-character alphabet
- Own exception type → glue catches invalid regexes, not real bugs like `KeyError`
- One `EPSILON` constant → same string everywhere, no typo drift

<a id="part-2-2"></a>
### 2.2 What is an AST?

**Definition:** a simplified parse tree: operators are interior nodes, operands are their children (Lec04, slides 64–65).

**Parts:** `tree = root + interior nodes + leaves`
- **Root** — top node; the operator applied last
- **Interior node** — an operator: `concat`, `union`, `star`, `plus`, `opt`
- **Leaf** — a symbol with no children: `a`, `.`, or `0-9`
- **Child** — an operand of its parent node

Input regex `a(b|c)*d`, as a simplified concrete tree (like a parse tree, every character is kept):

```mermaid
%%{init: {'theme':'base'}}%%
graph TD
    c_0["regex"] --> c_1["'a'"]
    c_0 --> c_2["factor"]
    c_0 --> c_3["'d'"]
    c_2 --> c_4["group"]
    c_2 --> c_5["'*' star"]
    c_4 --> c_6["'(' open"]
    c_4 --> c_7["alt"]
    c_4 --> c_8["')' close"]
    c_7 --> c_9["'b'"]
    c_7 --> c_10["bar sign"]
    c_7 --> c_11["'c'"]

    classDef core fill:#16213e,stroke:#0f3460,color:#fff
    classDef noise fill:#2d3436,stroke:#6c5ce7,color:#fff
    classDef leaf fill:#2d3436,stroke:#00b894,color:#fff
    class c_0,c_2,c_4,c_7 core
    class c_5,c_6,c_8,c_10 noise
    class c_1,c_3,c_9,c_11 leaf
```

The same regex as an AST (the purple punctuation nodes are gone):

```mermaid
%%{init: {'theme':'base'}}%%
graph TD
    a_0["concat"] --> a_1["concat"]
    a_0 --> a_2["sym d"]
    a_1 --> a_3["sym a"]
    a_1 --> a_4["star"]
    a_4 --> a_5["union"]
    a_5 --> a_6["sym b"]
    a_5 --> a_7["sym c"]

    classDef root fill:#1a1a2e,stroke:#e94560,color:#fff
    classDef op fill:#16213e,stroke:#0f3460,color:#fff
    classDef leaf fill:#2d3436,stroke:#00b894,color:#fff
    class a_0 root
    class a_1,a_4,a_5 op
    class a_2,a_3,a_6,a_7 leaf
```

**Implications:**
- Nesting shows the grouping → parentheses and `|` need no nodes
- Concatenation has no character in the regex → the AST adds an explicit `concat` node
- `star` sits above `union` → `*` applies to all of `(b|c)`
- Children are built before their parent → deeper nodes become NFA pieces first

> [!NOTE]
> The simplified concrete tree is illustrative; the real grammar tree has more levels.

<a id="part-2-3"></a>
### 2.3 How is the AST stored in Python?

**Definition:** each node is a Python tuple whose first item names the node kind.

**Parts:** `node = (kind, child, ...)`
- **Tuple** — fixed ordered list in parentheses; `t[0]` is its first item
- **`('sym', label)`** — leaf; label is a char, `.`, or bracket text like `0-9`
- **`('concat', A, B)`**, **`('union', A, B)`** — two children, left-associative
- **`('star', A)`**, **`('plus', A)`**, **`('opt', A)`** — one child

**Implications:**
- Kind is always `node[0]` → `build_nfa` picks the Thompson rule from it
- Children are tuples too → a whole tree is one nested value
- Plain tuples → `print(ast)` shows the full tree, easy to debug

**Example:**

```python
# regex: a(b|c)*d  -- the AST diagram above, written as nested tuples
ast = ("concat",
        ("concat",
          ("sym", "a"),
          ("star", ("union", ("sym", "b"), ("sym", "c")))),
        ("sym", "d"))

print(ast[0])      # concat          -> the root's kind
print(ast[2])      # ('sym', 'd')    -> the root's second child
```

More examples, from smallest to largest:

```python
parse("a")     # ('sym', 'a')                                   a lone leaf
parse("a|b")   # ('union', ('sym', 'a'), ('sym', 'b'))          two leaves under one operator
parse("a*")    # ('star', ('sym', 'a'))                         one child
```

```mermaid
%%{init: {'theme':'base'}}%%
graph TD
    ex_0["union"] --> ex_1["sym a"]
    ex_0 --> ex_2["sym b"]

    classDef op fill:#16213e,stroke:#0f3460,color:#fff
    classDef leaf fill:#2d3436,stroke:#00b894,color:#fff
    class ex_0 op
    class ex_1,ex_2 leaf
```

- The AST is not a class → no fields, no methods, only nested tuples
- Parentheses never appear → the tree shape carries the grouping

> [!NOTE]
> Tuples, indexing and nesting are Python, not lecture content.

---

<a id="part-3"></a>
## PART 3 — The Regex Grammar

<a id="part-3-1"></a>
### 3.1 Which characters may a regex contain?

**Definition:** 62 alphanumerics plus nine symbols; `-` is legal only inside `[ ]`.

**Parts:** `alphabet = ALNUM + . | ( ) [ ] * + ?` (`ALNUM` = `a-z A-Z 0-9`)

| Character | Role | Legal where |
|-----------|------|-------------|
| **ALNUM** | literal symbol | anywhere |
| **`.`** | any one alphanumeric | outside brackets |
| **`\|`** | choice between alternatives | between two concats |
| **`( )`** | grouping | around a whole alt |
| **`[ ]`** | character class | around items |
| **`* + ?`** | repeat 0+, 1+, 0 or 1 times | once, right after an atom |
| **`-`** | range, as in `a-z` | only inside `[ ]` |

**Implications:**
- Space is not in the alphabet → `a b` is an error, not a concatenation
- No escape character exists → a literal `*` or `(` cannot be matched
- Anything outside this table → `invalid character` error

<a id="part-3-2"></a>
### 3.2 What are the grammar rules?

**What:** five rules, one per precedence level plus the bracket contents (shorthand explained below).

| Rule | Reads as | Function |
|------|----------|----------|
| **alt** | one or more concats separated by `\|` | `alt()` |
| **concat** | one or more postfixes in a row | `concat()` |
| **postfix** | an atom, then at most one `*` `+` `?` | `postfix()` |
| **atom** | char, `.`, bracket expression, or parenthesized alt | `atom()` |
| **items** | one or more chars or ranges inside `[ ]` | `bracket()` |

```text
alt     := concat ('|' concat)*
concat  := postfix+
postfix := atom ('*' | '+' | '?')?
atom    := alnum | '.' | '[' items ']' | '(' alt ')'
items   := (alnum | alnum '-' alnum)+
```

Shorthand used in the rules above:

| Symbol | Means | Seen in |
|--------|-------|---------|
| `:=` | "is defined as" (lecture writes `→`) | every rule |
| `'x'` | the literal character x | `'\|'`, `'.'`, `'['` |
| `x*` | zero or more x | `('\|' concat)*` |
| `x+` | one or more x | `postfix+` |
| `x?` | zero or one x | `(...)?` in `postfix` |
| `( )` | group inside a rule | `('*' \| '+' \| '?')` |
| `\|` | choice | `alnum \| '.'` |

> [!NOTE]
> The shorthand `*`, `+`, `?` in rules is not lecture content; section 3.5 rewrites it in lecture form.

Which rule calls which:

```mermaid
%%{init: {'theme':'base'}}%%
graph LR
    g_a["alt"] --> g_b["concat"]
    g_b --> g_c["postfix"]
    g_c --> g_d["atom"]
    g_d -->|"'(' alt ')'"| g_a
    g_d --> g_e["items<br/>inside brackets"]

    classDef entry fill:#1a1a2e,stroke:#e94560,color:#fff
    classDef core fill:#16213e,stroke:#0f3460,color:#fff
    classDef data fill:#0f3460,stroke:#533483,color:#fff
    class g_a entry
    class g_b,g_c,g_d core
    class g_e data
```

**Implications:**
- `atom` calls `alt` again → groups nest to any depth, e.g. `((a|b)c)*`
- Each rule calls only the next tighter one → precedence follows from call order
- One procedure per rule → exactly the recursive-descent shape (Lec05, slides 64–66)

<a id="part-3-3"></a>
### 3.3 Which strings does each rule accept?

Each row tests one rule on its own; `items` is tested inside `[ ]`.

| Rule | Accepts | Rejects | Why rejected |
|------|---------|---------|--------------|
| **alt** | `a`, `a\|b`, `ab\|c*\|(d)` | `\|a`, `a\|`, `a\|\|b` | each side of `\|` needs a concat |
| **concat** | `a`, `ab`, `a*b+(c)` | empty string | needs one or more postfixes |
| **postfix** | `a`, `a*`, `(ab)+`, `[0-9]?`, `.*` | `a**`, `a*+`, `*a` | one operator at most, after an atom |
| **atom** | `a`, `.`, `[a-c5]`, `(a\|b)` | `*`, `()`, `[]`, `-` | matches none of the four forms |
| **items** | `a`, `abc`, `a-z`, `a-cA-C5`, `0-9a` | `[]`, `[-a]`, `[a-]`, `[a-Z]` | needs 1+ item; range needs both ends, same category |

Full parses, rule by rule:

| Regex | Rules used | AST |
|-------|------------|-----|
| `a*` | postfix: atom `a`, then `*` | `('star', ('sym','a'))` |
| `[a-c]+` | postfix: bracket atom `a-c`, then `+` | `('plus', ('sym','a-c'))` |
| `x?y` | concat of two postfixes | `('concat', ('opt', ('sym','x')), ('sym','y'))` |
| `a\|bc*` | alt of `a` and concat `bc*` | `('union', ('sym','a'), ('concat', ('sym','b'), ('star', ('sym','c'))))` |
| `(ab\|c)*d` | atom `( alt )` gets `*`, concat with `d` | `('concat', ('star', ('union', ('concat', ('sym','a'), ('sym','b')), ('sym','c'))), ('sym','d'))` |

What `a-cA-C5` means: it is the inside of `[a-cA-C5]`, not a regex on its own. The `items` rule splits it into three items.

| Item | Rule used | Characters |
|------|-----------|------------|
| `a-c` | range | `a`, `b`, `c` |
| `A-C` | range | `A`, `B`, `C` |
| `5` | single char | `5` |

- `[a-cA-C5]` matches exactly one character from those seven
- Part 1 stores it as one edge labelled `a-cA-C5` → Part 2 expands the label into the 7 characters

**Implications:**
- `[abc]` gives one leaf `abc`, not three → the bracket stays one NFA edge
- Parentheses leave no node → only the inner `union` appears in the AST
- `a*+` fails while `(a*)+` passes → stacking needs a group
- `(a)|(b)` has a top-level `|` → only `alt` derives the whole string
- Its parts `(a)` and `(b)` → each is a concat, a postfix and an atom
- `((a)|(b))` → also an atom, because the group hides the `|`
- Every rule's strings are a subset of the loosest rule's → `alt` accepts all of them

---

<a id="part-3-4"></a>
### 3.4 How do the rules encode precedence?

**Definition:** the tighter an operator binds, the deeper its rule sits in the call chain.

**Parts:** `precedence = alt < concat < postfix < atom` (loosest to tightest)

```mermaid
%%{init: {'theme':'base'}}%%
block-beta
    columns 1
    p_a["alt: loosest, splits on the bar sign"]
    p_b["concat: glues neighbours together"]
    p_c["postfix: applies star, plus, opt"]
    p_d["atom: tightest, char, dot, brackets, group"]

    style p_a fill:#5dade2,color:#fff
    style p_b fill:#3498db,color:#fff
    style p_c fill:#2874a6,color:#fff
    style p_d fill:#1a5276,color:#fff
```

**Implications:**
- `ab*` → `*` binds to `b` only, giving `a(b*)`
- `a|bc` → `concat` runs first, giving `a|(bc)`
- `(ab)*` → parentheses return to `alt`, so `*` covers `ab`
- `a|b|c` and `abc` group left: `(a|b)|c`, `(ab)c`

> [!NOTE]
> Left-associative grouping comes from the `while` loops in `alt()` and `concat()`, see sections 4.3 and 4.4.

<a id="part-3-5"></a>
### 3.5 How does it look in lecture-style BNF?

**Definition:** the same grammar using only `→` rules and ε, as in Lec05–06.

**Parts:** each shorthand turns into a plain rule pattern.
- **`x*`** — `X' → x X' | ε`, right-recursive, so no left recursion
- **`x+`** — `x` followed by `x*`
- **`x?`** — `X → x | ε`
- **`alnum ('-' alnum)?`** — left factored: `Item → ALNUM Range`, `Range → '-' ALNUM | ε`

```text
Alt     → Concat Alt'
Alt'    → '|' Concat Alt'  |  ε
Concat  → Postfix Concat'
Concat' → Postfix Concat'  |  ε
Postfix → Atom Quant
Quant   → '*'  |  '+'  |  '?'  |  ε
Atom    → ALNUM  |  '.'  |  '[' Items ']'  |  '(' Alt ')'
Items   → Item Items'
Items'  → Item Items'  |  ε
Item    → ALNUM Range
Range   → '-' ALNUM  |  ε
```

**Implications:**
- No rule starts with itself → no left recursion (Lec05)
- `Quant → ε` → an atom may stand alone
- `Quant` allows one operator → `a**` is not derivable
- `concat()` loops until `|`, `)` or end → that is FOLLOW(Concat)
- Each choice is decided by one lookahead character → no backtracking needed

**Example:** leftmost derivation of `ab*`, ending in the AST shape `concat(a, star(b))`.

```text
Alt
⇒ Concat Alt'
⇒ Postfix Concat' Alt'
⇒ Atom Quant Concat' Alt'
⇒ a Quant Concat' Alt'            Atom → ALNUM
⇒ a Concat' Alt'                  Quant → ε
⇒ a Postfix Concat' Alt'          Concat' → Postfix Concat'
⇒ a Atom Quant Concat' Alt'
⇒ a b Quant Concat' Alt'          Atom → ALNUM
⇒ a b * Concat' Alt'              Quant → '*'
⇒ a b * Alt'                      Concat' → ε
⇒ a b *                           Alt' → ε
```

> [!NOTE]
> The one-lookahead claim comes from comparing FIRST and FOLLOW sets by hand, not from a tool.

<a id="part-3-6"></a>
### 3.6 What can the grammar not check?

**Definition:** rules that compare two characters, which a grammar rule cannot express, live in code.

| Constraint | Example rejected | Checked in |
|------------|------------------|------------|
| Both range ends share one category | `[a-Z]`, `[a-5]` | `bracket()`, via `_category` |
| Range runs low to high | `[z-a]` | `bracket()`, `c > hi` |

**Implications:**
- Grammar accepts `[z-a]` shape → code adds a reversed-range error
- Categories are digit, lower, upper → ranges stay inside one run of the ASCII table

<a id="part-3-7"></a>
### 3.7 Which strings are rejected, and why?

**Definition:** every error maps to one broken rule or one code check, reported with its position.

| Regex | Broken rule | Message (shortened) |
|-------|-------------|---------------------|
| `""` | alt needs a concat | empty regular expression |
| `a)` | `)` with no open `(` | unexpected ')' |
| `(a` | group never closed | missing ')' to close the '(' |
| `()` | group needs an alt | unexpected ')' |
| `[]` | items needs 1 or more | empty bracket expression |
| `a\|\|b`, `\|a` | concat needs a postfix | empty alternative before/after '\|' |
| `a\|` | atom missing after `\|` | unexpected end of regex |
| `*a`, `(*a)` | quantifier without atom | '*' has nothing to repeat |
| `a**`, `a+?` | quant allows one operator | repeated quantifier |
| `a b`, `a$`, `a-b` | char not in alphabet | invalid character |
| `[a-]` | range needs a char after `-` | needs a letter or digit after '-' |
| `[-a]` | `-` cannot start items | invalid character '-' inside [...] |
| `[z-a]` | code check, reversed | range z-a is reversed |
| `[a-Z]` | code check, categories | range a-Z mixes categories |

**Implications:**
- Messages carry a position → the TA sees exactly where parsing stopped
- Invalid input raises `RegexError` → `run()` writes no files

---

<a id="part-4"></a>
## PART 4 — The Parser

<a id="part-4-1"></a>
### 4.1 What is recursive-descent parsing?

**Definition:** one function per grammar rule, each calling the functions of the rules it contains (Lec05, slides 64–66).

**Parts:** `parser = one function per rule + one shared position`
- **Recursive** — functions call each other in a cycle: `atom` → `alt` → `concat` → `postfix` → `atom`
- **Descent** — parsing starts at the top rule `alt` and goes down to `atom`
- **Top-down** — the tree is built from the root, reading left to right

**Implications:**
- Code shape equals grammar shape → a rule change means one function change
- Grammar is LL(1) (section 3.5) → each function peeks one character and commits
- Lecture's `A()` "choose a production" → ours chooses with `peek()`

**Example:** the lecture's loop over `X1 … Xk`, applied to the rule `postfix := atom ('*' | '+' | '?')?`.

```python
def postfix(self):
    node = self.atom()                      # Xi is a nonterminal -> call its function
    if self.peek() in ("*", "+", "?"):      # Xi is a terminal -> check the current character
        ...                                 # match it, then advance the input
    return node
```

<a id="part-4-2"></a>
### 4.2 What state does the parser keep?

**What:** class `_Parser` holds the regex text and one index `pos` into it.

**Responsibility:**
- `peek()` — returns the character at `pos` without moving; `None` at the end
- `self.pos += 1` — consumes one character
- `fail(msg)` — raises `RegexError` with `at position N` added

**In → Out:** `text` → AST tuple, through `alt()`.

**Depends on:** `RegexError`, `ALNUM`, `_category`.

**Implications:**
- One shared `pos` → functions consume input without passing it around
- `peek()` never moves → a function can look, then decide
- `peek()` returns `None` at the end → `concat` tests `is not None` before `in "|)"`
- `None in "|)"` raises `TypeError` → that guard is required, not style

> [!NOTE]
> A Python class bundles data (`text`, `pos`) with functions; `self` is that one object. Not lecture content.

<a id="part-4-3"></a>
### 4.3 How does alt() build unions?

**Trigger:** `parse()` starts here, and `atom()` calls it again for every `( ... )`.

**Steps:**
1. Call `concat()` once; its result is `node`.
2. While `peek()` is `|`: consume it, call `concat()`, set `node = ("union", node, right)`.
3. Return `node`.

```python
def alt(self):
    node = self.concat()
    while self.peek() == "|":
        self.pos += 1
        node = ("union", node, self.concat())      # left-associative
    return node
```

**Output:** the single concat result, or a left-nested chain of `union` nodes.

**Failure points:**
- `|a` → first `concat()` reaches `atom()` on `|` → "empty alternative"
- `a|` → second `concat()` reaches the end → "unexpected end of regex"
- `a||b` → second `concat()` sees `|` → "empty alternative"

```text
a|b|c:   node = a
         loop 1: node = ('union', a, b)
         loop 2: node = ('union', ('union', a, b), c)      # (a|b)|c
```

<a id="part-4-4"></a>
### 4.4 How does concat() build sequences?

**Trigger:** `alt()` needs an operand, on each side of every `|`.

**Steps:**
1. Call `postfix()` once; at least one factor is required.
2. While `peek()` is not `None`, `|` or `)`: `node = ("concat", node, self.postfix())`.
3. Return `node`.

```python
def concat(self):
    node = self.postfix()
    while self.peek() is not None and self.peek() not in "|)":
        node = ("concat", node, self.postfix())     # left-associative
    return node
```

**Output:** one postfix result, or a left-nested chain of `concat` nodes.

**Failure points:**
- empty operand → the first `postfix()` reaches `atom()` and fails there
- stray `)` after a complete regex → loop stops, `parse()` reports it

> [!NOTE]
> The stop set `| ) end` is FOLLOW(Concat); any other character starts another factor, so no `concat` character is needed.

<a id="part-4-5"></a>
### 4.5 How does postfix() apply * + ?

**Trigger:** `concat()` needs one factor.

**Steps:**
1. Call `atom()`; its result is `node`.
2. If `peek()` is `*`, `+` or `?`: wrap `node` as `star`, `plus` or `opt`, then consume it.
3. If another quantifier follows, fail.

```python
def postfix(self):
    node = self.atom()
    if self.peek() in ("*", "+", "?"):              # None is never in this tuple
        node = ({"*": "star", "+": "plus", "?": "opt"}[self.peek()], node)
        self.pos += 1
        if self.peek() in ("*", "+", "?"):
            self.fail(...)                          # a**, a+? are rejected
    return node
```

**Output:** the atom, or the atom wrapped in exactly one quantifier node.

**Failure points:**
- `a**`, `a+?` → step 3 → "repeated quantifier"
- `*a` → `atom()` meets `*` first → "nothing to repeat"

> [!NOTE]
> `{"*": "star", ...}[c]` is a Python dict lookup: it turns the character into the node name. Not lecture content.

<a id="part-4-6"></a>
### 4.6 How does atom() choose what to read?

**Trigger:** `postfix()` needs the thing a quantifier applies to.

**Steps:**

```mermaid
%%{init: {'theme':'base'}}%%
graph TD
    at_0["atom: c = peek()"] --> at_1{"what is c?"}
    at_1 -->|"end of input"| at_f1["fail: unexpected end"]
    at_1 -->|"letter, digit or dot"| at_2["consume, return sym c"]
    at_1 -->|"'['"| at_3["bracket()"]
    at_1 -->|"'('"| at_4["consume, alt(), expect ')', consume, return the node"]
    at_1 -->|"'*', '+' or '?'"| at_f2["fail: nothing to repeat"]
    at_1 -->|"bar sign"| at_f3["fail: empty alternative"]
    at_1 -->|"')'"| at_f4["fail: unexpected ')'"]
    at_1 -->|"anything else"| at_f5["fail: invalid character"]

    classDef core fill:#16213e,stroke:#0f3460,color:#fff
    classDef ok fill:#2d3436,stroke:#00b894,color:#fff
    classDef err fill:#2d3436,stroke:#6c5ce7,color:#fff
    class at_0,at_1,at_3,at_4 core
    class at_2 ok
    class at_f1,at_f2,at_f3,at_f4,at_f5 err
```

The group branch in code:

```python
if c == "(":
    open_pos = self.pos              # remember where the group opened
    self.pos += 1
    node = self.alt()                # recursion: the inside is a whole regex
    if self.peek() != ")":
        if self.peek() is None:
            self.fail("missing ')' to close the '('", pos=open_pos)
        self.fail(f"unexpected '{self.peek()}', expected ')'")
    self.pos += 1
    return node                      # no node for the parentheses
```

**Output:** a `("sym", ...)` leaf, or the AST of the group's inside.

**Failure points:**
- `(a` → reported at the `(`, not at the end, because of `open_pos`
- `()` → inner `alt()` meets `)` → "unexpected ')'"

<a id="part-4-7"></a>
### 4.7 How does bracket() read [ ... ]?

**Trigger:** `atom()` sees `[`.

**Steps:**

```mermaid
%%{init: {'theme':'base'}}%%
graph TD
    bk_0["skip '[', remember start, count = 0"] --> bk_1{"c = peek()"}
    bk_1 -->|"end of input"| bk_f1["fail: missing ']'"]
    bk_1 -->|"not a letter or digit"| bk_f2["fail: invalid character"]
    bk_1 -->|"letter or digit"| bk_2["consume c"]
    bk_2 --> bk_3{"next is '-'?"}
    bk_3 -->|"no"| bk_4["count = count + 1"]
    bk_3 -->|"yes"| bk_6["check hi: letter or digit, same category, c <= hi; consume '-' and hi"]
    bk_6 --> bk_4
    bk_4 --> bk_1
    bk_1 -->|"']'"| bk_5{"count == 0?"}
    bk_5 -->|"yes"| bk_f3["fail: empty bracket"]
    bk_5 -->|"no"| bk_7["label = text from start to here, skip ']', return sym label"]

    classDef core fill:#16213e,stroke:#0f3460,color:#fff
    classDef ok fill:#2d3436,stroke:#00b894,color:#fff
    classDef err fill:#2d3436,stroke:#6c5ce7,color:#fff
    class bk_0,bk_1,bk_2,bk_3,bk_4,bk_5,bk_6 core
    class bk_7 ok
    class bk_f1,bk_f2,bk_f3 err
```

**Output:** one leaf `("sym", label)`; the label is the text inside the brackets, as written.

**Failure points:**
- `[a-Z]` → category check → "mixes categories"
- `[z-a]` → order check → "reversed"
- `[a-]` → `hi` missing → "needs a letter or digit after '-'"
- `[-a]` → `-` is not a letter or digit → "invalid character"
- `[a-b-c]` → second `-` is not a letter or digit → "invalid character"

> [!NOTE]
> Example: `[a-cA-C5]` loops three times (`a-c`, `A-C`, `5`) and returns `('sym', 'a-cA-C5')`.

<a id="part-4-8"></a>
### 4.8 What does parse() add around alt()?

**What:** the public entry point; it validates, runs `alt()`, then checks nothing is left over.

**Responsibility:**
- Rejects an empty or non-string regex
- Creates `_Parser(regex)` and calls `alt()`
- Fails if any character remains after `alt()` returns

**In → Out:** `str` → AST tuple, or `RegexError`.

**Depends on:** `_Parser`, `RegexError`.

**Implications:**
- `alt()` stops at `)` → `a)` reaches the leftover check, "no matching '('"
- Empty check runs before the parser → `""` never reaches `peek()`
- Only an unmatched `)` can remain → the check can name it

<a id="part-4-9"></a>
### 4.9 How does a(b|c)*d get parsed?

**Trigger:** `parse("a(b|c)*d")`; the characters sit at positions 0 to 7.

**Steps:**

```text
alt()       pos=0 'a'            # needs a concat
  concat()  pos=0 'a'            # needs a postfix
    postfix() pos=0 'a'
      atom()  pos=0 'a'          # letter: consume, ('sym','a')
    postfix() pos=1 '('          # concat's loop: next is not | ) or end
      atom()  pos=1 '('          # consume '(' and call alt() for the inside
        alt()   pos=2 'b'
          concat() pos=2 'b'     # postfix -> atom -> ('sym','b')
                                 # alt's loop sees '|' at 3 and consumes it
          concat() pos=4 'c'     # postfix -> atom -> ('sym','c')
                                 # alt returns ('union', b, c); peek is ')'
      back in atom: consume ')'  # no node for the parentheses
    back in postfix: peek is '*' # wrap -> ('star', union), consume it
    postfix() pos=7 'd'          # concat's loop continues
      atom()  pos=7 'd'          # ('sym','d')
                                 # end of input: loops stop, nothing left
```

**Output:** `('concat', ('concat', a, ('star', ('union', b, c))), d)`, the AST from section 2.2.

**Failure points:**
- delete the `)` → `atom()` reports "missing ')'" at position 1
- add a second `*` after the first → `postfix()` reports "repeated quantifier"

> [!NOTE]
> Trace lines are the real call order, recorded by wrapping each method and printing `pos` and `peek()`; comments added by hand.

---

<a id="part-5"></a>
## PART 5 — The NFA Object

<a id="part-5-1"></a>
### 5.1 What is the NFA class?

**What:** a plain container for the machine that `build_nfa` assembles; it holds data and has no algorithm.

**Responsibility:**
- `start` — id of the start state, set last by `build_nfa`
- `accept` — id of the one accept state (Thompson gives exactly one)
- `transitions` — list of `(src, label, dst)` triples, the arrows δ
- `n_states` — how many states exist so far

**In → Out:** `build_nfa` fills it → `nfa_to_json` reads it.

**Depends on:** nothing; `EPSILON` only appears as a label inside the triples.

**Implications:**
- A state is only an int → there is no `State` object and no list of states
- A list, not a dict → several edges with the same label from one state all survive (nondeterminism)
- List order is kept → it decides the BFS order, so the names `S0`, `S1`, … in the JSON

> [!NOTE]
> `class`, `self` and `__init__` are Python, not lecture content. `__init__` runs once on `NFA()`; `self` is the object being built.

<a id="part-5-2"></a>
### 5.2 How do new_state() and add() work?

**Trigger:** `build_nfa` needs a fresh state, or an arrow between two states.

**Steps:**
1. `new_state()` adds 1 to `n_states`.
2. It returns `n_states - 1`, the id of the state just made.
3. `add(src, label, dst)` appends one triple to `transitions`; nothing is checked or merged.

```python
def new_state(self):
    self.n_states += 1
    return self.n_states - 1      # the count before the +1 is the new id

def add(self, src, label, dst):
    self.transitions.append((src, label, dst))
```

**Output:** ids 0, 1, 2, … in creation order, never repeated.

| `n_states` before | after `+= 1` | returns |
|---|---|---|
| 0 | 1 | 0 |
| 1 | 2 | 1 |
| 2 | 3 | 2 |

**Failure points:**
- Dropping the `return` → the state exists but the caller has no id, so no arrow can reach it
- Returning `n_states` without the `- 1` → every id is off by one

> [!NOTE]
> The returned number is a creation index, not a list index: nothing is stored at that position.

<a id="part-5-3"></a>
### 5.3 What does an NFA object hold for a|b?

**Trigger:** `build_nfa(parse("a|b"))`.

**Steps:**

| Step | Call | Effect |
|------|------|--------|
| build `a` | `new_state()` twice, `add(0, 'a', 1)` | states 0, 1 |
| build `b` | `new_state()` twice, `add(2, 'b', 3)` | states 2, 3 |
| union start | `new_state()`, then `add(4, ε, 0)`, `add(4, ε, 2)` | state 4 |
| union accept | `new_state()`, then `add(1, ε, 5)`, `add(3, ε, 5)` | state 5 |

**Output:** the object as it sits in memory.

```python
nfa.start        # 4
nfa.accept       # 5
nfa.n_states     # 6
nfa.transitions  # [(0, 'a', 1), (2, 'b', 3),
                 #  (4, 'ε', 0), (4, 'ε', 2),
                 #  (1, 'ε', 5), (3, 'ε', 5)]
```

Before any building, `NFA()` holds `start=None`, `accept=None`, `transitions=[]`, `n_states=0`.

```mermaid
%%{init: {'theme':'base'}}%%
graph LR
    nf_4(("4 start")) -->|"ε"| nf_0(("0"))
    nf_4 -->|"ε"| nf_2(("2"))
    nf_0 -->|"a"| nf_1(("1"))
    nf_2 -->|"b"| nf_3(("3"))
    nf_1 -->|"ε"| nf_5((("5 accept")))
    nf_3 -->|"ε"| nf_5

    classDef st fill:#16213e,stroke:#0f3460,color:#fff
    classDef acc fill:#2d3436,stroke:#00b894,color:#fff
    class nf_4,nf_0,nf_1,nf_2,nf_3 st
    class nf_5 acc
```

**Failure points:**
- `start` is 4, not 0 → the union makes its new start after both branches, so it gets a later id
- Ids 4 and 5 are temporary → `nfa_to_json` renames them (4 becomes `S0`)

> [!NOTE]
> Run `nfa = build_nfa(parse("a|b")); print(nfa.start, nfa.accept, nfa.transitions)` to see this live.

<a id="part-5-4"></a>
### 5.4 How does build() read a node?

**Definition:** `build(node)` takes one AST tuple and returns `(start, accept)`, the entry and exit state ids of that node's piece of the NFA.

**Parts:** `node = (kind, item1, item2?)`
- **`node[0]`** — position 0 of the tuple: the kind string, in every node
- **`node[1]`** — a label for `sym`, the left child for `concat` and `union`, the only child for `star`, `plus`, `opt`
- **`node[2]`** — the right child, only in `concat` and `union`

| Node | `node[0]` | `node[1]` | `node[2]` |
|---|---|---|---|
| `('sym', 'a')` | `'sym'` | `'a'` | none |
| `('sym', 'a-c')` (a bracket) | `'sym'` | `'a-c'` | none |
| `('star', X)` | `'star'` | `X` | none |
| `('union', X, Y)` | `'union'` | `X` | `Y` |

**Implications:**
- `kind = node[0]` is read again in every call → a child's kind is its own, not the parent's
- `build(node[1])` passes the child tuple down → inside that call it is called `node`
- `node[0]` is a tuple position, not a state id → the `0` in `(0, 'a', 1)` is a different thing

**Example:** `a|b` is `('union', ('sym','a'), ('sym','b'))`.

| Call | `node` inside | `kind` | `node[1]` |
|---|---|---|---|
| `build(ast)` | the whole union | `'union'` | `('sym','a')` |
| `build(node[1])` | `('sym','a')` | `'sym'` | `'a'` |
| `build(node[2])` | `('sym','b')` | `'sym'` | `'b'` |

> [!NOTE]
> Tuple indexing and recursion are Python, not lecture content. The four fragment shapes are Thompson's, from the lectures.

<a id="part-5-5"></a>
### 5.5 What does build() do for each node kind?

**Trigger:** `build_nfa` calls `build(ast)` once; every node then calls `build` on its children.

**Steps:**
1. Read `kind = node[0]`.
2. Build the children first, so they get the lower ids.
3. Create any new states and add the ε-edges that join the pieces.
4. Return `(start, accept)` of the combined piece.

| Kind | New states | Edges added | Returns |
|---|---|---|---|
| `sym` | 2 | one labelled edge `s → f` | `(s, f)` |
| `concat` | 0 | `A.accept → B.start` (ε) | `(A.start, B.accept)` |
| `union` | 2, made after both branches | `s → A.start`, `s → B.start`, `A.accept → f`, `B.accept → f` (all ε) | `(s, f)` |
| `star` | 2 | `s → A.start`, loop `A.accept → A.start`, `A.accept → f`, skip `s → f` | `(s, f)` |
| `plus` | 2 | the same without the skip | `(s, f)` |
| `opt` | 2 | the same without the loop | `(s, f)` |

**Output:** the root's pair becomes `nfa.start` and `nfa.accept`.

**Failure points:**
- Reordering the `add` calls → the order of `transitions` changes, so the BFS names `S0`, `S1`, … change
- Creating the new states before the children → ids change (a union's start would be 0, not 4)

> [!NOTE]
> Real output: `a*` gives start 2, accept 3, edges `(0,'a',1)`, `(2,'ε',0)`, `(1,'ε',0)`, `(1,'ε',3)`, `(2,'ε',3)`. The loop edge is `(1,'ε',0)`; the skip edge is `(2,'ε',3)`.

<a id="part-5-6"></a>
### 5.6 How does build() turn ab into an NFA?

**Trigger:** `build_nfa(parse("ab"))`; the AST is `('concat', ('sym','a'), ('sym','b'))`.

**Steps:**

| Step | Code | Values | Effect |
|---|---|---|---|
| 1 | `a_s, a_f = build(node[1])` | `new_state()` gives 0 and 1, then `add(0, 'a', 1)` | `a_s=0`, `a_f=1` |
| 2 | `b_s, b_f = build(node[2])` | `new_state()` gives 2 and 3, then `add(2, 'b', 3)` | `b_s=2`, `b_f=3` |
| 3 | `nfa.add(a_f, EPSILON, b_s)` | `add(1, 'ε', 2)` | glues the two pieces |
| 4 | `return a_s, b_f` | `return 0, 3` | enters at 0, exits at 3 |

`add(src, label, dst)` means "from `src`, on `label`, go to `dst`"; the first argument is where the arrow starts, not the machine's start state.

```mermaid
%%{init: {'theme':'base'}}%%
graph LR
    ab_0(("0 start")) -->|"a"| ab_1(("1"))
    ab_1 -.->|"ε added by concat"| ab_2(("2"))
    ab_2 -->|"b"| ab_3((("3 accept")))

    classDef st fill:#16213e,stroke:#0f3460,color:#fff
    classDef acc fill:#2d3436,stroke:#00b894,color:#fff
    class ab_0,ab_1,ab_2 st
    class ab_3 acc
```

**Output:** `start=0`, `accept=3`, `transitions = [(0,'a',1), (2,'b',3), (1,'ε',2)]`.

**Failure points:**
- Only step 3 belongs to `concat`; the other two edges come from the `sym` calls
- States 1 and 2 become inner states → the caller only ever sees `(0, 3)`

<a id="part-5-7"></a>
### 5.7 How does build() turn a|b into an NFA?

**Trigger:** `build_nfa(parse("a|b"))`; the AST is `('union', ('sym','a'), ('sym','b'))`.

**Steps:**
1. Build the left branch, then the right branch.
2. Make a new start state `s`; add an ε-edge from it into each branch.
3. Make a new accept state `f`; add an ε-edge from each branch's exit into it.
4. Return `(s, f)`.

```python
if kind == "union":
    a_s, a_f = build(node[1])        # left branch
    b_s, b_f = build(node[2])        # right branch
    s = nfa.new_state()              # new start
    nfa.add(s, EPSILON, a_s)         # choose the left branch ...
    nfa.add(s, EPSILON, b_s)         # ... or the right one
    f = nfa.new_state()              # new accept
    nfa.add(a_f, EPSILON, f)         # left branch finished
    nfa.add(b_f, EPSILON, f)         # right branch finished
    return s, f
```

| Step | Code | Values | Effect |
|---|---|---|---|
| 1 | `build(node[1])` | states 0, 1; `add(0, 'a', 1)` | `a_s=0`, `a_f=1` |
| 2 | `build(node[2])` | states 2, 3; `add(2, 'b', 3)` | `b_s=2`, `b_f=3` |
| 3 | `s = nfa.new_state()` | `s = 4` | new start |
| 4 | two `nfa.add(s, EPSILON, …)` | `add(4,'ε',0)`, `add(4,'ε',2)` | the choice |
| 5 | `f = nfa.new_state()` | `f = 5` | new accept |
| 6 | two `nfa.add(…, EPSILON, f)` | `add(1,'ε',5)`, `add(3,'ε',5)` | both branches rejoin |
| 7 | `return s, f` | `return 4, 5` | enters at 4, exits at 5 |

```mermaid
%%{init: {'theme':'base'}}%%
graph LR
    un_4(("4 start")) -.->|"ε"| un_0(("0"))
    un_4 -.->|"ε"| un_2(("2"))
    un_0 -->|"a"| un_1(("1"))
    un_2 -->|"b"| un_3(("3"))
    un_1 -.->|"ε"| un_5((("5 accept")))
    un_3 -.->|"ε"| un_5

    classDef st fill:#16213e,stroke:#0f3460,color:#fff
    classDef acc fill:#2d3436,stroke:#00b894,color:#fff
    class un_4,un_0,un_1,un_2,un_3 st
    class un_5 acc
```

The four dashed ε-edges are the ones `union` adds; the `a` and `b` edges come from the two `sym` calls.

**Output:** `start=4`, `accept=5`, `transitions = [(0,'a',1), (2,'b',3), (4,'ε',0), (4,'ε',2), (1,'ε',5), (3,'ε',5)]`.

**Failure points:**
- New states are made after both branches → the start is 4, not 0
- Union's exits come from each branch's `a_f` and `b_f` → in `ab|c` they are 3 and 5, not the symbol states

**Example:** `ab|c` has a concat inside the left branch. The left branch is states 0–3 with exit `a_f = 3`; the right branch is states 4–5 with exit `b_f = 5`. Union then adds `s = 6` and `f = 7`, with edges `(6,'ε',0)`, `(6,'ε',4)`, `(3,'ε',7)`, `(5,'ε',7)`.

> [!NOTE]
> Why one new accept state and not two: Thompson's pieces always have exactly one accept state, so the caller can treat any piece the same way. Why the start is separate: a choice needs a state with two ε-edges, and neither branch's own start can supply that without changing the other branch.

<a id="part-5-8"></a>
### 5.8 How does nfa_to_json() turn the NFA into JSON?

**Trigger:** `regex_to_nfa_json` calls `nfa_to_json(build_nfa(parse(regex)))`; `run()` later writes the result to `nfa.json`.

**Steps:**
1. Regroup the flat `transitions` list by source state → `out_edges`.
2. Run a BFS from `nfa.start`; the first visit gives each state its name → `names` and `queue`.
3. Walk `queue` and write one entry per state, translating ids through `names` → the result dict.

**Input:** an `NFA` object; the function reads `start`, `accept` and `transitions`, and ignores `n_states`.

**Output:** a dict with `startingState`, then one entry per state: `isTerminatingState` plus one key per label. A label with one target maps to a string, several targets to a list.

The data for `a|b`, step by step (old ids in steps 1 and 2, new names in step 3):

```python
# input
nfa.start = 4;  nfa.accept = 5
nfa.transitions = [(0,'a',1), (2,'b',3), (4,'ε',0), (4,'ε',2), (1,'ε',5), (3,'ε',5)]

# step 1: out_edges
{0: [('a',1)], 2: [('b',3)], 4: [('ε',0), ('ε',2)], 1: [('ε',5)], 3: [('ε',5)]}

# step 2: names and queue
names = {4: "S0", 0: "S1", 2: "S2", 1: "S3", 3: "S4", 5: "S5"}
queue = [4, 0, 2, 1, 3, 5]

# step 3: result
{"startingState": "S0",
 "S0": {"isTerminatingState": False, "ε": ["S1", "S2"]},
 "S1": {"isTerminatingState": False, "a": "S3"},
 "S2": {"isTerminatingState": False, "b": "S4"},
 "S3": {"isTerminatingState": False, "ε": "S5"},
 "S4": {"isTerminatingState": False, "ε": "S5"},
 "S5": {"isTerminatingState": True}}
```

```mermaid
%%{init: {'theme':'base'}}%%
graph TD
    nj_in["nfa.transitions, nfa.start, nfa.accept"] --> nj_1["step 1: out_edges"]
    nj_in --> nj_2
    nj_1 --> nj_2["step 2: names and queue"]
    nj_1 --> nj_3
    nj_2 --> nj_3["step 3: result dict"]
    nj_in --> nj_3

    classDef data fill:#0f3460,stroke:#533483,color:#fff
    classDef step fill:#16213e,stroke:#0f3460,color:#fff
    class nj_in data
    class nj_1,nj_2,nj_3 step
```

**Step 1 in detail:** each triple is appended to its source's list; the first edge from a state creates the key. A state with no outgoing edge has no key, which is why later code uses `out_edges.get(state, [])`.

| Triple read (for `a*`) | Effect |
|---|---|
| `(0,'a',1)` | new key 0 → `[('a',1)]` |
| `(2,'ε',0)` | new key 2 → `[('ε',0)]` |
| `(1,'ε',0)` | new key 1 → `[('ε',0)]` |
| `(1,'ε',3)` | key 1 exists → `[('ε',0), ('ε',3)]` |
| `(2,'ε',3)` | key 2 exists → `[('ε',0), ('ε',3)]` |

**Step 2 in detail:** the loop reads `queue[i]`, and every state reached for the first time gets `f"S{len(names)}"` and is appended to the queue. For `a|b`:

| `i` | State read | Edges | `names` gains | `queue` after |
|---|---|---|---|---|
| 0 | 4 | `ε→0`, `ε→2` | `0: S1`, `2: S2` | `[4, 0, 2]` |
| 1 | 0 | `a→1` | `1: S3` | `[4, 0, 2, 1]` |
| 2 | 2 | `b→3` | `3: S4` | `[4, 0, 2, 1, 3]` |
| 3 | 1 | `ε→5` | `5: S5` | `[4, 0, 2, 1, 3, 5]` |
| 4 | 3 | `ε→5` | nothing, 5 is already named | unchanged |
| 5 | 5 | none | nothing | unchanged |

**Step 3 in detail:** per state it groups the edges by label, writing new names; the key is `names[state]` and each target is `names[dst]`.

| State | Key | `grouped` | Terminating? |
|---|---|---|---|
| 4 | `S0` | `{'ε': ['S1','S2']}`, a list | no |
| 0 | `S1` | `{'a': ['S3']}`, a string | no |
| 2 | `S2` | `{'b': ['S4']}`, a string | no |
| 1 | `S3` | `{'ε': ['S5']}`, a string | no |
| 3 | `S4` | `{'ε': ['S5']}`, a string | no |
| 5 | `S5` | `{}` | yes, `5 == nfa.accept` |

**Implications:**
- The machine never changes → only names and layout do
- BFS names states level by level → the start is always `S0`, even when its id is 4
- Names follow the order of `transitions` → the `add` order in `build` decides who is `S1` and who is `S2`
- `queue` is also the output order → Python dicts keep insertion order, so the entries come out S0, S1, S2, …
- `if dst not in names` is needed → state 5 is reached twice and must be named once

**Failure points:**
- Reordering the `add` calls in `build` → the names change, so a grader comparing the JSON sees a difference
- A state not reachable from the start would be dropped → none exist in a Thompson NFA

One edge across the steps: `(0,'a',1)` becomes `out_edges[0] = [('a',1)]`, then `names[0] = "S1"` and `names[1] = "S3"`, then `result["S1"]["a"] = "S3"`.

> [!NOTE]
> The `a|b` JSON above was checked against a real run; the `out_edges` for `a*` was built by hand from its real transitions. `out_edges`, `queue` and `names` are our own variable names, not lecture terms.
