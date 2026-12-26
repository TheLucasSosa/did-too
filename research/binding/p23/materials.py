"""P23. Matched layouts across two disjoint color sets."""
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
FIELDS=("letter","color","named","second","third")
ITEMS=[
    ("star","Kelly","picked","NXT","QPF","black pink red","purple brown blue"),
    ("glass","Sam","chose","DSP","XFW","blue yellow orange","red white black"),
    ("tree","Laura","picked","HFL","PRB","green gold purple","pink gray yellow"),
    ("pot","Simon","chose","YRK","LGW","white red brown","blue green gold"),
]
def build(tok):
    def ids(text):
        return tok.encode(text,add_special_tokens=False)
    docs=[]
    for n,(obj,who,verb,letters,other,one,two) in enumerate(ITEMS):
      for version,palette in enumerate((one,two)):
        if version==1:letters,other=other,letters
        m=dict(zip(letters,palette.split(),strict=True))
        pair=letters[n%3]+letters[(n+1)%3]
        require(len(set(letters+other))==6 and len(set(m.values()))==3,"Identity")
        def block(order,available):
            lines=[f"{obj.title()} {k} is {'available' if available else m[k]}.\n" for k in order]
            result=ids(''.join(lines))
            require(all(len(ids(l))==5 for l in lines) and sum([ids(l) for l in lines],[])==result,"Row IDs")
            require(len(set(result[4::5]))==1,"Separator")
            return result
        prefixes,queries,questions={},{},{}
        for k in pair:
            text=story.INSTRUCTION+"\n\n"+f"Each {obj} has a unique letter. {who} {verb} {obj} {k}.\n\n"
            pre=ids("<|im_start|>user\n"+text)
            require(pre[-2:-1]==ids(" "+k) and pre[-1:]==ids(".\n\n"),"Choice")
            prefixes[k]=pre
            queries[k]={}
            questions[k]={t:f"What is the {t} of the {obj} {who} {verb}?" for t in FIELDS[:2]}
            alternate=next(x for x in pair if x!=k)
            z=next(u for u in letters if u not in pair)
            questions[k]["third"]=f"What is the color of {obj} {z}?"
            questions[k]["second"]=f"What is the color of {obj} {alternate}?"
            questions[k]["named"]=f"What is the color of {obj} {k}?"
        require(prefixes[pair[0]][:-2]==prefixes[pair[1]][:-2],"Prefix mismatch")
        variants={c:[ids(w)[0] for w in (c,c.title()," "+c," "+c.title())] for c in m.values()}
        require(len({i for group in variants.values() for i in group})==12,"Variant collision")
        for rot in [(2*n+1)%3]:
            lists={a:block(letters0[rot:]+letters0[:rot],True) for a,letters0 in (("same",letters),("other",other))}
            require([j for j,(x,y) in enumerate(zip(*lists.values(),strict=True)) if x!=y]==[1,6,11],"List control")
            avail=letters[rot:]+letters[:rot]
            layout={}
            for k in pair:
                i,z=next(t for t in pair if t!=k),next(t for t in letters if t not in pair)
                swap=str.maketrans(i+z,z+i)
                layout[k]={}
                for order in (letters[l:]+letters[:l] for l in range(3)):
                    layout[k][order]={}
                    for x,y in ((0,0),(1,0),(0,1),(1,1)):
                        li=avail.translate(swap) if x else avail
                        ke=order.translate(swap) if y else order
                        require(li.index(k)==avail.index(k) and ke.index(k)==order.index(k),"A moved")
                        layout[k][order][str(x)+str(y)]=dict(li=li,ke=ke,early=block(li,True),late=block(ke,False))
            keys=[]
            for perm in (letters[j:]+letters[:j] for j in range(3)):
                table=block(perm,False)
                rendered={}
                for k in pair:
                    for a,listing in lists.items():
                        full=prefixes[k]+listing+table
                        body=tok.decode(full).removeprefix("<|im_start|>user\n")
                        rendered[k+"-"+a]=body
                        for t,q in questions[k].items():
                            # Verify each assembled prompt. Equivalent templates share the suffix.
                            msg=body+q
                            if t not in queries[k]:
                                text,seq=story.chat(tok,msg)
                                require(seq[:len(full)]==full,"Boundary")
                                queries[k][t]=seq[len(full):]
                                for v in (letters if t=="letter" else m.values()):
                                    for alt in [v.lower(),v.title()," "+v.lower()," "+v.title()]:
                                        require(len(ids(alt))==1 and ids(text+alt)==seq+ids(alt),"Answer")
                            prompt="<|im_start|>user\n"+msg+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
                            require(ids(prompt)==full+queries[k][t] and tok.decode(full+queries[k][t])==prompt,"Template drift")
                keys.append(dict(order="".join(perm),ids=table,bodies=rendered))
            for k in pair:
                require(sum(a!=b for a,b in zip(queries[k]["letter"],queries[k]["color"],strict=True))==1,"Query contrast")
            require(all(queries[pair[0]][t]==queries[pair[1]][t] for t in FIELDS[:2]),"Answer leak")
            for k in pair:
                for group in layout[k].values():
                    for q in group.values():
                        full=prefixes[k]+q["early"]+q["late"]
                        q["body"]=tok.decode(full).removeprefix("<|im_start|>user\n")
                        for t,question in questions[k].items():
                            text,seq=story.chat(tok,q["body"]+question)
                            require(seq==full+queries[k][t],"Block boundary")
            docs.append(dict(layout=layout,avail=avail,key=f"{obj}-{version}",version=version,family=obj,verb=verb,person=who,pair=pair,letters=letters,mapping=m,
                         variants=variants,rotation=rot,lists=lists,prefixes=prefixes,keys=keys,queries=queries,questions=questions))
    for x,y in zip(docs[::2],docs[1::2],strict=True):
        require(set(x["letters"]).isdisjoint(y["letters"]),"Letters overlap")
        require(x["lists"]["other"]==y["lists"]["same"],"Prior disjoint list")
        for i,j in zip(x["pair"],y["pair"],strict=True):
            require(x["prefixes"][i][:-2]==y["prefixes"][j][:-2],"Source")
            require(x["prefixes"][i][-1]==y["prefixes"][j][-1],"Delimiter")
            for q in ("letter","color"):
                require(x["queries"][i][q]==y["queries"][j][q],"Indirect question")
        translate=str.maketrans(x["letters"],y["letters"])
        require(x["avail"].translate(translate)==y["avail"],"Matching list")
        require(set(x["mapping"].values()).isdisjoint(y["mapping"].values()),"Palette overlap")
        for a,b in zip(x["keys"],y["keys"],strict=True):
            require(a["order"].translate(translate)==b["order"] and [j for j,(v,w) in enumerate(zip(a["ids"],b["ids"],strict=True)) if v!=w]==[1,3,6,8,11,13],"Donor offsets")
    return dict(revision=story.SNAPSHOT["revision"],seed=251226,split="exploratory",docs=docs)

if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:json.dump(m,fp,indent=2)
    for d in m["docs"]:
        k=d["pair"][0]
        print(d["key"],d["pair"],d["keys"][0]["bodies"][k+"-same"],d["questions"][k])
