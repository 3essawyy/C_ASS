"""Part 2: NFA (JSON) -> DFA (subset construction) -> minimized DFA (JSON).

Pipeline (as in the lecture):
    1. epsilon-closure and move on the NFA
    2. subset construction            -> nfa_json_to_dfa
    3. partition-refinement minimize  -> minimize_dfa
    nfa_json_to_min_dfa does 2 + 3 in one call.

Only the standard library is used (no `re`).

JSON format: {"S0": {"isTerminatingState": bool, "<label>": "S1" | ["S1", "S2"], ...}, ...}
A label is "ε" (epsilon), "." (any alphanumeric), a single char, or a class of
ranges/chars such as "a-cA-C5".  If the input has a "startingState" key it is
used as the start state (and copied to the output); otherwise "S0" is the start.
"""

from collections import deque

EPSILON = "ε"

# The alphabet universe: the 62 alphanumerics, in canonical order 0-9, A-Z, a-z.
DIGITS = "0123456789"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER = "abcdefghijklmnopqrstuvwxyz"
ORDER = DIGITS + UPPER + LOWER
UNIVERSE = frozenset(ORDER)
_RANK = {}                       # char -> its position in ORDER: '0' -> 0, '9' -> 9, 'A' -> 10, ... 'z' -> 61
for i, c in enumerate(ORDER):    # enumerate gives (0, '0'), (1, '1'), ... (61, 'z')
    _RANK[c] = i                 # canonical sort key for a char


# ---------------------------------------------------------------------------
# Labels <-> sets of characters
# ---------------------------------------------------------------------------

def label_to_chars(label):
    """Return the frozenset of characters a (non-epsilon) label stands for."""
    if label == ".":
        return UNIVERSE
    chars = set()
    i = 0
    while i < len(label):
        # "x-y" is a range when a '-' sits between two characters
        if i + 2 < len(label) and label[i + 1] == "-":
            lo, hi = label[i], label[i + 2]
            for c in ORDER:
                if lo <= c <= hi and _same_category(lo, c) and _same_category(c, hi):
                    chars.add(c)
            i += 3
        else:
            chars.add(label[i])
            i += 1
    return frozenset(chars)


def _category(c):
    if c in DIGITS:
        return 0                                        # digit
    if c in UPPER:
        return 1                                        # uppercase letter
    return 2                                            # lowercase letter


def _same_category(a, b):
    return _category(a) == _category(b)


def chars_to_label(chars):
    """Compact label for a set of chars: runs of >=3 become "x-y", full set is "."."""
    chars = frozenset(chars)
    if chars >= UNIVERSE:
        return "."
    ordered = sorted(chars, key=lambda c: _RANK[c])
    out = []
    i = 0
    while i < len(ordered):
        j = i
        # extend the run while the next char is the next one in ORDER and same category
        while (j + 1 < len(ordered)
               and _RANK[ordered[j + 1]] == _RANK[ordered[j]] + 1
               and _same_category(ordered[j], ordered[j + 1])):
            j += 1
        if j - i + 1 >= 3:
            out.append(ordered[i] + "-" + ordered[j])
        else:
            out.extend(ordered[i:j + 1])
        i = j + 1
    return "".join(out)


# ---------------------------------------------------------------------------
# JSON helpers
# ---------------------------------------------------------------------------

def _targets(value):
    """A transition value is a string or a list of strings."""
    if isinstance(value, str):
        return [value]                                  # one target: wrap it in a list
    else:
        return list(value)                              # several targets: already a list, copy it


def _start_of(fsm):
    if "startingState" in fsm:
        return fsm["startingState"]                     # the JSON names its start state
    return "S0"                                         # otherwise S0, the assignment's convention


def _read_fsm(fsm):
    """Return (start, accepting_set, trans) where trans[state] = [(label, target), ...].

    Entries that are not state dicts (e.g. "startingState") are ignored, as is
    the "isTerminatingState" key inside a state.
    """
    trans, accepting = {}, set()
    for name, body in fsm.items():
        if not isinstance(body, dict):
            continue
        trans[name] = []
        if body.get("isTerminatingState"):
            accepting.add(name)
        for label, value in body.items():
            if label == "isTerminatingState":
                continue
            for t in _targets(value):
                trans[name].append((label, t))
    return _start_of(fsm), accepting, trans


def _split_classes(labels):
    """Partition the chars used by `labels` into disjoint classes.

    Two chars are in the same class when exactly the same labels contain them,
    so each class is entirely inside or entirely outside every label.
    Returns a list of frozensets ordered by their smallest char.
    """
    label_chars = {lab: label_to_chars(lab) for lab in labels}
    by_signature = {}
    for lab, cs in label_chars.items():
        for c in cs:
            by_signature.setdefault(frozenset(
                l for l, s in label_chars.items() if c in s), set()).add(c)
    classes = [frozenset(cs) for cs in by_signature.values()]
    classes.sort(key=lambda cs: min(_RANK[c] for c in cs))
    return classes


def _build_json(start, accepting, delta, classes, with_start_key):
    """Build the output JSON from an abstract DFA.

    delta[state][class_index] = target state.  States are renamed S0..Sn in BFS
    order; per (state, target) all classes are merged into one label; the
    outgoing transitions are ordered by the smallest char of each label.
    """
    def outgoing(state):
        merged = {}
        for ci, tgt in delta.get(state, {}).items():
            merged.setdefault(tgt, set()).update(classes[ci])
        return sorted(merged.items(), key=lambda kv: min(_RANK[c] for c in kv[1]))

    names = {start: "S0"}
    queue = deque([start])
    order = []
    while queue:
        s = queue.popleft()
        order.append(s)
        for tgt, _ in outgoing(s):
            if tgt not in names:
                names[tgt] = "S%d" % len(names)
                queue.append(tgt)

    result = {}
    if with_start_key:
        result["startingState"] = "S0"
    for s in order:
        body = {"isTerminatingState": s in accepting}
        for tgt, chars in outgoing(s):
            body[chars_to_label(chars)] = names[tgt]
        result[names[s]] = body
    return result


# ---------------------------------------------------------------------------
# NFA -> DFA (subset construction)
# ---------------------------------------------------------------------------

def _eps_closure(states, eps):
    """All NFA states reachable from `states` using only epsilon edges."""
    closure = set(states)
    stack = list(states)
    while stack:
        s = stack.pop()
        for t in eps.get(s, ()):
            if t not in closure:
                closure.add(t)
                stack.append(t)
    return frozenset(closure)


def nfa_json_to_dfa(nfa):
    """Subset construction. Returns the (unminimized) DFA in JSON format."""
    start, nfa_accepting, trans = _read_fsm(nfa)

    eps = {s: [t for lab, t in edges if lab == EPSILON] for s, edges in trans.items()}
    labelled = {s: [(lab, t) for lab, t in edges if lab != EPSILON]
                for s, edges in trans.items()}
    classes = _split_classes({lab for e in labelled.values() for lab, _ in e})
    class_label_chars = {}  # cache label -> chars

    def move(T, ci):
        """NFA states reachable from T on any label containing class ci."""
        rep = next(iter(classes[ci]))  # a class is wholly in or out of each label
        out = set()
        for s in T:
            for lab, t in labelled.get(s, ()):
                if lab not in class_label_chars:
                    class_label_chars[lab] = label_to_chars(lab)
                if rep in class_label_chars[lab]:
                    out.add(t)
        return out

    start_set = _eps_closure([start], eps)
    ids = {start_set: 0}
    worklist = deque([start_set])
    delta, accepting = {}, set()
    while worklist:
        T = worklist.popleft()
        i = ids[T]
        if T & nfa_accepting:
            accepting.add(i)
        delta[i] = {}
        for ci in range(len(classes)):
            target = move(T, ci)
            if not target:  # no dead state: missing transition = reject
                continue
            U = _eps_closure(target, eps)
            if U not in ids:
                ids[U] = len(ids)
                worklist.append(U)
            delta[i][ci] = ids[U]
    return _build_json(0, accepting, delta, classes, "startingState" in nfa)


# ---------------------------------------------------------------------------
# DFA minimization (partition refinement)
# ---------------------------------------------------------------------------

def minimize_dfa(dfa_json):
    """Minimize a DFA given in JSON format; returns the minimized DFA JSON."""
    start, accepting, trans = _read_fsm(dfa_json)
    classes = _split_classes({lab for e in trans.values() for lab, _ in e})

    # delta[state][class_index] = target (DFA: at most one target per symbol)
    delta = {s: {} for s in trans}
    for s, edges in trans.items():
        for lab, t in edges:
            cs = label_to_chars(lab)
            for ci, cls in enumerate(classes):
                if cls <= cs:
                    delta[s][ci] = t

    # Keep only states reachable from the start.
    reachable, stack = {start}, [start]
    while stack:
        for t in delta[stack.pop()].values():
            if t not in reachable:
                reachable.add(t)
                stack.append(t)
    states = sorted(reachable)

    # Initial partition: accepting / non-accepting (an empty group is dropped).
    group = {}                                          # state -> its current group number
    for s in states:
        if s in accepting:
            group[s] = 1                                # accepting states start in group 1
        else:
            group[s] = 0                                # all others start in group 0
    count = len(set(group.values()))
    while True:
        # Two states stay together only if, for every symbol, their targets
        # lie in the same group (a missing transition is its own group, -1).
        signature = {}                                  # state -> (own group, target group per class)
        for s in states:
            row = [group[s]]                            # first item: the state's own current group
            for ci in range(len(classes)):
                if ci in delta[s]:
                    row.append(group[delta[s][ci]])     # group of the target on this class
                else:
                    row.append(-1)                      # no transition on this class
            signature[s] = tuple(row)                   # a tuple, so it can be a dict key below
        numbering = {}
        new_group = {s: numbering.setdefault(signature[s], len(numbering)) for s in states}
        if len(numbering) == count:  # stable: no group was split
            group = new_group
            break
        group, count = new_group, len(numbering)

    # Build the minimized DFA: one state per group, using any member's transitions.
    rep = {}
    for s in states:
        rep.setdefault(group[s], s)
    min_delta = {g: {ci: group[t] for ci, t in delta[r].items()}
                 for g, r in rep.items()}
    min_accepting = {group[s] for s in states if s in accepting}
    return _build_json(group[start], min_accepting, min_delta, classes,
                       "startingState" in dfa_json)


def nfa_json_to_min_dfa(nfa):
    """NFA JSON -> minimized DFA JSON."""
    return minimize_dfa(nfa_json_to_dfa(nfa))
