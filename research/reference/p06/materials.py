"""Freeze four question targets on identical forced P04 histories."""
import json,sys,os
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
MODEL=BASE/".pilot/qwen"
P04=HERE.parent/"p04"
sys.path.insert(0,str(BASE/"did-too"))
os.environ["HF_HUB_OFFLINE"]="1"
import story
from story import require

TARGETS=("actor","previous","named","repeat")
def tokenizer():
    from transformers import AutoTokenizer
    story.verify_snapshot(MODEL,tokenizer_only=True)
    return AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)

def build(tok):
    p=json.loads((P04/"manifest.json").read_text())
    m=json.loads((P04/"attempt-01.summary.json").read_text())
    require(story.digest(P04/"attempt-01.jsonl")==m["sha256"],"Changed P04")
    old={(r["key"],r["condition"],r["person"],r["forced"]):r
        for r in map(json.loads,(P04/"attempt-01.jsonl").open())
        if r["event"]=="read" and r["first"]=="letter" and r["forced"]}
    require(len(old)==288,"P04 coverage")
    def ids(s):
        return tok.encode(s,add_special_tokens=False)
    for d in p["docs"]:
        obj=d["family"]
        for i in (0,2):
            q=d["queries"][i]
            q["branches"]={}
            stem=q["prompt"]
            for k,seq in q["canonical"].items():
                require(tok.decode(seq)==k+"." and seq[-1]==13 and len(seq)==2,"Forced letter")
                questions=dict(actor=d["queries"][i+1]["question"],
                    previous=f"What is the color of the {obj} marked with the letter you just gave?",
                    named=f"What is the color of {obj} {k}?",
                    repeat="What letter did you just give?")
                branches={}
                for kind,text in questions.items():
                    tail="<|im_end|>\n<|im_start|>user\n"+text+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
                    group=ids(tail)
                    _,single=story.chat(tok,text)
                    require(group==[story.STOP]+ids("\n")+single,"Suffix")
                    require(ids(stem+k+"."+tail)==d["prefix"]+d["legend"]+q["ids"]+seq+group,"Transcript")
                    require(kind!="actor" or q["follow"]==group,"P04 mismatch")
                    attr="letter" if kind=="repeat" else "color"
                    gold=d["mapping"][d["label"]] if kind=="actor" else (k if kind=="repeat" else d["mapping"][k])
                    for v,tid in d["answers"].items():
                        require(ids(tail+v)==group+[tid],"Answer boundary")
                    branches[kind]=dict(ids=group,attr=attr,gold=gold,text=text)
                for arm in ("write","read"):
                    r=old[d["key"],arm,q["person"],k]
                    branches["actor"][arm]={f:r[f] for f in ("text","scores","argmax","output")}
                q["branches"][k]=branches
            for target in ("actor","previous","repeat"):
                require(len({tuple(v[target]["ids"]) for v in q["branches"].values()})==1,"Answer leak")
    require(p["docs"]==json.loads((HERE.parent/"p05"/"manifest.json").read_text())["docs"],"P05 drift")
    return dict(docs=p["docs"],arms=["clean"],seed=251226,split="exploratory-only",revision=p["revision"])
if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:
        json.dump(m,fp,indent=2,sort_keys=True)
    for d in m["docs"][::6]:
        q=d["queries"][0]
        print(d["key"],[(v["text"],len(v["ids"])) for v in q["branches"][d["label"]].values()])
