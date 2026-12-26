"""Factorial test of when a neutral list passes on a temporary selection."""
import os,sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
MODEL=BASE/".pilot/qwen"
os.environ["HF_HUB_OFFLINE"]="1"
sys.path.insert(0,str(BASE/"did-too"))
import story
from story import require

def tokenizer():
    from transformers import AutoTokenizer
    story.verify_snapshot(MODEL,tokenizer_only=True)
    return AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)

FIELDS=("letter","color")
ITEMS=[
 ("map","Harry","ZLM","VWS","pink black white"),
 ("ship","Anna","TCN","LJD","yellow red blue"),
 ("bed","Eric","QRD","NSK","green gray gold"),
 ("wheel","Kate","JXB","CTP","brown orange purple"),
]
ARMS=("same","other")
def build(tok):
    def ids(s):return tok.encode(s,add_special_tokens=False)
    docs=[]
    delim=".\n\n"
    require(len(ids(delim))==1,"Separator")
    for n,(obj,name,letters,distractors,palette) in enumerate(ITEMS):
      for version in (0,1):
        names=palette.split()
        colors=" ".join(names[version:]+names[:version])
        m=dict(letter=dict(zip(letters,letters)),color=dict(zip(letters,colors.split(),strict=True)))
        require(len(set(letters+distractors))==6 and len(set(m["color"].values()))==3,"Names")
        second=" ".join(f"{obj.title()} {k} is {v}." for k,v in m["color"].items())+"\n\n"
        shift=1+n%2
        for arm in ARMS:
            noun=obj
            order=distractors if arm=="other" else letters
            order=order[shift:]+order[:shift]
            vals=["available"]*3
            first=" ".join(f"{noun.title()} {k} is {v}." for k,v in zip(order,vals))+"\n\n"
            require(len(ids(first))==len(ids(second))==15 and ids(first+second)==ids(first)+ids(second),"Tables")
            prefixes={}
            prompts={}
            common={}
            for k in letters:
                body=story.INSTRUCTION+"\n\n"+f"Each {obj} has a unique letter. {name} chose {obj} {k}"+delim
                prefix=ids("<|im_start|>user\n"+body)
                require(ids(" "+k)==prefix[-2:-1] and ids(delim)==prefix[-1:],"Selector")
                prefixes[k]=prefix
                prompts[k]={}
                qs={f:f"What is the {f} of the {obj} {name} chose?" for f in FIELDS}
                qs["named_color"]=f"What is the color of {obj} {k}?"
                for field,q in qs.items():
                    prompt,full=story.chat(tok,body+first+second+q)
                    stem=prefix+ids(first)+ids(second)
                    require(full[:len(stem)]==stem,"Segment drift")
                    query=full[len(stem):]
                    prompts[k][field]=dict(text=prompt,ids=query)
                    if field in FIELDS:require(common.setdefault(field,query)==query,"Changed question IDs")
                    for v in m[field.removeprefix("named_")].values():
                        for alt in (v.lower(),v.title()," "+v.title()," "+v.lower()):
                            require(len(ids(alt))==1 and ids(prompt+alt)==full+ids(alt),"Answer boundary "+alt)
            require(len({tuple(seq[:-2]) for seq in prefixes.values()})==1 and len({seq[-2] for seq in prefixes.values()})==3,"Selector drift")
            require(sum(x!=y for x,y in zip(common["letter"],common["color"],strict=True))==1,"Questions")
            docs.append(dict(key=f"{obj}-{version}-{arm}",family=obj,version=version,name=name,condition=arm,labels=letters,
                mapping=m,prefixes=prefixes,first=ids(first),second=ids(second),prompts=prompts))
    def diff(x,y):
        return [i for i,(a,b) in enumerate(zip(x,y,strict=True)) if a!=b]
    for offset in range(0,len(docs),4):
        a,b,c,d=docs[offset:offset+4]
        assert a["prefixes"]==b["prefixes"]==c["prefixes"]==d["prefixes"]
        assert a["first"]==c["first"] and b["first"]==d["first"]
        assert a["second"]==b["second"] and c["second"]==d["second"]
        assert diff(a["first"],b["first"])==[1,6,11]
        assert diff(a["second"],c["second"])==[3,8,13]
        for k in a["labels"]:
            for field in a["prompts"][k]:
                assert len({tuple(x["prompts"][k][field]["ids"]) for x in (a,b,c,d)})==1
    return dict(docs=docs,revision=story.SNAPSHOT["revision"],split="exploratory-only",seed=251226)

if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:json.dump(m,fp,indent=2)
    for d in m["docs"]:print(d["key"],d["prompts"][d["labels"][0]]["color"]["text"])
