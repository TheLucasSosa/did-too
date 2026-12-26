"""Later user turn supplies the only color facts."""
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

ITEMS=[
 ("box","Tom","CRB","HZY","blue pink orange"),
 ("bag","Amy","WTL","RGB","white green gold"),
 ("hat","James","VSN","CMP","black red gray"),
 ("car","Alice","DPK","JFW","purple yellow brown"),
]
FIELDS=("letter","color","named_color")
def build(tok):
    def ids(s):return tok.encode(s,add_special_tokens=False)
    docs=[]
    for n,(obj,name,letters,other,colors) in enumerate(ITEMS):
        m=dict(zip(letters,colors.split(),strict=True))
        require(len(set(letters+other))==6,"IDs")
        table=" ".join(f"{obj.title()} {k} is {v}." for k,v in m.items())+"\n\n"
        new="<|im_end|>\n<|im_start|>user\n"+story.INSTRUCTION+"\n\n"+table
        require(ids(new)[0]==story.STOP and len(ids(table))==15,"New turn")
        for condition,order in (("same",letters),("other",other)):
            shift=1+n%2
            order=order[shift:]+order[:shift]
            listing=" ".join(f"{obj.title()} {k} is available." for k in order)+"\n\n"
            require(len(ids(listing))==15,"Listing")
            prompts={}
            for k in letters:
                body=f"Each {obj} has a unique letter. {name} chose {obj} {k}.\n\n"
                first,seq=story.chat(tok,body+listing+"Reply with just OK.")
                pre=ids("<|im_start|>user\n"+body)
                require(pre[-2:-1]==ids(" "+k) and pre[-1:]==ids(".\n\n"),"Choice")
                cut=len(pre)+len(ids(listing))
                require(seq[:cut]==pre+ids(listing) and ids(first+"OK")==seq+ids("OK") and len(ids("OK"))==1,"Ack")
                qs={f:f"What is the {f} of the {obj} {name} chose?" for f in FIELDS[:2]}
                qs["named_color"]=f"What is the color of {obj} {k}?"
                tails={}
                for t,q in qs.items():
                    text,full=story.chat(tok,story.INSTRUCTION+"\n\n"+table+q)
                    text="<|im_end|>\n"+text
                    require(ids(text)==ids("<|im_end|>\n")+full and ids(text)[:len(ids(new))]==ids(new),"New user boundary")
                    for v in (list(letters) if t=="letter" else m.values()):
                        for alt in [v.lower(),v.title()," "+v.lower()," "+v.title()]:
                            require(len(ids(alt))==1 and ids(text+alt)==ids(text)+ids(alt),"Answer")
                    tails[t]=dict(text=text,ids=ids(text)[len(ids(new)):])
                require(sum(a!=b for a,b in zip(tails["color"]["ids"],tails["letter"]["ids"],strict=True))==1,"Question")
                prompts[k]=dict(prefix=pre,initial=first,ack=seq[cut:],tails=tails)
            require(len({tuple(v["prefix"][:-2]) for v in prompts.values()})==len({tuple(v["ack"]) for v in prompts.values()})==1,"Outside selector")
            for t in FIELDS[:2]:require(len({tuple(v["tails"][t]["ids"]) for v in prompts.values()})==1,"Leak")
            docs.append(dict(key=obj+"-"+condition,family=obj,labels=letters,condition=condition,
                mapping=m,first=ids(listing),new=ids(new),prompts=prompts))
        require([i for i,(a,b) in enumerate(zip(docs[-1]["first"],docs[-2]["first"])) if a!=b]==[1,6,11],"Matched list")
    return dict(docs=docs,revision=story.SNAPSHOT["revision"],split="exploratory-only",seed=251226)
if __name__=="__main__":
    m=build(tokenizer())
    with (HERE/"manifest.json").open("x") as f:json.dump(m,f,indent=2)
    for d in m["docs"]:
        ex=d["prompts"][d["labels"][0]]
        print(d["key"],ex["initial"],ex["tails"]["color"]["text"])
