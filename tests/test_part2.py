import itertools
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from part2_dfa import (EPSILON, UNIVERSE, chars_to_label, label_to_chars,  # noqa: E402
                       minimize_dfa, nfa_json_to_dfa, nfa_json_to_min_dfa)
from visualize import render_fsm  # noqa: E402

SCRATCH = "/tmp/claude-0/-home-user-C-ASS/eaf96749-a2d2-5884-b26c-9422283b550e/scratchpad"

# (1|0)*1 as in the lecture: states A..J
LECTURE_NFA = {
    "A": {"isTerminatingState": False, "ε": ["B", "H"]},
    "B": {"isTerminatingState": False, "ε": ["C", "D"]},
    "C": {"isTerminatingState": False, "1": "E"},
    "D": {"isTerminatingState": False, "0": "F"},
    "E": {"isTerminatingState": False, "ε": "G"},
    "F": {"isTerminatingState": False, "ε": "G"},
    "G": {"isTerminatingState": False, "ε": ["B", "H"]},
    "H": {"isTerminatingState": False, "ε": "I"},
    "I": {"isTerminatingState": False, "1": "J"},
    "J": {"isTerminatingState": True},
}
# rename to S0.. with S0 = A (the format requires S0 as start)
_names = {c: "S%d" % i for i, c in enumerate("ABCDEFGHIJ")}


def _rename(nfa):
    out = {}
    for s, body in nfa.items():
        nb = {}
        for k, v in body.items():
            if k == "isTerminatingState":
                nb[k] = v
            else:
                nb[k] = _names[v] if isinstance(v, str) else [_names[x] for x in v]
        out[_names[s]] = nb
    return out


LECTURE_NFA = _rename(LECTURE_NFA)

OVERLAP_NFA = {
    "S0": {"isTerminatingState": False, "a-z": "S1", "a": "S2"},
    "S1": {"isTerminatingState": False},
    "S2": {"isTerminatingState": True},
}

# (a|b)*abb
ABB_NFA = {
    "S0": {"isTerminatingState": False, "a-b": "S0", "a": "S1"},
    "S1": {"isTerminatingState": False, "b": "S2"},
    "S2": {"isTerminatingState": False, "b": "S3"},
    "S3": {"isTerminatingState": True},
}

# a+b*
APLUSBSTAR_NFA = {
    "S0": {"isTerminatingState": False, "a": "S1"},
    "S1": {"isTerminatingState": True, "a": "S1", "ε": "S2"},
    "S2": {"isTerminatingState": True, "b": "S2"},
}


# a+
APLUS_NFA = {
    "S0": {"isTerminatingState": False, "a": "S1"},
    "S1": {"isTerminatingState": True, "ε": "S0"},
}


def nfa_accepts(nfa, word):
    def closure(ss):
        seen, stack = set(ss), list(ss)
        while stack:
            s = stack.pop()
            v = nfa[s].get(EPSILON, [])
            for t in ([v] if isinstance(v, str) else v):
                if t not in seen:
                    seen.add(t)
                    stack.append(t)
        return seen
    cur = closure({"S0"})
    for ch in word:
        nxt = set()
        for s in cur:
            for lab, v in nfa[s].items():
                if lab in ("isTerminatingState", EPSILON):
                    continue
                if ch in label_to_chars(lab):
                    nxt.update([v] if isinstance(v, str) else v)
        cur = closure(nxt)
    return any(nfa[s]["isTerminatingState"] for s in cur)


def dfa_accepts(dfa, word):
    s = "S0"
    for ch in word:
        for lab, v in dfa[s].items():
            if lab != "isTerminatingState" and ch in label_to_chars(lab):
                s = v
                break
        else:
            return False
    return dfa[s]["isTerminatingState"]


def count_states(fsm):
    return sum(1 for v in fsm.values() if isinstance(v, dict))


class LabelTests(unittest.TestCase):
    def test_round_trips(self):
        for label in ["A-Za-z", "0-9", ".", "ab"]:
            self.assertEqual(chars_to_label(label_to_chars(label)), label)
        self.assertEqual(label_to_chars("a-cA-C5"), frozenset("abcABC5"))
        self.assertEqual(chars_to_label(label_to_chars("a-cA-C5")), "5A-Ca-c")
        self.assertEqual(label_to_chars("."), UNIVERSE)
        self.assertEqual(chars_to_label(UNIVERSE), ".")
        self.assertEqual(chars_to_label(label_to_chars("ab5")), "5ab")
        self.assertEqual(chars_to_label(label_to_chars("abc")), "a-c")

    def test_no_run_across_categories(self):
        self.assertEqual(chars_to_label(frozenset("89AB")), "89AB")
        self.assertEqual(chars_to_label(frozenset("YZab")), "YZab")


class DfaTests(unittest.TestCase):
    def test_lecture_example(self):
        dfa = nfa_json_to_dfa(LECTURE_NFA)
        self.assertEqual(count_states(dfa), 3)
        mdfa = nfa_json_to_min_dfa(LECTURE_NFA)
        self.assertEqual(count_states(mdfa), 2)
        self.assertFalse(mdfa["S0"]["isTerminatingState"])
        self.assertTrue(mdfa["S1"]["isTerminatingState"])
        self.assertEqual(mdfa["S0"]["0"], "S0")
        self.assertEqual(mdfa["S0"]["1"], "S1")
        self.assertEqual(mdfa["S1"]["0"], "S0")
        self.assertEqual(mdfa["S1"]["1"], "S1")

    def test_overlap(self):
        for dfa in (nfa_json_to_dfa(OVERLAP_NFA), nfa_json_to_min_dfa(OVERLAP_NFA)):
            self.assertTrue(dfa_accepts(dfa, "a"))
            self.assertFalse(dfa_accepts(dfa, "b"))
            self.assertFalse(dfa_accepts(dfa, ""))
            self.assertFalse(dfa_accepts(dfa, "aa"))

    def test_minimal_sizes(self):
        self.assertEqual(count_states(nfa_json_to_min_dfa(ABB_NFA)), 4)
        # a+b* needs 3 states without a dead state: start, "a seen", "b seen"
        self.assertEqual(count_states(nfa_json_to_min_dfa(APLUSBSTAR_NFA)), 3)
        # a+ needs 2
        self.assertEqual(count_states(nfa_json_to_min_dfa(APLUS_NFA)), 2)

    def test_minimize_is_idempotent(self):
        m = nfa_json_to_min_dfa(ABB_NFA)
        self.assertEqual(minimize_dfa(m), m)

    def test_values_are_strings_and_bfs_names(self):
        m = nfa_json_to_min_dfa(ABB_NFA)
        self.assertEqual(list(m)[0], "S0")
        for body in m.values():
            for k, v in body.items():
                if k != "isTerminatingState":
                    self.assertIsInstance(v, str)

    def test_language_equivalence(self):
        for nfa in (LECTURE_NFA, OVERLAP_NFA, ABB_NFA, APLUSBSTAR_NFA):
            dfa = nfa_json_to_dfa(nfa)
            mdfa = nfa_json_to_min_dfa(nfa)
            for n in range(6):
                for w in itertools.product("01ab", repeat=n):
                    w = "".join(w)
                    exp = nfa_accepts(nfa, w)
                    self.assertEqual(dfa_accepts(dfa, w), exp, w)
                    self.assertEqual(dfa_accepts(mdfa, w), exp, w)


class RenderTests(unittest.TestCase):
    def test_render_smoke(self):
        with tempfile.TemporaryDirectory() as d:
            p1 = render_fsm(LECTURE_NFA, os.path.join(d, "nfa"), title="NFA")
            p2 = render_fsm(nfa_json_to_min_dfa(LECTURE_NFA), os.path.join(d, "dfa"))
            for p in (p1, p2):
                self.assertTrue(p.endswith(".png"))
                self.assertTrue(os.path.getsize(p) > 0)
            self.assertEqual(sorted(os.listdir(d)), ["dfa.png", "nfa.png"])

    def test_render_scratch(self):
        os.makedirs(SCRATCH, exist_ok=True)
        render_fsm(LECTURE_NFA, os.path.join(SCRATCH, "lecture_nfa"), title="(1|0)*1 NFA")
        render_fsm(nfa_json_to_min_dfa(LECTURE_NFA), os.path.join(SCRATCH, "lecture_mindfa"),
                   title="(1|0)*1 min DFA")


if __name__ == "__main__":
    unittest.main()
