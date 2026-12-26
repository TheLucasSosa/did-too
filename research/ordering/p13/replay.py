"""Package only recorded answers for the two matched orders. No live inference."""
from materials import HERE,story
import sys,json,html
p=HERE/sys.argv[1]
s=json.loads(p.with_suffix(".summary.json").read_text())
assert __debug__ and story.digest(p)==s["trace_sha256"]
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
answers={}
for e in map(json.loads,p.read_text().splitlines()):
    if e["event"]=="read" and e["arm"]!="identity":
        key=e["key"],e["current"],e["order"],e["arm"],e["target"]
        assert key not in answers
        answers[key]=e["text"]+("" if e["stopped"] else " [cap]")
assert len(answers)==2160
cases=[]
arms=("clean","table","question","other","other_clean")
for row in s["contrasts"]:
    d=docs[row["key"]]
    k=row["current"]
    i=next(x for x in d["pair"] if x!=k)
    def results(o):
        return {a:[answers[d["key"],k,o,a,t] for t in ("color","letter","named")] for a in arms}
    def listing(which):
        return next(t for t in d["keys"] if t["order"]==row["middle"])["bodies"][k+"-"+which].splitlines()[3:6]
    cases.append(dict(obj=d["family"],current=k,temp=i,who=d["person"],verb=d["verb"],m=d["mapping"],
        fixed=row["fixed"],rotation=d["rotation"],orders=[row["middle"],row["edge"]],question=d["questions"][k],
        same=listing("same"),other=listing("other"),trials=[results(row[key]) for key in ("middle","edge")],
        change=row["table_hit"],strict=row["table_strict"]))
assert len(cases)==48 and all(len(x["same"])==3 and len(x["other"])==3 for x in cases)
data=dict(cases=cases,stats=s["overall"]["move_temp_pos"]["pooled"],counts=s["overall"]["temp_pos"],
          digest=s["trace_sha256"])
page=(HERE/"replay.template.html").read_text().replace("__DATA__",json.dumps(data,ensure_ascii=True).replace("<","\\u003c"))
with p.with_suffix(".html").open("x") as fp:fp.write(page)
