"""P25. Move the final choice while all facts stay put."""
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

from itertools import permutations
FIELDS=("initial","final","color","named","second")
ITEMS=[("apple","Linda","SVM","green pink red"),
       ("bear","Mike","YNL","brown gray blue"),
       ("sock","Claire","HTW","orange white purple"),
       ("door","Peter","RKD","black gold yellow")]
PHASES=("before","between","after")
def build(tok):
    def ids(s):return tok.encode(s,add_special_tokens=False)
    docs=[]
    for n,(obj,who,letters,colors) in enumerate(ITEMS):
        m=dict(zip(letters,colors.split(),strict=True))
        pair=letters[n%3]+letters[(n+1)%3]
        items=[]
        avail=letters[(n+1)%3:]+letters[:(n+1)%3]
        for k,i in (pair,pair[::-1]):
            q={"initial":f"What was the letter of {who}'s initial choice?",
                "final":f"What was the letter of {who}'s final choice?",
                "color":f"What was the color of {who}'s final choice?",
                "named":f"What is the color of {obj} {k}?",
                "second":f"What is the color of {obj} {i}?"}
            for field in ("color","named","second"):
                q[field]+=" Answer with one color word only."
            for index,perm in enumerate(permutations(letters)):
                order="".join(perm)
                data=[]
                for mode in ("repeat","update"):
                    initial=k if mode=="repeat" else i
                    prefix="<|im_start|>user\n"+story.INSTRUCTION+"\n\n"+f"{who} chose one {obj}. Use the final choice unless asked about the initial choice.\nInitial choice: {initial}.\n"
                    require(ids(prefix)[-2:]==ids(" "+initial+".\n"),"Initial")
                    for j,phase in enumerate(PHASES):
                        notes=["All labels are unique.\n","The store is open.\n"]
                        notes.insert(j,f"Final choice: {k}.\n")
                        lines=[notes[0]]+[f"{obj.title()} {c} is available.\n" for c in avail]+[notes[1]]+[f"{obj.title()} {c} is {m[c]}.\n" for c in perm]+[notes[2]]
                        seq=ids(prefix)+sum([ids(l) for l in lines],[])
                        text=prefix+''.join(lines)
                        body=text.removeprefix("<|im_start|>user\n")
                        require(all(len(ids(l))==5 for l in lines) and ids(text)==seq,"Width")
                        require(ids(notes[j])[-2]==ids(" "+k)[0],"Final")
                        queries={}
                        for label,qtext in q.items():
                            prompt,tokens=story.chat(tok,body+qtext)
                            require(tokens[:len(seq)]==seq,"Question boundary")
                            queries[label]=tokens[len(seq):]
                            for word in (letters if label in FIELDS[:2] else m.values()):
                                for candidate in [word.lower(),word.title()," "+word.lower()," "+word.title()]:
                                    require(len(ids(candidate))==1 and ids(prompt+candidate)==tokens+ids(candidate),"Answer boundary")
                        data.append(dict(initial=initial,mode=mode,phase=phase,body=body,ids=seq,queries=queries))
                for d in data:
                    require(d["queries"]==data[0]["queries"] and len(d["ids"])==len(data[0]["ids"]),"Schedule")
                    for a,b in ((-40,-25),(-20,-5)):
                        require(d["ids"][a:b]==data[0]["ids"][a:b],"Fixed facts")
                for u,v in zip(data[:3],data[3:],strict=True):
                    require([a for a,(s,t) in enumerate(zip(u["ids"],v["ids"],strict=True)) if s!=t]==[len(u["ids"])-47],"Initial choice mismatch")
                items.append(dict(final=k,alt=i,order=order,questions=q,data=data))
        docs.append(dict(key=obj,family=obj,who=who,letters=letters,mapping=m,avail=avail,items=items))
    return dict(revision=story.SNAPSHOT["revision"],seed=251226,split="exploratory",docs=docs)
if __name__=="__main__":
    m=build(tokenizer())
    with (HERE/"manifest.json").open("x") as fp:json.dump(m,fp,indent=2)
    for d in m["docs"]:
        print(d["items"][0]["data"][-1]["body"],d["items"][0]["questions"])
