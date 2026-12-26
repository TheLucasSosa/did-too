"""Round trip audit with saved P21 emissions."""
import json,sys
from materials import HERE,BASE,story,tokenizer
sys.path.insert(0,str(BASE/"morning"))
from auditlib import read_events,word,save

def score(path):
    tok,g,s=read_events(path,BASE,story,tokenizer,dict(read=520,check=12,immutable=104,exposed=8,colors=104,
          difference=48,logits=48,substitution=56,block=4,prefill=192))
    prev=HERE.parent/"p21"/"attempt-01.jsonl"
    assert story.digest(HERE/"manifest.json")==story.digest(prev.parent/"manifest.json")
    assert story.digest(prev)==json.loads(prev.with_suffix(".summary.json").read_text())["trace_sha256"]
    s["previous_hash"]=story.digest(prev)
    def case(e):return e["key"],e["current"],e["order"],e["layout"]
    def sig(e):return (*case(e),e["target"])
    prior={sig(e):e for e in map(json.loads,prev.open()) if e["event"]=="read" and e["arm"]=="early" and e["layout"][0]=="0"}
    read={(sig(e),e["arm"]):e for e in g["read"]}
    assert len(prior)==240 and len(read)==520
    notes={case(e):e for e in g["difference"]}
    deltas={case(e):e["delta"] for e in g["logits"]}
    rows=[]
    for key,old in prior.items():
        a,b=read[key,"early"],read[key,"exact"]
        delta=deltas[key[:-1]][key[-1]]
        rows.append(dict(zip(("key","current","order","layout","target"),key))|dict(
            previous=word(old),arithmetic=word(a),copy=word(b),repeat=int(old["output"]==a["output"]),
            same_ids=int(a["output"]==b["output"]),same_word=int(word(a)==word(b)),
            max_first_logit_error=delta))
    s["totals"]={q:sum(v[q] for v in rows) for q in ("repeat","same_ids","same_word")}
    s["totals"]["max_logit_error"]=max(r["max_first_logit_error"] for r in rows)
    for k in ("listing","table"):
        vals=[e[k] for e in notes.values()]
        s["totals"][k]=dict(count=sum(v["count"] for v in vals),size=sum(v["size"] for v in vals),
                            maximum=max(v["maximum"] for v in vals),exact=sum(v["count"]==0 for v in vals))
    return rows,s
if __name__=="__main__":
    p=HERE/sys.argv[1]
    rows,s=score(p)
    save(p,rows,s)
    print(s["totals"])
