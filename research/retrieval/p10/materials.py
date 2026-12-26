"""Controls for repeated labels and the choice delimiter."""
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
 ("book","mat","Anne","LTR","DKP","blue brown white"),
 ("pen","leaf","Oscar","VHX","MNF","pink gray green"),
 ("toy","coin","Rose","BNS","HRY","red yellow black"),
 ("jar","tag","Owen","PGK","TXB","purple orange gold"),
]
ARMS=("both","label","noun","neither","size","joint")
def build(tok):
    def ids(s):return tok.encode(s,add_special_tokens=False)
    docs=[]
    delim=".\n\n"
    require(len(ids(delim))==1,"Separator")
    for n,(obj,other,name,letters,distractors,colors) in enumerate(ITEMS):
        m=dict(letter=dict(zip(letters,letters)),color=dict(zip(letters,colors.split(),strict=True)))
        require(len(set(letters+distractors))==6 and len(set(m["color"].values()))==3,"Names")
        second=" ".join(f"{obj.title()} {k} is {v}." for k,v in m["color"].items())+"\n\n"
        shift=1+n%2
        for arm in ARMS:
            noun=other if arm in ("neither","label") else obj
            order=distractors if arm in ("neither","noun") else letters
            order=order[shift:]+order[:shift]
            vals=["small","large","medium"] if arm=="size" else ["available"]*3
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
            docs.append(dict(key=obj+"-"+arm,family=obj,name=name,condition=arm,labels=letters,
                mapping=m,prefixes=prefixes,first=ids(first),second=ids(second),prompts=prompts))
        group={d["condition"]:d for d in docs if d["family"]==obj}
        for arm,ref in group.items():
            diffs=[i for i,(a,b) in enumerate(zip(group["both"]["first"],ref["first"],strict=True)) if a!=b]
            want={"noun":[1],"label":[0],"neither":[0,1],"size":[3]}.get(arm,[])
            require(diffs==[5*r+c for r in range(3) for c in want],"Early list differences "+arm)
    return dict(docs=docs,revision=story.SNAPSHOT["revision"],split="exploratory-only",seed=251226)

if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:json.dump(m,fp,indent=2)
    for d in m["docs"]:print(d["key"],d["prompts"][d["labels"][0]]["color"]["text"])
