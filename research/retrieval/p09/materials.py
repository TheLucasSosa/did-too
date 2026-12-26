"""Two keys and one mutable selector. Only the prefix-final letter varies."""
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

FIELDS=("letter","color","size")
ITEMS=[
 ("card","Lucy","HMT","pink green white"),
 ("ball","Joel","KFR","brown black orange"),
 ("ring","Lily","ZPV","gray red purple"),
 ("plate","Neil","GLD","blue yellow gold"),
]
def build(tok):
    def ids(s):return tok.encode(s,add_special_tokens=False)
    docs=[]
    for i,(obj,name,letters,colors) in enumerate(ITEMS):
        colors=colors.split()
        sizes=["large","small","medium"]
        shift=(i+1)%3
        m=dict(letter=dict(zip(letters,letters)),color=dict(zip(letters,colors)),
               size=dict(zip(letters,sizes[shift:]+sizes[:shift])))
        # Each attribute is presented in its own row order.
        roworder={"color":letters,"size":letters[1:]+letters[:1] if i%2==0 else letters[-1]+letters[:-1]}
        tables={f:" ".join(f"{obj.title()} {k} is {m[f][k]}." for k in order) for f,order in roworder.items()}
        require(all(len(ids(t))==15 for t in tables.values()),"Row lengths")
        for order in (["color","size"],["size","color"]):
            first=".\n\n"+tables[order[0]]+"\n\n"
            second=tables[order[1]]+"\n\n"
            require(ids(first+second)==ids(first)+ids(second),"Table boundaries")
            prefixes={}
            prompts={}
            common={}
            for k in letters:
                body=story.INSTRUCTION+"\n\n"+f"Each {obj} has a unique letter. {name} chose {obj} {k}"
                prefix=ids("<|im_start|>user\n"+body)
                require(ids(" "+k)==prefix[-1:],"Selector")
                prefixes[k]=prefix
                prompts[k]={}
                qs={f:f"What is the {f} of the {obj} {name} chose?" for f in FIELDS}
                qs.update({"named_"+f:f"What is the {f} of {obj} {k}?" for f in FIELDS[1:]})
                for field,q in qs.items():
                    msg=body+first+second+q
                    prompt,full=story.chat(tok,msg)
                    stem=prefix+ids(first)+ids(second)
                    require(full[:len(stem)]==stem,"Segment drift")
                    query=full[len(stem):]
                    prompts[k][field]=dict(text=prompt,ids=query)
                    if field in FIELDS:require(common.setdefault(field,query)==query,"Changed question IDs")
                    for v in m[field.removeprefix("named_")].values():
                        for alt in (v.lower(),v.title()," "+v.title()," "+v.lower()):
                            require(len(ids(alt))==1 and ids(prompt+alt)==full+ids(alt),"Answer boundary "+alt)
            require(len({tuple(seq[:-1]) for seq in prefixes.values()})==1 and len({seq[-1] for seq in prefixes.values()})==3,"Difference outside selector")
            require(sum(x!=y for x,y in zip(common["letter"],common["color"],strict=True))==
                    sum(x!=y for x,y in zip(common["letter"],common["size"],strict=True))==1,"Unmatched questions")
            docs.append(dict(key=obj+"-"+order[0],family=obj,name=name,order=order,labels=letters,
                mapping=m,roworder=roworder,prefixes=prefixes,first=ids(first),second=ids(second),prompts=prompts))
    return dict(docs=docs,revision=story.SNAPSHOT["revision"],split="exploratory-only",seed=251226)
if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:json.dump(m,fp,indent=2)
    for d in m["docs"]:print(d["key"],d["prompts"][d["labels"][0]]["color"]["text"])
