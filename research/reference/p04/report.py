"""Independent, token-based replay of scoring. No inference or network."""
import csv,json,sys
from collections import Counter
from materials import HERE,story,tokenizer,require

def report(path):
    tok=tokenizer()
    events=list(map(json.loads,path.read_text().splitlines()))
    docs={d["key"]:d for d in json.loads((HERE/"manifest.json").read_text())["docs"]}
    summary=json.loads(path.with_suffix(".summary.json").read_text())
    require(story.digest(path)==summary["sha256"],"Run hash")
    fmt=["key","condition","person","first"]
    outputs={}
    replayed={}
    for e in events:
        if e["event"]=="read":
            k=tuple(e[f] for f in fmt)
            ids=e["output"]
            if ids[-1]==story.STOP:
                raw=tok.decode(ids[:-1])
                assert raw==e["text"]
                options=docs[k[0]]["mapping"]
                values=options.keys() if e["attr"]=="letter" else options.values()
                ans=next((w for w in values if raw.strip().lower() in (w.lower(),w.lower()+".")),"!")
            else:
                ans="!"
            outputs[k,e["turn"],e["forced"]]=ans
        if e["event"]=="prefill" and e["kind"]=="replay":
            k=tuple(e[f] for f in fmt)
            ids=replayed.setdefault((k,e["label"]),[])
            assert len(ids)==e["index"] and e["n"]==1
            ids.append(e["token"])
    assert len(outputs)==1152 and len(replayed)==864
    pairs=list(csv.DictReader(path.with_suffix(".pairs.csv").open()))
    assert len(pairs)==288
    groups={}
    for p in pairs:
        k=(p["key"],p["condition"],int(p["person"]),p["first"])
        doc=docs[p["key"]]
        q=next(q for q in doc["queries"] if q["person"]==k[2] and q["attr"]==k[3])
        cond=p["condition"]
        assert replayed[k,"natural"]==q["expected"][cond]["output"][:-1]
        table=doc["mapping"]
        if k[3]=="color":
            table={v:k for k,v in table.items()}
        source=doc["label"] if k[3]=="letter" else doc["mapping"][doc["label"]]
        donor=doc["alternate"] if k[3]=="letter" else doc["mapping"][doc["alternate"]]
        third=next(x for x in table if x not in (source,donor))
        a=outputs[k,1,None]
        b=outputs[k,2,None]
        other=(*k[:3],"color" if k[3]=="letter" else "letter")
        separate=outputs[other,1,None]
        assert (a,b,separate)==(p["answer"],p["natural"],p["isolated"])
        if k[3]=="color":
            assert separate==outputs[other,1,None]
        def consistent(x):
            return table.get(a)==x
        conflict="!" not in (a,separate) and not consistent(separate)
        fields=dict(n=1,isolated_agree=consistent(separate),natural_agree=consistent(b),
                    both_correct=(a,b)==(source,table[source]),both_alternate=(a,b)==(donor,table[donor]),
                    initially_conflicting=conflict,resolved=conflict and consistent(b),
                    resolved_correct=conflict and (a,b)==(source,table[source]),
                    resolved_alternate=conflict and (a,b)==(donor,table[donor]),
                    lost_agreement=consistent(separate) and not consistent(b))
        if cond!="clean":
            forced={}
            for key in doc["ordered"]:
                seq=replayed[k,key]
                assert seq==q["canonical"][key]
                word=tok.decode(seq).removesuffix(".")
                x=word if k[3]=="letter" else word.lower()
                forced[x]=outputs[k,2,key]
            assert len(forced)==3
            fields.update(follow_all=forced==table,third_follow=forced[third]==table[third])
        for f,v in fields.items():
            if f!="n":
                assert int(p[f])==v
        groups.setdefault(cond+"_"+k[3],Counter()).update(fields)
    for name,stats in groups.items():
        assert all(summary["by_arm"][name][k]==v for k,v in stats.items())
    print("# P04 · Do two answers agree once the model has seen the first one?")
    print()
    print("Each line counts 48 actor–story cases from the same four families. The two orders reuse the same stories. The key-only swap changes the source letter during the color key and restores it. The question-only swap changes it after the key. The first answer always matched P03. Each second answer came from an actual continuation.")
    print()
    print("| Swap | First question | Agree separately | Agree in sequence | Both correct | Both follow alternative | Initially conflicting | Conflicts resolved | Resolved correctly |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    labels={"clean":"None","write":"Key only","read":"Question only"}
    for c in labels:
        for a in ("letter","color"):
            v=groups[c+"_"+a]
            print("|",labels[c],"|",a,"|"," | ".join(str(v[k]) for k in ("isolated_agree","natural_agree","both_correct","both_alternate","initially_conflicting","resolved","resolved_correct")),"|")
    print()
    print("Agreement means the stated letter and color form a row of the printed key. Correctness also requires that row to be the intact story's choice. The conflict count requires two valid isolated answers. Invalid responses remain in the full denominator.")
    print()
    print("## Changing the earlier answer")
    print()
    print("Each forced history supplies one of three first-answer tokens and a period before generating the complementary answer. The third option is unused by either intervention. These are controlled continuations, separate from the model’s own first answers.")
    print()
    print("| Swap | First field supplied | All three followed out of 48 | Third option followed out of 48 |")
    print("|---|---|---:|---:|")
    for c in ("write","read"):
        for a in ("letter","color"):
            v=groups[c+"_"+a]
            print("|",labels[c],"|",a,"|",v["follow_all"],"|",v["third_follow"],"|")
    print()
    print(f"[Responses]({path.name}) · [Pairs]({path.with_suffix('.pairs.csv').name}) · [Checks and timing]({path.with_suffix('.summary.json').name})")

if __name__=="__main__":
    report(HERE/sys.argv[1])
