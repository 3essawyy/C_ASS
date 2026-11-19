# Open issue: stacked quantifiers (`a**`, `a+?`, `a??`, …)

> **Status: undecided. The code is deliberately left unchanged.** This page records how the
> tool currently behaves, how other regex dialects disagree, and the options, so the
> decision can be made (or raised with the TA) with full information.

## 1. The question

The assignment's syntax table lists `?`, `*` and `+` individually. It never says whether they
may be **stacked** directly on top of each other, as in `a**`, `a+*`, `a+?`, `a??` or `a*+?`.
Different "regex" traditions answer this differently:

| Tradition | What `a**` / `a+?` / `a?+` mean |
|---|---|
| **Formal language theory** (the lecture and textbooks) | A postfix operator applies to the expression on its left, so `a+?` = `(a+)?` and `a**` = `(a*)*`. Always valid. |
| **Python `re`** | `a**`, `a+*` and `a?*` are **errors** ("multiple repeat"). `a*?`, `a+?` and `a??` are **lazy** quantifiers. Since Python 3.11, `a*+`, `a++` and `a?+` are **possessive** quantifiers. |
| **PCRE / Java / JavaScript** | Lazy (`*? +? ??`) and possessive (`*+ ++ ?+`) suffixes, as in Python. Three stacked operators are an error. |
| **POSIX ERE** | Stacked repetition is undefined behaviour. |
| Friend's notebook (last semester) | Rejects any two quantifiers in a row ("Repeated unary operators are invalid"). |

## 2. What our tool does today

The grammar rule is `postfix := atom ('*' | '+' | '?')*`, implemented by `postfix()` in
`src/part1_thompson.py`. Any number of quantifiers is accepted, and each one wraps the
previous result with its Thompson rule. For example, `a+?` builds `opt(plus(a))`.

This is the **formal-language reading**. It is internally consistent: each extra quantifier
adds exactly 2 NFA states, and the subset construction handles the extra ε-cycles because
ε-closure uses a visited set.

### Every 2- and 3-quantifier combination, measured

The rows below come from running the real code (minimized DFA, no dead state). The
"language" column was checked on the strings `ε, a, aa, aaa`.

| Regex | Our NFA states | Our min-DFA states | **Our language** | Python `re` (fullmatch) |
|---|---|---|---|---|
| `a**` | 6 | 1 | a\* | ERROR: multiple repeat |
| `a*+` | 6 | 1 | a\* | possessive → a\* |
| `a*?` | 6 | 1 | a\* | lazy → a\* |
| `a+*` | 6 | 1 | a\* | ERROR: multiple repeat |
| `a++` | 6 | 2 | a+ | possessive → a+ |
| **`a+?`** | 6 | 1 | **a\*** (accepts ε) | **lazy → a+** (rejects ε) ⚠️ |
| `a?*` | 6 | 1 | a\* | ERROR: multiple repeat |
| **`a?+`** | 6 | 1 | **a\*** (accepts aa) | **possessive → a?** (rejects aa) ⚠️ |
| `a??` | 6 | 2 | a? | lazy → a? |
| all 27 triples (`a***` … `a???`) | 8 | 1 or 2 | `a+++` → a+, `a???` → a?, all others → a\* | all ERROR: multiple repeat |

Nested groups behave the same way: `(a*)*`, `(a+)?`, `(a?)+` and `((a*)*)*` all give a
1-state minimized DFA (a\*), and `(a?)?` gives a? (2 states).

### The algebra behind the table

Under the formal reading, stacking always collapses to one of `X*`, `X+` or `X?`:

```
X**  = X*      X*+ = X*      X*? = X*
X+*  = X*      X++ = X+      X+? = X*     <- (X+)? : "one or more, or nothing"
X?*  = X*      X?+ = X*      X?? = X?     <- (X?)+ : "zero or one, repeated" = X*
```

So the stacked forms never add expressive power. They only add NFA states, which the
minimizer then removes.

## 3. Where the readings actually disagree ⚠️

Most combinations end up meaning the same language however you read them. Two do not:

| Input | Formal reading (ours) | Python/PCRE reading | Witness string |
|---|---|---|---|
| `a+?` | `(a+)?` = a\* | lazy `a+` = a+ | `""` is accepted by us, rejected by Python |
| `a?+` | `(a?)+` = a\* | possessive `a?` = a? | `"aa"` is accepted by us, rejected by Python |

A TA who builds test cases with Python or an online regex tester (regex101 and similar)
would expect the Python column for these two inputs.

## 4. Edge cases that are already settled (no ambiguity)

The following are rejected with a clear message, in every reading:

| Input | Message |
|---|---|
| `*`, `?a` | `'*' has nothing to repeat at position 0` (and the same for `?`) |
| `a\|*` | `'*' has nothing to repeat at position 2` |
| `(*a)`, `(?)`, `a(+b)` | `'…' has nothing to repeat at position N` |
| `a*\|` | `unexpected end of regex, expected a character, '(' or '[' at position 3` |

The following are accepted, and are ordinary under every reading: `[a]*?` is treated like
`a*?`, and `.**` is treated like `.*`.

## 5. Options

| Option | Behaviour | Pros | Cons |
|---|---|---|---|
| **A. Keep current** (formal reading) | Accept everything and nest the rules | Matches the lecture's theory; "exactly as the algorithm" (each operator gets its rule); no special cases | `a+?` and `a?+` differ from Python/regex101 |
| **B. Reject all stacking** (friend's choice) | Any quantifier followed by a quantifier is an error | Avoids the dialect question entirely; simple to explain | Rejects inputs that are valid in formal theory, such as `(a*)*`-style `a**` |
| **C. Python-compatible** | Error on `** +* ?*` and on triples; treat `*? +? ??` as their base quantifier (laziness doesn't change the accepted language); treat `*+ ++ ?+` as possessive | Agrees with Python on every case | Possessive semantics can't be expressed by Thompson's construction in general; it goes beyond the assignment's syntax table |
| **D. Reject only the ambiguous ones** | Error on `+?` and `?+` (and on stacks containing them) | Never silently disagrees with Python | Ad hoc; harder to justify |

**Recommendation:** keep **A**, but ask the TA one question: *"Are stacked quantifiers like
`a**` or `a+?` part of the test cases, and if so, do you read `a+?` as `(a+)?`?"* If the
answer is "they won't be tested" or "yes, `(a+)?`", nothing needs to change. If they want
them rejected, option **B** is a 3-line change in `postfix()`: raise `RegexError` when
another quantifier follows.

## 6. How to reproduce the table

```bash
cd src
python3 -c "
import itertools
from part1_thompson import regex_to_nfa_json
from part2_dfa import nfa_json_to_min_dfa
for n in (2, 3):
    for q in itertools.product('*+?', repeat=n):
        rx = 'a' + ''.join(q)
        nfa = regex_to_nfa_json(rx)
        print(rx, len(nfa) - 1, len(nfa_json_to_min_dfa(nfa)) - 1)
"
```
