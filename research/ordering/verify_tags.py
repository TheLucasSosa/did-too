"""Check P14 screen and main diagnostic directly from printed tables and decoded answers."""
from collections import Counter,defaultdict
import json,re,csv,sys
from pathlib import Path
from tags import BASE,story,tokenizer

root=Path(__file__).resolve().parent
tok=tokenizer()
def extract(block,style,kind):
    if style=="key":
        regexp=r"^([A-Z]) -> ([a-z]+|[A-Z])$"
    elif style=="tag":
        regexp=r"^Old letter ([A-Z]) becomes new letter ([A-Z])\.$" if kind=="rename" else r"^New letter ([A-Z]) is ([a-z]+)\.$"
    else:
        regexp=r"^\w+ ([A-Z]) is now \w+ ([A-Z])\.$" if kind=="rename" else r"^\w+ ([A-Z]) is ([a-z]+)\.$"
    found=re.findall(regexp,tok.decode(block),re.MULTILINE)
    assert len(found)==4 and len(dict(found))==len({v for k,v in found})==4
    return dict(found)

def audit(name):
    screen=name=="p14dev"
    p=root/name/"attempt-01.jsonl"
    summary=json.loads(p.with_suffix(".summary.json").read_text())
    assert __debug__ and story.digest(p)==summary["trace_sha256"]
    items=json.loads((p.parent/"manifest.json").read_text())
    if not screen:assert items["screen"]==story.digest(root/"p14dev/attempt-01.summary.json")
    docs={d["key"]:d for d in items["docs"]}
    events=list(map(json.loads,p.read_text().splitlines()))
    for f,h in events[0]["hashes"].items():assert story.digest(BASE/f)==h
    assert story.digest(root/"tags.py") in (p.parent/"run.py").read_text()
    assert events[-1]["event"]=="complete"
    read={}
    for e in events:
        if e["event"]=="isolation":
            d=docs[e["key"]]
            i=len(d["prefixes"][e["current"]])
            offsets=[i]
            for part in ("availability","rename","table"):offsets.append(offsets[-1]+len(d[part]))
            assert offsets==e["offsets"]
        if e["event"]!="read":continue
        d=docs[e["key"]]
        k,t=e["current"],e["target"]
        msg=d["body"].format(choice=k)+d["queries"][k][t]["text"]
        txt,ids=story.chat(tok,msg)
        assert ids==d["prefixes"][k]+d["availability"]+d["rename"]+d["table"]+d["queries"][k][t]["ids"]
        assert tok.decode(d["prefixes"][k]).endswith(f" {k}.\n\n")
        stop=e["output"][-1]==tok.eos_token_id
        raw=tok.decode(e["output"][:-1] if stop else e["output"])
        assert stop==e["stopped"] and raw==e["text"]
        index=e["key"],k,e["arm"],t
        assert index not in read
        read[index]=raw.strip().casefold().removesuffix(".") if stop else "!"
    for (key,k,arm,t),v in read.items():
        if arm=="identity":assert v==read[key,k,"clean",t]
    data=list(csv.DictReader(p.with_suffix(".pairs.csv").open()))
    assert (len(data),len(read))==((48,216) if screen else (256,1056))
    out=defaultdict(Counter)
    pair=defaultdict(list)
    intact=defaultdict(list)
    totals=defaultdict(Counter)
    looks={}
    for d in docs.values():
        m=extract(d["rename"],d["style"],"rename")
        c=extract(d["table"],d["style"],"table")
        assert set(m)==set(c)==set(m.values())==set(re.findall(r" ([A-Z]) is available",tok.decode(d["availability"])))
        a,b,x,y=d["alphabet"]
        assert [m[x],m[y]]==[a,b] and [m[a],m[b]]==([y,x] if d["version"] else [x,y])
        assert list("".join(c))==list(d["orders"][-1])
        looks[d["key"]]=(m,c)
    for r in data:
        namekey=r["key"]
        d=docs[namekey]
        k=r["current"]
        i=next(t for t in d["alphabet"][:2] if t!=k)
        arm=r.get("arm","clean")
        m,c=looks[namekey]
        assert " "+m[k] in d["queries"][k]["named"]["text"]
        correct=dict(old=k.lower(),new=m[k].lower(),color=c[m[k]],named=c[m[k]])
        flags={}
        group=d["family"],d["style"],d["layout"]
        z=out[d["style"] if screen else arm]
        for field,v in correct.items():
            value=read[namekey,k,arm,field]
            assert value==r[field]
            flags[field]=value==v
            assert int(r[field+"_ok"])==flags[field]
            z[field]+=flags[field]
            z["valid"]+=value in c.values() if field in ("color","named") else value.upper() in c
        z["perfect"]+=all(flags.values())
        if arm=="clean":intact[group].append(all(flags.values()))
        if screen:continue
        ans=r["color"]
        which=dict(zip((c[m[k]],c[m[i]],c[k],c[i]),("current_item","temp_item","current_tag","temp_tag")))
        bucket=which.get(ans,"invalid")
        assert bucket==r["outcome"]
        totals[arm][bucket]+=1
        init=read[namekey,k,"clean","color"]
        z["switched"]+=ans!=init
        z["gained"]+=ans==c[m[i]] and init!=ans
        z["lost"]+=init==c[m[i]] and init!=ans
        z["from_correct"]+=init==c[m[k]] and ans==c[m[i]]
        z["new_id_temp"]+=r["new"]==m[i].lower()
        pair[group,k,arm].append((bucket,ans!=init,flags["old"] and flags["named"],c[m[i]]))
    assert all(len(v)==4 for v in intact.values())
    if screen:
        for style,z in out.items():
            ref=summary["formats"][style]
            assert all(z[t]==ref[t] for t in ("old","new","color","named","valid"))
            assert sum(all(v) for g,v in intact.items() if g[1]==style)==ref["complete"]
    else:
        matched=defaultdict(Counter)
        for (group,k,a),v in pair.items():
            assert len(v)==2 and v[0][3]!=v[1][3]
            both=all(item[0]=="temp_item" for item in v)
            clean=all(intact[group])
            matched[a].update(dict(clean=clean,both=both,twice_correct=all(x[0]=="current_item" for x in v),
                                   switched_both=both and all(x[1] for x in v),
                                   strict=clean and both and all(x[2] for x in v),literal=all(x[0]=="temp_tag" for x in v)))
        for a,z in out.items():
            ref=summary["overall"][a]
            assert all(z[t]==ref[t+"_ok"] for t in ("old","new","color","named"))
            assert all(z[t]==ref[t] for t in ("perfect","valid","gained","lost","switched","from_correct","new_id_temp"))
            assert dict(totals[a])==ref["answers"] and dict(matched[a])==ref["by_pair"]
    print(name,"verified",len(read),"reads and",len(data),"cases from prompt and output IDs")

if __name__=="__main__":
    for target in sys.argv[1:]:audit(target)
