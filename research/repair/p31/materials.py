"""P31. No colors until after the revised prefix and the availability list."""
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
     for cell in ("SS","DS","SD","DD"):
      for version,palette in enumerate((one,two)):
        m=dict(zip(letters,palette.split(),strict=True))
        pair=letters[n]+letters[n+1]
        require(len(set(letters+other))==10 and len(set(m.values()))==5,"Identity")
        def block(order,available):
            lines=[f"{obj.title()} {k} is {'available' if available else m[k]}.\n" for k in order]
            if available:
                noun=obj if cell[0]=="S" else ITEMS[n^1][0]
                lines=[f"{noun.title()} {k} is available.\n" for k in order]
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
            if cell[1]=="D":lists={"same":lists["other"],"other":lists["same"]}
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
            docs.append(dict(key=f"{obj}-{rot}-{cell}-{version}",cell=cell,list_noun=obj if cell[0]=="S" else ITEMS[n^1][0],order=order,version=version,family=obj,verb=verb,person=who,pair=pair,letters=letters,mapping=m,
                         variants=variants,rotation=rot,lists=lists,prefixes=prefixes,keys=keys,queries=queries,questions=questions))
    index={(x["family"],x["rotation"],x["cell"],x["version"]):x for x in docs}
    require(len(index)==len(docs)==96,"Design size")
    for (f,r,c,v),x in index.items():
        y=index[f,r,"SS",v]
        for name in ("prefixes","queries","questions","order","pair","mapping"):
            require(x[name]==y[name],"Mismatched pair")
        require(x["keys"][0]["ids"]==y["keys"][0]["ids"],"Changed colors")
        mask=[j for j,(i,k) in enumerate(zip(x["lists"]["same"],y["lists"]["same"],strict=True)) if i!=k]
        require(mask==[j for j in range(25) if j%5<2 and c[j%5]=="D"],"Unexpected list changes")
        if c[1]=="D":require(set(x["lists"]["same"][1::5]).isdisjoint(y["lists"]["same"][1::5]),"Label overlap")
    return dict(revision=story.SNAPSHOT["revision"],seed=251226,split="exploratory",docs=docs)

if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:json.dump(m,fp,indent=2)
    for d in m["docs"]:
        k=d["pair"][0]
        print(d["key"],d["pair"],d["keys"][0]["bodies"][k+"-same"],d["questions"][k])
