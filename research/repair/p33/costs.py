"""P33 wall clocks, generated IDs and paired descriptive comparisons on existing traces."""
import json,sys,csv
from pathlib import Path
from statistics import median
from collections import Counter,defaultdict

def report(path):
    rows=[json.loads(l) for l in path.read_text().splitlines()]
    if rows[-1]["event"]!="complete":
        raise ValueError("Incomplete run")
    grouped=defaultdict(list)
    for z in rows:
        grouped[z["event"]].append(z)
    answers=grouped["answer"]
    byid={(z["key"],z["r"],z["old"],z["arm"],z["q"]):z for z in answers}
    if len(answers)!=1008 or len(byid)!=1008:
        raise ValueError("Answer count")
    with path.with_suffix(".pairs.csv").open() as fp:
        cases=list(csv.DictReader(fp))
    correct={}
    for p in cases:
        for which in ("a","b"):
            ix=(p["key"],int(p["r"]),p["old_"+which],p["arm"],"id" if p["q"]=="lookup" else p["q"])
            correct[ix]=p["right_"+which]=="True"
    stats={}
    for event in ("verified","backend","load","mask","prefill","reuse","copy"):
        stats[event]=round(sum(z["ms"] for z in grouped[event]),3)
    stats["trace"]=rows[-1]["wall_ms"]
    stats["log_io"]=round(rows[-1]["io_ms"],3)
    for col in ("parse_ms","validation_ms","select_ms","lookup_ms","completion_ms","decode_check_ms"):
        stats[col]=round(sum(z[col] for z in answers),3)
    stats["check_generation"]=round(sum(z["completion_ms"] for z in grouped["check"]),3)
    stats["shared_prefill"]=round(sum(z["ms"] for z in grouped["prefill"] if z["name"]!="edit"),3)
    print("Trace totals in ms. Components may overlap.",json.dumps(stats))
    print("Peak MLX bytes",rows[-1]["peak"])
    print("arm query n right medians(fresh,generated,serial,first,stop,parsed,validated) sums(generated,serial)")
    for arm in ("dense","stale","repair"):
        for q in ("id_first","city_first","city","id"):
            subset=[z for ix,z in byid.items() if ix[-2:]==(arm,q)]
            if len(subset)!=48:
                raise ValueError((arm,q))
            times=[round(median(z[k] for z in subset),3) for k in
                   ("fresh","calls","serial","first_total_ms","stop_total_ms","finished_ms","checked_ms")]
            print(arm,q,len(subset),sum(ok for ix,ok in correct.items() if ix[-2:]==(arm,q)),*times,
                  sum(z["calls"] for z in subset),sum(z["serial"] for z in subset))
    print("Paired comparisons use 48 requests across four families. Time ends after parsing or lookup.")
    for left,right in [(("stale","id_first"),("stale","city_first")),
                       (("stale","id_first"),("stale","city")),
                       (("stale","id_first"),("stale","id")),
                       (("stale","id_first"),("repair","id_first")),
                       (("dense","id_first"),("repair","id_first")),
                       (("dense","id_first"),("dense","id"))]:
        diff=[]
        cross=Counter()
        for ix,z in byid.items():
            if ix[-2:]!=left:
                continue
            other=ix[:-2]+right
            cross[int(correct[ix]),int(correct[other])]+=1
            diff.append(z["finished_ms"]-byid[other]["finished_ms"])
        print(left,right,"median left minus right (ms)",round(median(diff),3),
              "right faster",sum(x>0 for x in diff),"correctness (left,right)",dict(cross))
    print("No computation for building the machine-readable table is charged. It is given as input.")
    print("A serial call includes the prefill which generates the first ID. Calls and token counts differ.")
    print("Timing includes instrumented selection, preparation, copying and synchronized generation.")
    print("Tokenization, shared prefix, old records, loading, and warmup are in the trace clock only.")

if __name__=="__main__":
    report(Path(__file__).resolve().parent / sys.argv[1])
