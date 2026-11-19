"""End-to-end: regex -> NFA JSON -> min DFA JSON, checked against Python's re (tests only)."""
import itertools
import json
import os
import random
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from part1_thompson import regex_to_nfa_json  # noqa: E402
from part2_dfa import label_to_chars, nfa_json_to_dfa, nfa_json_to_min_dfa  # noqa: E402
from pipeline import run  # noqa: E402

ALPHABET = "ab0Z"


def dfa_accepts(dfa, s):
    state = dfa.get("startingState", "S0")
    for ch in s:
        nxt = None
        for label, target in dfa[state].items():
            if label != "isTerminatingState" and ch in label_to_chars(label):
                assert nxt is None, "DFA is not deterministic"
                nxt = target
        if nxt is None:
            return False
        state = nxt
    return dfa[state]["isTerminatingState"]


def to_python(rx):
    out = rx.replace(".", "[A-Za-z0-9]")
    return out


def random_regex(rng, depth=0):
    if depth > 3 or rng.random() < 0.3:
        return rng.choice(["a", "b", "0", "Z", ".", "[ab]", "[a-z]", "[0-9a]", "[A-Z0]"])
    kind = rng.choice(["cat", "alt", "star", "plus", "opt", "group"])
    if kind == "cat":
        return random_regex(rng, depth + 1) + random_regex(rng, depth + 1)
    if kind == "alt":
        return random_regex(rng, depth + 1) + "|" + random_regex(rng, depth + 1)
    if kind == "group":
        return "(" + random_regex(rng, depth + 1) + ")"
    sub = random_regex(rng, depth + 1)
    if len(sub) > 1 and not (sub.startswith("[") and sub.endswith("]") and sub.count("[") == 1):
        sub = "(" + sub + ")"
    return sub + {"star": "*", "plus": "+", "opt": "?"}[kind]


class EndToEnd(unittest.TestCase):
    def check(self, rx, maxlen=4):
        nfa = regex_to_nfa_json(rx)
        dfa = nfa_json_to_dfa(nfa)
        mdfa = nfa_json_to_min_dfa(json.loads(json.dumps(nfa)))
        self.assertLessEqual(len(mdfa) - 1, len(dfa) - 1)
        py = re.compile(to_python(rx))
        for n in range(maxlen + 1):
            for t in itertools.product(ALPHABET, repeat=n):
                s = "".join(t)
                want = py.fullmatch(s) is not None
                self.assertEqual(dfa_accepts(mdfa, s), want, f"{rx!r} on {s!r}")

    def test_assignment_examples(self):
        for rx in ["[A-Za-z]+[0-9]*", "a|b|c", "((ABC)|(abc))", "[a-cA-C5]", "a.c",
                   "a?", "A*", "A+", "(a|b)*abb", "(1|0)*1", "[a-z]+a", ".*a.", "(a|ab)(c|bcd)"]:
            with self.subTest(rx=rx):
                self.check(rx)

    def test_random_regexes(self):
        rng = random.Random(403)
        for _ in range(300):
            rx = random_regex(rng)
            with self.subTest(rx=rx):
                self.check(rx)

    def test_known_minimal_sizes(self):
        sizes = {"(a|b)*abb": 4, "[A-Za-z]+[0-9]*": 3, "(1|0)*1": 2, "a*": 1, "a+": 2}
        for rx, n in sizes.items():
            with self.subTest(rx=rx):
                self.assertEqual(len(nfa_json_to_min_dfa(regex_to_nfa_json(rx))) - 1, n)

    def test_pipeline_writes_four_files(self):
        with tempfile.TemporaryDirectory() as d:
            res = run("[A-Za-z]+[0-9]*", d)
            for key in ("nfa_json", "nfa_png", "dfa_json", "dfa_png"):
                self.assertTrue(os.path.isfile(res[key]), key)
            self.assertEqual(sorted(os.listdir(d)), ["min_dfa.json", "min_dfa.png", "nfa.json", "nfa.png"])


if __name__ == "__main__":
    unittest.main()
