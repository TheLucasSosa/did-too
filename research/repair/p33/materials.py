"""P33 development prompts. No destinations in the retained state."""
import json
import os
from pathlib import Path
from random import Random
import sys
from time import perf_counter
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PROJECT=ROOT/"did-too"
MODEL=ROOT/".pilot/qwen"
os.environ["HF_HUB_OFFLINE"]="1"
sys.path.insert(0,str(PROJECT))
import story
from story import require

SEED=251226
ARMS=("dense","stale","repair")
FIELDS=("id_first","city_first","id","city","current","a","b")
# First ID is current, other two are previous choices. No narrative demonstration case.
FAMILIES=(
    ("flight","Carlos","chose","HRS","Paris London Boston","012","201"),
    ("route","Alice","picked","DMW","Chicago Miami Seattle","120","012"),
    ("tour","Alan","chose","SHR","Denver Houston Dallas","201","120"),
    ("trip","Carol","picked","WDM","Toronto Austin Berlin","102","021"),
)

def tokenizer():
    from transformers import AutoTokenizer
    story.verify_snapshot(MODEL,tokenizer_only=True)
    return AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)

def build(t):
    def enc(x):
        return t.encode(x,add_special_tokens=False)
    def rows(lines,n):
        require(all(len(enc(l))==n for l in lines),"Row length")
        seq=enc("".join(lines))
        require(seq==sum((enc(l) for l in lines),[]),"Newline seam")
        return seq
    docs=[]
    rng=Random(SEED)
    for noun,name,verb,letters,places,perm,lookup in FAMILIES:
        now,a,b=letters
        cities=places.split()
        require(len(set(cities))==len(set(letters))==3,"Assignments")
        intro="Read the record. Follow the requested answer format exactly.\n\n"
        intro+=f"Each {noun} has a unique letter. {name} {verb} {noun}"
        common=enc("<|im_start|>user\n"+intro)
        edits={k:enc(f" {k}.\n\n") for k in letters}
        for k,v in edits.items():
            require(len(v)==2 and enc(" "+k)+enc(".\n\n")==v,"Edit seam")
        item=f"the {noun} {name} {verb}"
        questions={
            "id_first":f"What are the letter and destination of {item}? Reply only in the format LETTER | CITY.",
            "city_first":f"What are the destination and letter of {item}? Reply only in the format CITY | LETTER.",
            "id":f"What is the letter of {item}? Reply with just the letter.",
            "city":f"What is the destination of {item}? Reply with just the city.",
        }
        for q,k in zip(FIELDS[4:],letters,strict=True):
            questions[q]=f"What is the destination of {noun} {k}? Reply with just the city."
        for order in (0,1):
            indices=perm if order==0 else perm.translate(str.maketrans("12","21"))
            listing="".join(letters[int(i)] for i in indices)
            avail=rows([f"{noun.title()} {k} is available.\n" for k in listing],5)
            require(avail[1::5]==[edits[k][0] for k in listing],"Availability keys")
            prefix=common+edits[now]+avail
            for old in (a,b):
                before=common+edits[old]+avail
                require(enc(t.decode(before))==before and all(c not in t.decode(before) for c in cities),"Early value")
                require([i for i,(x,y) in enumerate(zip(before,prefix,strict=True)) if x!=y]==[len(common)],"Edit")
            palettes=[]
            queries={}
            for r in range(3):
                mapping=dict(zip(letters,cities[r:]+cities[:r],strict=True))
                board=rows([f"{noun.title()} {letters[int(i)]} goes to {mapping[letters[int(i)]]}.\n"
                            for i in lookup],6)
                require(board[1::6]==[edits[letters[int(i)]][0] for i in lookup],"Board keys")
                body=t.decode(prefix+board).removeprefix("<|im_start|>user\n")
                prompts={}
                for q,question in questions.items():
                    text,seq=story.chat(t,body+question)
                    prompts[q]=text
                    query=queries.setdefault(q,seq[len(prefix+board):])
                    require(seq==prefix+board+query,"Prompt seam")
                    values=letters if q=="id" else cities
                    if q in FIELDS[:2]:
                        values=[f"{k} | {city}" if q=="id_first" else f"{city} | {k}"
                                for k in letters for city in cities]
                    for value in values:
                        ids=enc(value)
                        require(enc(text+value)==seq+ids,"Output seam")
                        if q in FIELDS[:2]:
                            x,y=value.split(" | ")
                            require(len(ids)==3 and ids==enc(x)+enc(" |")+enc(" "+y)
                                    and t.decode(ids[:2])==x+" |","Joint prefix")
                        else:
                            require(len(ids)==1,"Unmatched single answer")
                palettes.append(dict(mapping=mapping,board=board,prompts=prompts))
            schedule=[[r,arm,q,k] for r in range(3) for arm in ARMS for q in FIELDS for k in (a,b)]
            rng.shuffle(schedule)
            docs.append(dict(key=f"{noun}-{order}",family=noun,order=order,letters=letters,
                             listing=listing,avail=avail,common=common,edits=edits,queries=queries,
                             palettes=palettes,schedule=schedule))
        x,y=docs[-2:]
        require(all(x[j]==y[j] for j in ("letters","common","edits","queries")),"Order control")
        require(sum(i!=j for i,j in zip(x["avail"],y["avail"],strict=True))==2,"List control")
        require([p["board"] for p in x["palettes"]]==[p["board"] for p in y["palettes"]],"Board control")
    rng.shuffle(docs)
    require(len(docs)==8 and sum(len(d["schedule"]) for d in docs)==1008,"Design")
    return dict(split="development",revision=story.SNAPSHOT["revision"],backend="MLX Metal",
                seed=SEED,stop=151645,cap=16,thinking=False,mode="greedy",docs=docs)

if __name__=="__main__":
    start=perf_counter()
    plan=build(tokenizer())
    with (HERE/"manifest.json").open("x") as fp:
        json.dump(plan,fp,indent=2)
    print("Verified",len(plan["docs"]),"blocks in",perf_counter()-start,"s")
    print(plan["docs"][0]["palettes"][0]["prompts"]["id_first"])
