import itertools
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from part1_thompson import RegexError, parse, regex_to_nfa_json  # noqa: E402

INVALID = ["", "[A-Za-z", "a)", "(a", "()", "[]", "a||b", "|a", "a|", "*a", "(|a)",
           "(*a)", "a-b", "[z-a]", "[a-]", "[-a]", "[a-Z]", "a b", "a$"]
VALID = ["[A-Za-z]+[0-9]*", "a|b|c", "((ABC)|(abc))", "[a-cA-C5]", "a.c", "a?", "A*", "A+",
         "(a|b)*abb", "a**", "(1|0)*1"]


def states(j):
    return [k for k in j if k != "startingState"]


# ---- NFA simulator working on the JSON only
def closure(j, S):
    stack, seen = list(S), set(S)
    while stack:
        t = j[stack.pop()].get("ε", [])
        for d in ([t] if isinstance(t, str) else t):
            if d not in seen:
                seen.add(d)
                stack.append(d)
    return seen


def label_matches(label, ch):
    if label == ".":
        return ch.isalnum() and ch.isascii()
    if len(label) == 1:
        return label == ch
    i = 0
    while i < len(label):
        if i + 2 < len(label) and label[i + 1] == "-":
            if label[i] <= ch <= label[i + 2]:
                return True
            i += 3
        else:
            if label[i] == ch:
                return True
            i += 1
    return False


def accepts(j, s):
    cur = closure(j, {j["startingState"]})
    for ch in s:
        nxt = set()
        for st in cur:
            for label, t in j[st].items():
                if label in ("isTerminatingState", "ε"):
                    continue
                if label_matches(label, ch):
                    nxt.update([t] if isinstance(t, str) else t)
        cur = closure(j, nxt)
    return any(j[st]["isTerminatingState"] for st in cur)


class TestPart1(unittest.TestCase):
    def test_invalid(self):
        for r in INVALID:
            with self.subTest(regex=r):
                with self.assertRaises(RegexError):
                    parse(r)

    def test_valid(self):
        for r in VALID:
            with self.subTest(regex=r):
                parse(r)
                regex_to_nfa_json(r)

    def test_a(self):
        j = regex_to_nfa_json("a")
        self.assertEqual(len(states(j)), 2)
        self.assertEqual(j["S0"], {"isTerminatingState": False, "a": "S1"})
        self.assertEqual(j["S1"], {"isTerminatingState": True})

    def test_ab(self):
        j = regex_to_nfa_json("ab")
        self.assertEqual(len(states(j)), 4)
        self.assertEqual(j["S0"], {"isTerminatingState": False, "a": "S1"})
        self.assertEqual(j["S1"], {"isTerminatingState": False, "ε": "S2"})
        self.assertEqual(j["S2"], {"isTerminatingState": False, "b": "S3"})
        self.assertTrue(j["S3"]["isTerminatingState"])

    def test_union(self):
        j = regex_to_nfa_json("a|b")
        self.assertEqual(len(states(j)), 6)
        self.assertEqual(len(j["S0"]["ε"]), 2)
        self.assertEqual(j["S0"]["ε"], ["S1", "S2"])
        self.assertEqual(sum(v["isTerminatingState"] for k, v in j.items() if k != "startingState"), 1)

    def test_star(self):
        j = regex_to_nfa_json("a*")
        self.assertEqual(len(states(j)), 4)
        # s->A.start is added before s->f; BFS names A.start S1, f S2, A.accept S3
        self.assertEqual(j["S0"]["ε"], ["S1", "S2"])
        self.assertEqual(j["S1"], {"isTerminatingState": False, "a": "S3"})
        self.assertEqual(j["S3"]["ε"], ["S1", "S2"])   # loop first, then exit
        self.assertTrue(j["S2"]["isTerminatingState"])

    def test_plus(self):
        j = regex_to_nfa_json("a+")
        self.assertEqual(len(states(j)), 4)
        self.assertEqual(j["S0"]["ε"], "S1")           # single edge: no skip to accept
        self.assertEqual(j["S2"]["ε"], ["S1", "S3"])   # loop back + exit

    def test_opt(self):
        j = regex_to_nfa_json("a?")
        self.assertEqual(j["S0"]["ε"], ["S1", "S2"])    # enter, then skip
        self.assertEqual(j["S3"]["ε"], "S2")            # A.accept -> f only, no loop
        self.assertEqual(j["S1"], {"isTerminatingState": False, "a": "S3"})

    def test_labels(self):
        j = regex_to_nfa_json("[a-cA-C5].")
        labels = {k for v in j.values() if isinstance(v, dict) for k in v}
        self.assertIn("a-cA-C5", labels)
        self.assertIn(".", labels)

    def test_against_python_re(self):
        cases = ["a", "ab", "a|b", "a*", "a+", "a?", "(a|b)*abb", "a**", "(1|0)*1", "a.c",
                 "[a-c]+1*", "((ab)|(ba))", "[a-b1]?a", "(a|b)+.", "a|b|c", "(a*b)*", "A*"]
        for r in cases:
            # Python rejects stacked quantifiers, so a** is written (?:a*)*
            py = "(?:a*)*" if r == "a**" else r.replace(".", "[A-Za-z0-9]")
            pyre = re.compile(py)
            j = regex_to_nfa_json(r)
            for n in range(6):
                for tup in itertools.product("abc1A", repeat=n):
                    s = "".join(tup)
                    with self.subTest(regex=r, s=s):
                        self.assertEqual(accepts(j, s), pyre.fullmatch(s) is not None)


if __name__ == "__main__":
    unittest.main()
