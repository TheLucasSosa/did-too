"""Print per-protocol timing tables from saved events, without model dependencies."""
from collections import defaultdict
import json
from statistics import median

from workspace import TOPICS, PILOTS, ROOT


def metrics(trace):
    events = defaultdict(list)
    for line in trace.read_text().splitlines():
        row = json.loads(line)
        events[row["event"]].append(row)
    end, = events["complete"]
    checks = events["check"] + events["negative"]
    reads = events["read"] or events["answer"]
    prefills = events["prefill"]
    copies = "copy" if events["copy"] else "fork"
    prefill_tokens = sum(r["n"] if "n" in r else len(r["ids"]) for r in prefills)
    emitted = reads + checks
    calls = sum(r["calls"] for r in emitted)
    assert calls == sum(len(r["output"]) for r in emitted)
    other_ids = [b - a for r in reads for a, b in zip(r["token_ms"], r["token_ms"][1:])]

    def seconds(name, field="ms"):
        return sum(e[field] for e in events[name]) / 1000

    data = {
        "Trace (s)": end["wall_ms"]/1000,
        "Peak MLX (GB)": end["peak"]/1e9,
        "Input and model checks (s)": seconds("verified"),
        "Backend and loading (s)": seconds("backend") + seconds("load"),
        "Prefills": len(prefills),
        "Prefill tokens": prefill_tokens,
        "Prefill (s)": seconds("prefill"),
        "Cache copies": len(events[copies]),
        "Cache copies including checks (s)": seconds(copies),
        "Readouts excluding sanity checks": len(reads),
        "Readout input tokens": sum(r["input_count"] for r in reads),
        "Readout output tokens": sum(r["calls"] for r in reads),
        "Readout time (s)": sum(r["completion_ms"] for r in reads)/1000,
        "Median first token (ms)": median(e["first_ms"] for e in reads),
        "Median subsequent token (ms)": median(other_ids) if other_ids else "—",
        "Median completion (ms)": median(e["completion_ms"] for e in reads),
        "Capped answers": sum(not r["stopped"] for r in reads),
        "Malformed answers": sum(not r.get("well_formed",True) for r in reads),
        "Sanity checks (s)": seconds("check","completion_ms") + seconds("negative","completion_ms"),
        "First check, included (s)": checks[0]["completion_ms"]/1000,
        "Decode checks (s)": sum(r["decode_check_ms"] for r in emitted)/1000,
        "Scoring (s)": sum(r.get("score_ms", 0) for r in reads)/1000,
        "Trace logging (s)": end["io_ms"]/1000,
        "Total input tokens": sum(e["input_count"] for e in emitted) + prefill_tokens,
        "Total output tokens": calls,
        "Total model calls": len(prefills) + calls,
    }
    if events["answer"]:
        data["Row selection (ms)"] = seconds("answer", "select_ms") * 1000
        data["Mask checks (s)"] = seconds("mask")
    if "parse_ms" in reads[0]:
        del data["Scoring (s)"]
        data["Malformed answers"] = sum(r["stopped"] and r["label"] is None and r["city"] is None for r in reads)
        data["Parsing (ms)"] = seconds("answer","parse_ms") * 1000
        data["Software lookup (ms)"] = seconds("answer","lookup_ms") * 1000
        data["Reusing old spans (s)"] = seconds("reuse")
        data["Request checks (s)"] = seconds("answer","validation_ms")
    if events["select"]:
        data["Row selection (ms)"] = seconds("select") * 1000
        data["Reusing old spans (s)"] = seconds("reuse")
    if events["request"]:
        for field, label in (("first_ms","first token"), ("end_ms","stop or cap"), ("checked_ms","verification")):
            data[f"Median request through {label} (ms)"] = median(r[field] for r in events["request"])
    return {k: f"{v:.3f}" if isinstance(v,float) else str(v) for k,v in data.items()}


def report():
    yield "# Inference costs on the Apple M4\n"
    yield ("Each column covers one complete trace. The total includes setup, checks, synchronization, logging "
           "and 12 sanity readouts. Component timings can overlap. Each prefill costs a call. The last "
           "prompt call also produces the first output token. Each later token, including stop, costs another call. "
           "Capped and malformed counts can overlap. The [log](EXPERIMENTS.md) includes failed attempts and offline overhead.\n")
    yield ("For P28–P31, the basic readout timings start at the final prompt call. Request timings include "
           "the revision and cache operations across all questions and repeats. For the chosen-color question "
           "alone, use the [P28 paired requests](repair/p28/attempt-01.pairs.csv).\n")
    yield ("P32 includes three extra identity and reverse-order checks. P32 and P33 readout times begin at "
           "the final prompt call. See [P33](repair/p33/README.md) for request timings including row selection, "
           "copying, parsing and any software lookup. Its scoring runs offline.\n")
    for topic, numbers in TOPICS.items():
        yield f"## {topic.title()}\n"
        paths = [p for name, p in sorted(PILOTS.items()) if int(name[1:3]) in numbers]
        for i in range(0,len(paths),4):
            batch = paths[i:i+4]
            summaries = [next(p.glob("attempt-*.summary.json")) for p in batch]
            cols = [metrics(p.with_name(p.name.replace(".summary.json",".jsonl"))) for p in summaries]
            yield "| Measurement | " + " | ".join(f"[{p.parent.name.upper()}]({p.relative_to(ROOT)})" for p in summaries) + " |"
            yield "|---|" + "---:|"*len(batch)
            for k in dict.fromkeys(k for col in cols for k in col):
                yield "| "+k+" | "+" | ".join(col.get(k,"—") for col in cols)+" |"
            yield ""


if __name__ == "__main__":
    print("\n".join(report()).rstrip())
