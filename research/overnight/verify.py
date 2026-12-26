"""Verify frozen inputs, generated file digests and counters for the six initial pilots."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import json

ROOT=Path(__file__).resolve().parent
def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def verify(folder):
    verified=[]
    for p in sorted(folder.glob("attempt-*.summary.json")):
        trace=folder/(p.name.split(".")[0]+".jsonl")
        s=json.loads(p.read_text())
        assert digest(trace)==s.get("run_sha256",s.get("sha256"))
        events=[json.loads(line) for line in trace.read_text().splitlines()]
        assert events[0]["event"]=="start" and events[-1]["event"]=="complete"
        for name,expected in events[0]["hashes"].items():
            assert digest(ROOT.parent/name)==expected,name
        c=Counter(e["event"] for e in events)
        assert c==s["costs"]["counts"] and c["attempt"]==c["check"]+c["read"]+c["prefill"]
        assert c["check"]==12
        assert all(e["ids_identical"] and e["max_logit_error"]==0 for e in events if e["event"]=="check")
        records=[e for e in events if e["event"]=="read"]
        assert all(len(e["output"])==e["calls"]==len(e["token_ms"]) for e in records)
        verified.append(dict(file=str(trace.relative_to(ROOT)),reads=len(records),
                  caps=sum(not r["stopped"] for r in records),malformed=sum(not r["well_formed"] for r in records),
                  calls=sum(r["calls"] for r in records),prefills=c["prefill"],checks=c["check"],
                  sanity_calls=sum(e["calls"] for e in events if e["event"]=="check"),
                  wall_ms=events[-1]["wall_ms"],digest=digest(trace)))
    assert len(verified)==1
    return verified[0]

if __name__=="__main__":
    runs=[verify(ROOT/f"p{n:02d}") for n in range(1,7)]
    totals={k:sum(r[k] for r in runs) for k in runs[0] if k not in ("file","digest")}
    print(json.dumps(dict(completed=runs,totals=totals),indent=2))
