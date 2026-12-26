"""P27. No colors until after the revised prefix and the availability list."""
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

FIELDS=("letter","color","named","second")
ITEMS=[
    ("wheel","Mark","chose","XRFLM","JQPWS","brown gray white black gold","pink blue red yellow green"),
    ("shell","Mary","picked","LDKYW","CGTFS","white red pink black green","purple gray orange brown blue"),
    ("ball","Ben","chose","MTPHC","ZNJXR","blue green yellow orange black","brown gold red gray white"),
    ("plate","Julie","picked","FRXNS","PYGHW","blue gray brown pink red","yellow orange purple green gold"),
]
def build(tok):
    def ids(text):
        return tok.encode(text,add_special_tokens=False)
    docs=[]
    for n,(obj,who,verb,letters,other,one,two) in enumerate(ITEMS):
      for version,palette in enumerate((one,two)):
        m=dict(zip(letters,palette.split(),strict=True))
        pair=letters[n]+letters[n+1]
        require(len(set(letters+other))==10 and len(set(m.values()))==5,"Identity")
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
            questions[k]["second"]=f"What is the color of {obj} {alternate}?"
            questions[k]["named"]=f"What is the color of {obj} {k}?"
        require(prefixes[pair[0]][:-2]==prefixes[pair[1]][:-2],"Prefix mismatch")
        variants={c:[ids(w)[0] for w in (c,c.title()," "+c," "+c.title())] for c in m.values()}
        require(len({i for group in variants.values() for i in group})==20,"Variant collision")
        for rot,places in enumerate(((0,1),(3,4),((0,2),(2,4),(2,4),(0,2))[n])):
            rest=iter(j for j,v in enumerate(letters) if v not in pair)
            indices=[n+places.index(j) if j in places else next(rest) for j in range(5)]
            if rot==2 and n%2:indices[places[0]],indices[places[1]]=indices[places[1]],indices[places[0]]
            order="".join(letters[j] for j in indices)
            lists={a:block("".join(bank[j] for j in indices),True) for a,bank in (("same",letters),("other",other))}
            require([j for j,(x,y) in enumerate(zip(*lists.values(),strict=True)) if x!=y]==[1,6,11,16,21],"List control")
            keys=[]
            for perm in (letters[2:]+letters[:2],):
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
            docs.append(dict(key=f"{obj}-{rot}-{version}",order=order,version=version,family=obj,verb=verb,person=who,pair=pair,letters=letters,mapping=m,
                         variants=variants,rotation=rot,lists=lists,prefixes=prefixes,keys=keys,queries=queries,questions=questions))
    for x,y in zip(docs[:3]+docs[6:9]+docs[12:15]+docs[18:21],docs[3:6]+docs[9:12]+docs[15:18]+docs[21:24],strict=True):
        for f in ("prefixes","queries","questions","letters","lists","pair"):
            require(x[f]==y[f],"Unpaired material")
        require(set(x["mapping"].values()).isdisjoint(y["mapping"].values()),"Palette overlap")
        for a,b in zip(x["keys"],y["keys"],strict=True):
            require(a["order"]==b["order"] and [j for j,(v,w) in enumerate(zip(a["ids"],b["ids"],strict=True)) if v!=w]==[3,8,13,18,23],"Donor offsets")
    for x in docs:
        rows=[y for y in docs if y["family"]==x["family"] and y["version"]==x["version"]]
        require(len(rows)==3 and len({y["order"] for y in rows})==3,"Three orders")
        for y in rows:
            require(y["keys"][0]["ids"]==x["keys"][0]["ids"] and x["queries"]==y["queries"],"Fixed later input")
        require(set(range(5))=={y["order"].index(a) for y in rows for a in x["pair"]},"Position coverage")
    return dict(revision=story.SNAPSHOT["revision"],seed=251226,split="exploratory",docs=docs)

if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:json.dump(m,fp,indent=2)
    for d in m["docs"]:
        k=d["pair"][0]
        print(d["key"],d["pair"],d["keys"][0]["bodies"][k+"-same"],d["questions"][k])
