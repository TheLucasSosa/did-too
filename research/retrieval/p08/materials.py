"""P08. The assignment and key commute in the text. The copy request stays last."""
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
 ("lamp","Eva","Alex","KRD","orange green red"),
 ("bike","Ryan","Sarah","PMH","black blue pink"),
 ("mug","Nina","Eric","BTG","brown gray yellow"),
 ("coat","John","Mary","WLF","white gold purple"),
]
def build(tok):
    def ids(s):return tok.encode(s,add_special_tokens=False)
    docs=[]
    for i,(obj,x,y,letters,colors) in enumerate(ITEMS):
        actor=letters[i%3]
        m=dict(zip(letters,colors.split(),strict=True))
        key=" ".join(f"{obj.title()} {k} is {v}." for k,v in m.items())+"\n\n"
        intro=story.INSTRUCTION+"\n\n"+f"Each {obj} has a unique letter.\n\n"
        for f,pred in (("ellipsis","did too"),("overt","chose the same "+obj),("bare","")):
            choice=f"{x} chose {obj} {actor}, and {y} {pred}.\n\n"
            for arm,body in ([("bare",key)] if not pred else [("story_first",choice+key),("key_first",key+choice)]):
                prefix=ids("<|im_start|>user\n"+intro+body)
                if pred:
                    require(ids(choice+key)==ids(choice)+ids(key) and ids(key+choice)==ids(key)+ids(choice),"Segment boundary")
                qs={}
                for k in letters:
                    msg=intro+body+f"Reply with just the letter {k}."
                    prompt,seq=story.chat(tok,msg)
                    require(seq[:len(prefix)]==prefix,"Prefix")
                    tails={}
                    variants={"previous":f"What is the color of the {obj} marked with the letter you just gave?",
                              "repeat":"What letter did you just give?","named":f"What is the color of {obj} {k}?"}
                    if pred:variants["actor"]=f"What is the color of the {obj} {y} chose?"
                    for target,q in variants.items():
                        t=ids("<|im_end|>\n")+story.chat(tok,q)[1]
                        require(t[0]==story.STOP and tok.decode(t)=="<|im_end|>\n"+story.chat(tok,q)[0],"Turn")
                        for answer in [*letters,*m.values()]:
                            for v in (answer.upper() if len(answer)==1 else answer.title(),answer.lower()):
                                for w in (v," "+v):
                                    require(len(ids(w))==1 and ids(tok.decode(t)+w)==t+ids(w),"Answer boundary")
                        tails[target]=dict(ids=t,text=q,gold=k if target=="repeat" else m[actor if target=="actor" else k])
                    require(len(ids(k))==1 and ids(prompt+k)==seq+ids(k),"Copy boundary")
                    qs[k]=dict(prompt=prompt,ids=seq[len(prefix):],tails=tails)
                for k in letters[1:]:
                    require(sum(a!=b for a,b in zip(qs[k]["ids"],qs[letters[0]]["ids"],strict=True))==1,"Unmatched copy")
                    for t in ("previous","repeat"):require(qs[k]["tails"][t]["ids"]==qs[letters[0]]["tails"][t]["ids"],"Leaked answer")
                docs.append(dict(key=f"{obj}-{f}-{arm}",family=obj,form=f,arm=arm,prefix=prefix,
                                actor=actor if pred else None,mapping=m,queries=qs))
    require(len(docs)==20,"Count")
    return dict(split="exploratory-only",revision=story.SNAPSHOT["revision"],seed=251226,docs=docs)
if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as out:json.dump(m,out,indent=2)
    for d in m["docs"]:print(d["key"],next(iter(d["queries"].values()))["prompt"])
