"""Offline contract tests for the checked-in runs. No model download."""
import json
from pathlib import Path
import tempfile
import unittest

from report import collect, page, read
from story import COLORS, PEOPLE, ROOT, STOP, score

RUN = ROOT / "runs/v1.jsonl"
AUDIT = ROOT / "runs/audit.jsonl"


class DemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = collect(RUN, AUDIT)

    def test_archive(self):
        self.assertEqual(page(self.data), (ROOT / "index.html").read_text())
        self.assertEqual(len(self.data["rows"]), 64)

    def test_prompt_alignment(self):
        for form, pair in self.data["docs"].items():
            a, b = pair.values()
            self.assertEqual([i for i,(x,y) in enumerate(zip(a["prefix"], b["prefix"], strict=True))
                              if x != y], [a["edit"]])
            for color, d in pair.items():
                self.assertEqual(len(d["answers"][color][color]), 1)
                self.assertEqual(d["tokens"][d["edit"]].strip(), color)
                for who in PEOPLE:
                    self.assertEqual(a["queries"][who]["ids"], b["queries"][who]["ids"])
                    self.assertIn(d["story"], d["queries"][who]["prompt"])
                for site in ("predicate", "before", "after"):
                    lo, hi = d["spans"][site]
                    self.assertEqual(hi-lo, 4)
                    self.assertGreater(lo, d["edit"])
                    self.assertNotIn(" Sam", d["tokens"][lo:hi])
                cue = "".join(d["tokens"][slice(*d["spans"]["cue"])]).strip()
                self.assertEqual(cue, "did too" if form == "ellipsis" else "same tile")
                self.assertEqual("".join(d["tokens"]).count(d["story"]), 1)

    def test_generated_ids(self):
        for row in self.data["rows"]:
            d = self.data["docs"][row["form"]][row["new"]]
            first = d["answers"][row["new"]][row["new"].title()][0]
            self.assertEqual(row["output"], [first, 13, STOP])
            self.assertEqual(row["text"], row["new"].title() + ".")

    def test_reported_pattern(self):
        for form, matrix in self.data["maps"].items():
            d = self.data["docs"][form][COLORS[0]]
            after = d["edit"]+1
            self.assertEqual(len(d["prefix"]) - after, 20 if form == "ellipsis" else 22)
            self.assertTrue(all(row[d["edit"]] > 0 for row in matrix))
            self.assertTrue(all(v > 0 for row in matrix[1:] for v in row[after:]))

    def test_no_missing_or_retried_calls(self):
        for file, total in [(RUN, 72), (AUDIT, 12)]:
            events = read(file)
            attempts = [i for i,r in enumerate(events) if r["event"] == "attempt"]
            self.assertEqual(len(attempts), total)
            for index in attempts:
                self.assertIn(events[index+1]["event"], ("prefill","check","readout","color_swap"))
        valid = [r for r in read(RUN) if r["event"] == "readout"]
        self.assertEqual(len(valid), 56)
        self.assertTrue(all(r["correct"] and r["well_formed"] and not r["capped"] for r in valid))

    def test_reject_incomplete_log(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"partial.jsonl"
            p.write_text(json.dumps({"event":"start"})+"\n")
            with self.assertRaises(ValueError):
                read(p)

    def test_scoring(self):
        self.assertTrue(score("  Green.\n", True, "green")["correct"])
        self.assertTrue(score("Yellow", True, "green")["well_formed"])
        for bad in ("Green..", "green tile", "Green!", "", "<think>Green"):
            self.assertFalse(score(bad, True, "green")["well_formed"])
        self.assertFalse(score("green", False, "green")["correct"])


if __name__ == "__main__":
    unittest.main()
