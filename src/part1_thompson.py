"""Part 1: regex -> AST (recursive descent) -> Thompson NFA -> NFA JSON.

Pipeline:  regex string --parse()--> AST --build_nfa()--> NFA --nfa_to_json()--> dict

Supported syntax: alphanumerics, '|', '(...)', '[...]' (single chars and ranges),
'.', and the postfix operators '?', '*', '+'.  Nothing else is allowed.

Grammar (precedence: postfix > concatenation > '|'):
    alt     := concat ('|' concat)*
    concat  := postfix+
    postfix := atom ('*' | '+' | '?')?           # one quantifier at most (a**, a+? are errors)
    atom    := alnum | '.' | '[' items ']' | '(' alt ')'
    items   := (alnum | alnum '-' alnum)+        # range ends in the same category, x <= y
"""
import string

EPSILON = "ε"
ALNUM = set(string.ascii_letters + string.digits)   # ASCII only (str.isalnum accepts unicode)


class RegexError(Exception):
    """Raised for an invalid regular expression (message includes the position)."""


# ---------------------------------------------------------------- parsing
# AST nodes are tuples:
#   ('sym', label)   label is the char, '.', or the inside of a bracket expression
#   ('concat', A, B) ('union', A, B)   binary, left-associative
#   ('star', A) ('plus', A) ('opt', A)

def _category(c):
    """digit / lower / upper -- used to check that range ends are compatible."""
    if c in string.digits:
        return "digit"
    if c in string.ascii_lowercase:
        return "lower"
    return "upper"


class _Parser:
    def __init__(self, text):
        self.text = text
        self.pos = 0

    def peek(self):
        if self.pos < len(self.text):
            return self.text[self.pos]
        else:
            return None                                 # end of input

    def fail(self, msg, pos=None):
        if pos is None:
            pos = self.pos                              # default: report the current position
        raise RegexError(f"{msg} at position {pos}")

    # alt := concat ('|' concat)*
    def alt(self):
        node = self.concat()
        while self.peek() == "|":
            self.pos += 1
            node = ("union", node, self.concat())      # left-associative
        return node

    # concat := postfix+   (stops at '|', ')' or end of input)
    def concat(self):
        node = self.postfix()                           # at least one factor required
        while self.peek() is not None and self.peek() not in "|)":
            node = ("concat", node, self.postfix())     # left-associative
        return node

    # postfix := atom ('*' | '+' | '?')?    (at most ONE quantifier; stacking is rejected)
    def postfix(self):
        node = self.atom()
        if self.peek() in ("*", "+", "?"):              # None is never in this tuple
            if self.peek() == "*":
                kind = "star"
            elif self.peek() == "+":
                kind = "plus"
            else:
                kind = "opt"                            # the only one left is '?'
            node = (kind, node)
            self.pos += 1
            if self.peek() in ("*", "+", "?"):
                self.fail(f"repeated quantifier '{self.peek()}' (stacking like a**, a+? is not "
                          "allowed; use parentheses, e.g. (a*)*)")
        return node

    # atom := alnum | '.' | '[' items ']' | '(' alt ')'
    def atom(self):
        c = self.peek()
        if c is None:
            self.fail("unexpected end of regex, expected a character, '(' or '['")
        if c in ALNUM or c == ".":
            self.pos += 1
            return ("sym", c)
        if c == "[":
            return self.bracket()
        if c == "(":
            open_pos = self.pos
            self.pos += 1
            node = self.alt()
            if self.peek() != ")":
                if self.peek() is None:
                    self.fail("missing ')' to close the '('", pos=open_pos)
                self.fail(f"unexpected '{self.peek()}', expected ')'")
            self.pos += 1
            return node
        if c in "*+?":
            self.fail(f"'{c}' has nothing to repeat")
        if c == "|":
            self.fail("empty alternative before/after '|'")
        if c == ")":
            self.fail("unexpected ')' (no matching '(' or empty group)")
        self.fail(f"invalid character {c!r}")

    def bracket(self):
        open_pos = self.pos
        self.pos += 1                                   # skip '['
        start = self.pos
        count = 0                                       # items read so far (a char or a whole range)
        while True:
            c = self.peek()
            if c is None:
                self.fail("missing ']' to close the '['", pos=open_pos)
            if c == "]":
                break
            if c not in ALNUM:
                self.fail(f"invalid character {c!r} inside [...] "
                          "(only letters, digits and ranges like a-z are allowed)")
            self.pos += 1
            if self.peek() == "-":                      # a range  c-hi
                if self.pos + 1 < len(self.text):
                    hi = self.text[self.pos + 1]        # the character after the '-'
                else:
                    hi = None                           # the '-' is the last character
                if hi is None or hi not in ALNUM:
                    self.fail(f"range starting with {c!r} needs a letter or digit after '-'",
                              self.pos + 1)
                if _category(c) != _category(hi):       # both ends must be digit/lower/upper alike
                    self.fail(f"range {c}-{hi} mixes categories (digit/lower/upper)", self.pos + 1)  # a-Z, a-5
                if c > hi:                              # safe to compare now: same category
                    self.fail(f"range {c}-{hi} is reversed", self.pos + 1)                           # z-a
                self.pos += 2                           # skip the '-' and the end character
            count += 1                                  # one item done: 'a' or 'a-c' both count as 1
        if count == 0:
            self.fail("empty bracket expression []", open_pos)
        label = self.text[start:self.pos]               # inner text exactly as written
        self.pos += 1                                   # skip ']'
        return ("sym", label)


def parse(regex: str):
    """Validate `regex` and return its AST. Raises RegexError if invalid."""
    if not isinstance(regex, str) or regex == "":
        raise RegexError("empty regular expression")
    p = _Parser(regex)
    node = p.alt()
    if p.peek() is not None:                            # only an unmatched ')' can stop alt()
        message = f"unexpected '{p.peek()}'"
        if p.peek() == ")":
            message += " (no matching '(')"
        p.fail(message)
    return node


# ---------------------------------------------------------------- Thompson construction
class NFA:
    """start/accept state ids plus an ordered list of (src, label, dst) transitions."""

    def __init__(self):
        self.start = None
        self.accept = None
        self.transitions = []          # insertion order matters (it drives JSON order)
        self.n_states = 0

    def new_state(self):
        self.n_states += 1
        return self.n_states - 1

    def add(self, src, label, dst):
        self.transitions.append((src, label, dst))


def build_nfa(ast) -> NFA:
    """Thompson's construction; state/edge creation order follows DESIGN.md section 3."""
    nfa = NFA()

    def build(node):
        """Returns (start, accept) of the fragment for `node`."""
        kind = node[0]
        if kind == "sym":
            s = nfa.new_state()
            f = nfa.new_state()
            nfa.add(s, node[1], f)
            return s, f
        if kind == "concat":
            a_s, a_f = build(node[1])
            b_s, b_f = build(node[2])
            nfa.add(a_f, EPSILON, b_s)                  # no state merging
            return a_s, b_f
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

    nfa.start, nfa.accept = build(ast)
    return nfa


# ---------------------------------------------------------------- JSON
def nfa_to_json(nfa: NFA) -> dict:
    """Rename states S0.. in BFS order from the start and emit the JSON dict.

    {"startingState": "S0", "S0": {"isTerminatingState": false, "a": "S1"}, ...}
    A label with several targets maps to a list (insertion order), else a string.
    """
    out_edges = {}                                      # state -> [(label, dst)] in insertion order
    for src, label, dst in nfa.transitions:
        if src not in out_edges:
            out_edges[src] = []                             # first edge leaving this state
        out_edges[src].append((label, dst))

    names = {nfa.start: "S0"}
    queue = [nfa.start]
    i = 0
    while i < len(queue):                               # plain BFS
        for _label, dst in out_edges.get(queue[i], []):
            if dst not in names:
                names[dst] = f"S{len(names)}"
                queue.append(dst)
        i += 1

    result = {"startingState": "S0"}
    for state in queue:                                 # queue order == S0, S1, S2, ...
        entry = {"isTerminatingState": state == nfa.accept}
        grouped = {}
        for label, dst in out_edges.get(state, []):
            if label not in grouped:
                grouped[label] = []                         # first edge with this label
            grouped[label].append(names[dst])
        for label, targets in grouped.items():
            if len(targets) == 1:
                entry[label] = targets[0]                   # one target: a plain string
            else:
                entry[label] = targets                      # two or more: a list
        result[names[state]] = entry
    return result


def regex_to_nfa_json(regex: str) -> dict:
    """Convenience: parse + build + convert."""
    return nfa_to_json(build_nfa(parse(regex)))
