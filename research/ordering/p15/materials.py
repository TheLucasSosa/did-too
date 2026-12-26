"""P15. Five rows, hold adjacency fixed and mirror both orientations."""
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

FIELDS=("letter","color","named")
ITEMS=[
    ("stone","David","chose","PKXMR","YDLFS","pink green white gold black"),
    ("bell","Grace","picked","HYVNL","KPFDT","blue yellow brown red green"),
    ("flag","Brian","chose","QDRFS","NXWYL","purple gray black orange red"),
    ("phone","Laura","picked","WTZMK","FJHRC","black white pink blue green"),
    ("pin","Kevin","chose","CLGSP","QZMRD","red orange yellow brown purple"),
]
def orders(letters):
    a,b,x,y,z=letters
    for left,right in ((a,b),(b,a)):
        for order in (left+right+x+y+z,x+right+left+y+z):
            yield order
            yield order[::-1]

def build(tok):
    def ids(text):
        return tok.encode(text,add_special_tokens=False)
    docs=[]
    for n,(obj,who,verb,letters,other,palette) in enumerate(ITEMS):
        m=dict(zip(letters,palette.split(),strict=True))
        pair=letters[:2]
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
            questions[k]["named"]=f"What is the color of {obj} {k}?"
        require(prefixes[pair[0]][:-2]==prefixes[pair[1]][:-2],"Prefix mismatch")
        variants={c:[ids(w)[0] for w in (c,c.title()," "+c," "+c.title())] for c in m.values()}
        require(len({i for group in variants.values() for i in group})==20,"Color token collision")
        require(len(set(orders(letters)))==8,"Orders")
        for rot in (n,(n+2)%5):
            lists={a:block(letters0[rot:]+letters0[:rot],True) for a,letters0 in (("same",letters),("other",other))}
            require([j for j,(x,y) in enumerate(zip(*lists.values(),strict=True)) if x!=y]==[1,6,11,16,21],"List control")
            keys=[]
            for perm in orders(letters):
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
            docs.append(dict(key=f"{obj}-{rot}",family=obj,verb=verb,person=who,pair=pair,letters=letters,mapping=m,
                         variants=variants,rotation=rot,lists=lists,prefixes=prefixes,keys=keys,queries=queries,questions=questions))
    return dict(revision=story.SNAPSHOT["revision"],seed=251226,split="exploratory",docs=docs)

if __name__=="__main__":
    t=tokenizer()
    m=build(t)
    with (HERE/"manifest.json").open("x") as fp:json.dump(m,fp,indent=2)
    for d in m["docs"]:
        k=d["pair"][0]
        print(d["key"],d["pair"],d["keys"][0]["bodies"][k+"-same"],d["questions"][k])
