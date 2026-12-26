import os, json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
MODEL=BASE/".pilot/qwen"
sys.path.insert(0,str(BASE/"did-too"))
os.environ["HF_HUB_OFFLINE"]="1"
import story
from story import require

def tokenizer():
    from transformers import AutoTokenizer
    story.verify_snapshot(MODEL,tokenizer_only=True)
    return AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)

ITEMS=[
    ("kite","Diana","Max","FJK","red blue yellow"),
    ("cup","Tom","Vera","LPT","black white green"),
    ("box","Iris","Dean","RBD","purple pink orange"),
    ("bag","Alan","Zoe","SVM","gold brown gray"),
]
def build(tok):
    def ids(s): return tok.encode(s,add_special_tokens=False)
    docs=[]
    for n,(obj,x,y,letters,colors) in enumerate(ITEMS):
        m=dict(zip(letters,colors.split(),strict=True))
        a=letters[n%3]
        order=letters[1:]+letters[:1] if n%2==0 else letters[-1]+letters[:-1]
        for form,pred in [("ellipsis","did too"),("overt","chose the same "+obj)]:
            body=(story.INSTRUCTION+f"\n\nEach {obj} has a unique letter. {x} chose {obj} {a}, and {y} {pred}.\n"+
                " ".join(f"{obj.title()} {k} is {m[k]}." for k in letters)+"\n\nCopy list: "+", ".join(order)+".\n\n")
            prefix=ids("<|im_start|>user\n"+body)
            queries={}
            for k,question in [("actor",f"What is the letter of the {obj} {y} chose?")]+[
                    (k,f"Copy only the {pos} letter from the copy list.") for k,pos in zip(order,("first","second","third"))]:
                prompt,seq=story.chat(tok,body+question)
                require(seq[:len(prefix)]==prefix,"Prefix boundary")
                for l in letters:
                    require(ids(prompt+l+".")==seq+[ids(l)[0],13] and len(ids(l))==1,"Letter boundary")
                queries[k]=dict(text=question,ids=seq[len(prefix):],prompt=prompt)
            for k in order[1:]:
                require(sum(p!=q for p,q in zip(queries[order[0]]["ids"],queries[k]["ids"],strict=True))==1,"Index mismatch")
            tails={}
            for k in order:
                tails[k]={}
                for field,q in dict(actor=f"What is the color of the {obj} {y} chose?",
                    previous=f"What is the color of the {obj} marked with the letter you just gave?",
                    named=f"What is the color of {obj} {k}?",repeat="What letter did you just give?").items():
                    text="<|im_end|>\n<|im_start|>user\n"+q+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
                    tail=ids(text)
                    require(tail==[story.STOP]+ids("\n")+story.chat(tok,q)[1],"Chat boundary")
                    for w in [*letters,*colors.split()]:
                        for ans in (w.title(),w.lower()," "+w.title()," "+w.lower()):
                            require(len(ids(ans))==1 and ids(text+ans)==tail+ids(ans),"Answer boundary")
                    tails[k][field]=dict(ids=tail,question=q)
            docs.append(dict(key=obj+"-"+form,family=obj,form=form,mapping=m,actor=a,order=order,
                        prefix=prefix,queries=queries,tails=tails,forced={k:ids(k+".") for k in letters}))
    return dict(seed=251226,revision=story.SNAPSHOT["revision"],split="exploratory-only",docs=docs)
if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:json.dump(m,fp,indent=2)
    for d in m["docs"]:print(d["key"],t.decode(d["prefix"]))
