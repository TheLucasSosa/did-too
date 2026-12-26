"""Offline checks for the research index and the two examples it leads with."""
import csv
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT / "research"


def records(name):
    with (RESEARCH / "repair" / name / "attempt-01.pairs.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


class ResearchTests(unittest.TestCase):
    def test_restored_history(self):
        rows = records("p32")
        early = [r for r in rows if r["arm"] == "early"]
        self.assertEqual(len(early), 48)
        self.assertTrue(all(r["actual_a"] == r["actual_b"] for r in early))
        self.assertEqual(sum(r["strict"] == "True" for r in rows if r["arm"] == "reuse"), 29)

    def test_joint_record_controls(self):
        rows = [r for r in records("p33") if r["arm"] == "stale" and r["q"] == "id_first"]
        self.assertEqual(len(rows), 24)
        self.assertTrue(all(r["same_prefix"] == "True" for r in rows))
        self.assertEqual(sorted(r["key"] for r in rows if r["strict"] == "True"), ["tour-0", "tour-0"])
        summary = json.loads((RESEARCH / "repair/p33/attempt-01.summary.json").read_text())
        self.assertEqual(summary["decision"], "inconclusive")
        failure, = summary["failures"]
        self.assertEqual((failure["arm"], failure["q"], failure["counts"]["malformed"]),
                         ("dense", "city_first", 4))

    def test_relative_links(self):
        for source in [ROOT / "README.md", *RESEARCH.rglob("*.md")]:
            for target in re.findall(r"\]\(([^)]+)\)", source.read_text()):
                if "://" in target:
                    continue
                link, _, anchor = target.partition("#")
                page = source.parent / link if link else source
                with self.subTest(page=source.name, link=target):
                    self.assertTrue(page.is_file())
                    if anchor:
                        titles = re.findall(r"^#+ (.+)$", page.read_text(), re.MULTILINE)
                        headings = {re.sub(r"[^\w -]", "", t).lower().replace(" ", "-") for t in titles}
                        self.assertIn(anchor, headings)

    def test_cost_report(self):
        report = subprocess.check_output([sys.executable, RESEARCH / "costs.py"], text=True)
        self.assertEqual(report, (RESEARCH / "COSTS.md").read_text())

    def test_paired_request_results(self):
        cases = {}
        for row in records("p28"):
            key = row["key"], row["current"]
            cases.setdefault(key, {})[row["arm"]] = row
        self.assertEqual(len(cases), 48)
        self.assertEqual(sum(int(c["reuse"]["strict"]) for c in cases.values()), 38)
        savings = []
        for case in cases.values():
            for arm in ("both", "dense"):
                self.assertEqual(case[arm]["real"], "1")
                self.assertEqual(case[arm]["controls"], "1")
            savings.append(float(case["dense"]["end_ms"]) - float(case["both"]["end_ms"]))
        self.assertEqual(sum(s > 0 for s in savings), 46)
        self.assertEqual(round(median(savings)), 37)

    def test_identifier_overlap(self):
        rows = records("p31")
        for cell, count in {"SS": 38, "DS": 12, "SD": 0, "DD": 0}.items():
            stale = [r for r in rows if r["cell"] == cell and r["arm"] == "reuse"]
            self.assertEqual(len(stale), 48)
            self.assertEqual(sum(int(r["strict"]) for r in stale), count)
