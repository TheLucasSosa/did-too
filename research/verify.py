"""Verify all saved research results offline. This command never runs inference."""
import argparse
from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import subprocess
import sys

from workspace import PILOTS, ROOT, archived_path, scorer, workspace

FAILURES = {"p01": "TypeError", "p18": "AttributeError"}
# These development summaries omit the trace digest. Pin the original run files here.
DEVELOPMENT = {
    "p32": "6133b8ea0356cef388aa2a9e9ad7649d7f7c8852e12d0d5f16bcfd1b6f9f27f2",
    "p33": "ba130c0c015b1e5e78e816ead52da9faa87e7a9324ae7195f12acb1e22a4399a",
}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def check_trace(root, path, failed, snapshot):
    events = list(map(json.loads, path.read_text().splitlines()))
    start, end = events[0], events[-1]
    assert start["event"] == "start" and start["snapshot"] == snapshot, path
    name = path.parent.name
    split = "development" if name in DEVELOPMENT else "exploratory"
    assert start["split"] == split and start["seed"] == 251226
    assert (start["cap"], start["stop"], start["mode"]) == (16 if name == "p33" else 8, 151645, "greedy")
    for relative, expected in start["hashes"].items():
        source = root / relative
        assert source.resolve().is_relative_to(root.resolve()), relative
        if failed and source == path.parent / "run.py":
            source = path.parent / "run-attempt-01.py"
        assert digest(source) == expected, source
    summary = path.with_suffix(".summary.json")
    if failed:
        assert end["event"] == "error" and end["type"] == FAILURES[path.parent.name]
        assert not summary.exists()
        return
    data = json.loads(summary.read_text())
    assert end["event"] == "complete"
    assert path.with_suffix(".pairs.csv").stat().st_size > 0
    counts = Counter(e["event"] for e in events)
    if name in DEVELOPMENT:
        assert digest(path) == DEVELOPMENT[name], path
        assert counts == Counter(data["counts" if name == "p32" else "events"]), path
        assert counts["answer"] == (2880 if name == "p32" else 1008)
        assert counts["negative"] == (3 if name == "p32" else 0)
    else:
        assert digest(path) == (data.get("trace_sha256") or data.get("run_sha256") or data.get("sha256")), path
        assert data["costs"]["end"] == end and counts == Counter(data["costs"]["counts"]), path
    assert counts["check"] == 12
    assert counts["attempt"] == sum(counts[k] for k in ("read", "answer", "check", "negative", "prefill"))
    joined = []
    for event in events:
        if event["event"] not in ("read", "answer", "check", "negative"):
            continue
        ids = event["output"]
        assert 0 < len(ids) == event["calls"] == len(event["token_ms"]) <= start["cap"]
        assert event["stopped"] == (ids[-1] == start["stop"])
        assert start["stop"] not in ids[:-1] and (event["stopped"] or len(ids) == start["cap"])
        # P01 measured single-call vs split prefill separately from true no-ops.
        if path.parent.name == "p01" and event.get("condition") == "joined":
            joined.append(event)
        elif event["event"] == "check" or "ids_identical" in event:
            assert event["ids_identical"] and event["max_logit_error"] == 0, path
    if path.parent.name == "p01":
        assert data["control"]["joined"] == {
            "n": len(joined),
            "changed_ids": sum(not e["ids_identical"] for e in joined),
            "maxerr": max(e["max_logit_error"] for e in joined),
        }


def run(root, *args):
    return subprocess.check_output([sys.executable, *args], cwd=root)


def decode(root, name, path):
    """Rescore from a copy and run the independent checks for this protocol."""
    folder = path.parent
    group = folder.parent
    copy = folder / "recount.jsonl"
    shutil.copyfile(path, copy)
    run(root, scorer(folder), copy.name)
    for extension in (".pairs.csv", ".summary.json"):
        actual = copy.with_suffix(extension).read_bytes()
        expected = path.with_suffix(extension).read_bytes()
        if extension == ".summary.json":
            actual, expected = json.loads(actual), json.loads(expected)
        assert actual == expected, (name, extension)
    if name in DEVELOPMENT:
        run(root, folder / "audit.py", path.name)
    elif name <= "p02":
        run(root, group / "audit.py", path)
        run(root, group / "paired_report.py", path)
    elif name <= "p06":
        if name == "p03":
            (folder / "results.html").rename(folder / "saved.html")
        run(root, folder / "report.py", path.name)
    elif name in ("p08", "p09"):
        run(root, group / "verify.py", path.relative_to(group))
        if name == "p09":
            assert json.loads(run(root, folder / "first.py")) == json.loads((folder / "first.json").read_text())
    elif name in ("p14", "p14dev"):
        run(root, group / "verify_tags.py", name)
    else:
        run(root, folder / "verify.py", path.name)


def verify(tokenizer=None):
    if not __debug__:
        raise RuntimeError("Enable Python assertions to verify the records")
    snapshot = json.loads((ROOT.parent / "snapshot.json").read_text())
    with workspace(tokenizer) as root:
        for name in sorted(PILOTS):
            folder = root / archived_path(name)
            attempts = sorted(folder.glob("attempt-*.jsonl"))
            expected = 2 if name in FAILURES else 1
            assert [p.stem for p in attempts] == [f"attempt-{i:02d}" for i in range(1, expected+1)], name
            for path in attempts:
                check_trace(root, path, path != attempts[-1], snapshot)
            if tokenizer:
                decode(root, name, attempts[-1])
            print(f"{name.upper()} verified", flush=True)
        first = archived_path("p01").parent
        result = json.loads(run(root, first / "verify.py"))
        assert result == json.loads((ROOT / "reference/audit-p01-p06.json").read_text())
        for script in ("retrieval/compare_order.py", "retrieval/p11/order_audit.py"):
            source = ROOT / script
            assert json.loads(run(root, source)) == json.loads(source.with_suffix(".json").read_text())
    print(f"Verified {len(PILOTS)} completed records including P14 development and {len(FAILURES)} earlier failures.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokenizer", type=Path, help="Also decode answers with the pinned local tokenizer")
    verify(parser.parse_args().tokenizer)
