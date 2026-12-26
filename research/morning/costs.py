"""Convert trace totals to a compact table. Includes checks and every recorded fork and read."""
import json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
def fmt(c):
    totals=c["ms"]
    a,b=c["read"],c["check"]
    calls=a["calls"]+b["calls"]
    ids=a["outputs"]+b["outputs"]
    assert calls==ids
    fields={
        "Trace (s)":c["end"]["wall_ms"]/1000,
        "Peak MLX (GB)":c["end"]["peak"]/1e9,
        "Verification (s)":totals["verified"]/1000,
        "Backend and loading (s)":(totals["backend"]+totals["load"])/1000,
        "Prefills":c["counts"]["prefill"],
        "Prefill IDs":c["prefill_ids"],
        "Prefill (s)":totals["prefill"]/1000,
        "Forks":c["counts"]["fork"],
        "Forks including checks (s)":totals["fork"]/1000,
        "Other timed checks (s)":sum(v for k,v in totals.items() if k not in ("verified","backend","load","prefill","fork"))/1000,
        "Readouts excluding sanity checks":c["counts"]["read"],
        "Readout question IDs":a["input_count"],
        "Readout output IDs and calls":a["calls"],
        "Readout time (s)":a["completion_ms"]/1000,
        "Median time to first ID (ms)":a["median_first"],
        "Median completion (ms)":a["median_completion"],
        "Capped / malformed":str(a["caps"])+" / "+str(a["malformed"]),
        "Sanity checks (s)":b["completion_ms"]/1000,
        "First check, included (s)":c["warmup_ms"]/1000,
        "Decode checks (s)":(a["decode_check_ms"]+b["decode_check_ms"])/1000,
        "Scoring (s)":c["score_ms"]/1000,
        "Trace logging (s)":c["end"]["io_ms"]/1000,
        "All input IDs":c["prefill_ids"]+a["input_count"]+b["input_count"],
        "All output IDs":ids,
        "All model calls":calls+c["counts"]["prefill"],
    }
    return {k:f"{v:.3f}" if isinstance(v,float) else str(v) for k,v in fields.items()}
if __name__=="__main__":
    files=sorted(root.glob("p*/attempt-*.summary.json"))
    checks=[json.loads(f.read_text())["costs"] for f in files]
    assert all(c["check"]["calls"]==30 and c["counts"]["check"]==12 for c in checks)
    columns=[fmt(c) for c in checks]
    print("# Morning costs on the local M4\n")
    print("Within each run the trace includes CPU overhead, checks and synchronized MLX work. Component timings describe parts of that trace. Each of the 12 extra sanity readouts per run contributes to total costs. Together these use 30 calls and 30 output IDs in each run. Each other readout starts with the question in one forward pass. Every subsequent token needs another call. Prefills are additional calls. Replacing cache positions also takes time. The conditions test behavior, so these timings cannot establish a speedup.\n")
    print("| Measurement | "+" | ".join(f.parent.name.upper() for f in files)+" |")
    print("|---|"+"---:|"*len(files))
    for k in columns[0]:
        print("| "+k+" | "+" | ".join(c[k] for c in columns)+" |")
    print("\nThe [experiment log](../EXPERIMENTS.md) adds process wall time, CPU preflights and post-run analyses. See the individual trace files for raw per-token timings and all failed answers.")
