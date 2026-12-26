"""Derive each predicted response by reading the two printed lists, then audit all scores."""
import json,re,csv,sys
from collections import Counter,defaultdict
from materials import HERE,BASE,tokenizer,story
p=HERE/sys.argv[1]
tok=tokenizer()
s=json.loads(p.with_suffix('.summary.json').read_text())
assert __debug__ and story.digest(p)==s["trace_sha256"]
events=list(map(json.loads,p.open()))
assert events[-1]["event"]=="complete"
for f,h in events[0]["hashes"].items():assert story.digest(BASE/f)==h
docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
answers=defaultdict(dict)
targets={}
truth={}
for e in events:
    if e["event"] not in ("read","substitution"):continue
    n,k,o,u,a=e["key"],e["current"],e["order"],e["layout"],e["arm"]
    d=docs[n]
    i=next(x for x in d["pair"] if x!=k)
    z=next(x for x in o if x not in (i,k))
    assert i==e["temp"] and e["spare"]==z
    key=n,k,o,u
    if e["event"]=="substitution":
        assert e["channels"]=="KV" and e["rows"]==[0,1,2]
        assert e["sign"]==(-1 if a.startswith("negative") else 1)
        assert e["mid"]==len(d["prefixes"][k])+(0 if a.endswith("early") else 15)
        continue
    t=e["target"]
    v=d["layout"][k][o][u]
    prompt,ids=story.chat(tok,v["body"]+d["questions"][k][t])
    assert ids==d["prefixes"][k]+v["early"]+v["late"]+d["queries"][k][t]
    assert f'{d["verb"]} {d["family"]} {k}.\n' in prompt
    if t in ("named","second","third"):assert d["questions"][k][t].endswith(" "+dict(named=k,second=i,third=z)[t]+"?")
    if key not in targets:
        donor=docs[d["family"]+"-1"]
        correspond=str.maketrans(d["letters"],donor["letters"])
        alt=next(x["bodies"][k.translate(correspond)+"-same"] for x in donor["keys"] if x["order"]==o.translate(correspond))
        lists=lambda text:re.findall(r" ([A-Z]) is available\.",text)
        table=lambda text:dict(re.findall(r" ([A-Z]) is (?!available)([a-z]+)\.",text))
        m=table(prompt)
        assert set(m.values()).isdisjoint(table(alt).values()) and m==d["mapping"]
        assert set(m).isdisjoint(table(alt)) and set(lists(prompt)).isdisjoint(lists(alt))
        first=lists(prompt)[lists(alt).index(i.translate(correspond))]
        last=list(m)[list(table(alt)).index(i.translate(correspond))]
        assert first==(z if u[0]=="1" else i) and last==(z if u[1]=="1" else i)
        targets[key]=m[first],m[last]
        truth[key]=k.lower(),m[k],m[i],m[z]
    stopped=e["output"][-1]==tok.eos_token_id
    actual=tok.decode(e["output"][:-1] if stopped else e["output"])
    assert stopped==e["stopped"] and actual==e["text"] and t not in answers[key,a]
    answers[key,a][t]=actual.strip().lower().removesuffix(".") if stopped else "!"
    if a.startswith("zero"):assert e["ids_identical"] and e["max_logit_error"]==0
assert len(targets)==96 and len(answers)==496 and all(len(v)==5 for v in answers.values())
rows=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
assert len(rows)==480
for r in rows:
    key=r["key"],r["current"],r["order"],r["layout"]
    ans=answers[key,r["arm"]]
    assert all(ans[k]==r[k] for k in ans)
    assert int(r["controls"])==int(tuple(ans[t] for t in ("letter","named","second","third"))==truth[key])
tally=defaultdict(Counter)
strict=defaultdict(list)
for key,(l,t) in targets.items():
    early,late=[answers[key,a]["color"] for a in ("early","late")]
    clean=answers[key,"clean"]["color"]==truth[key][1]
    ok=clean and all(tuple(answers[key,a][q] for q in ("letter","named","second","third"))==truth[key] for a in ("clean","early","late"))
    matched=(early,late)==(l,t)
    opp=l!=t and (early,late)==(t,l)
    n,k,o,u=key
    rec=next(r for r in s["cases"] if (r["key"],r["current"],r["order"],r["layout"])==key)
    flags=dict(match=matched,strict=ok and matched,opposite=opp,opp_strict=ok and opp,
               both_B=early==late==truth[key][2],negative=tuple(answers[key,a]["color"] for a in ("negative_early","negative_late"))==(l,t))
    assert all(rec[k]==v for k,v in flags.items())
    tally[u].update(flags)
    strict[n,k,o].append(bool(ok and matched))
for u,c in tally.items():assert all(s["overall"][u][k]==v for k,v in c.items())
assert len(strict)==24 and s["overall"]["all_four"]==sum(all(g) for g in strict.values())
print("Verified 2,480 responses and 96 paired cases by reconstructing both lists from text")
